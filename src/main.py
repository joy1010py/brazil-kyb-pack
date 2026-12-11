"""Main entrypoint for Brazil KYB & Risk Pack Apify Actor."""

import asyncio
import ssl
import time
from datetime import datetime, timezone
from typing import Any

import httpx
from apify import Actor

from .cnpj import clean_cnpj, is_alphanumeric_cnpj, is_valid_cnpj
from .providers import ProviderRouter
from .sanctions import SanctionsScreener, initialize_sanctions_screener
from .scoring import compute_kyb_risk

EVENT_NAME = "kyb-company-check"


def _build_user_agent(contact_email: str | None) -> str:
    contact = (contact_email or "").strip() or "open-data-client"
    return f"Microgold-Brazil-KYB-Pack/1.0 (+https://apify.com; {contact})"


def _remaining_event_budget(event_name: str) -> int | None:
    """Return remaining billable event count within user's maxTotalChargeUsd, or None if unlimited."""
    charging_manager = Actor.get_charging_manager()
    if charging_manager.is_event_charge_limit_reached(event_name):
        return 0
    return charging_manager.calculate_max_event_charge_count_within_limit(event_name)


async def _process_valid_cnpj(
    cnpj: str,
    *,
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    router: ProviderRouter,
    screener: SanctionsScreener,
) -> tuple[dict[str, Any], bool]:
    """Fetch company data, screen sanctions, and compute KYB risk for a checksum-valid CNPJ."""
    checked_at = datetime.now(timezone.utc).isoformat()
    alnum = is_alphanumeric_cnpj(cnpj)

    async with semaphore:
        company, lookup_status, source = await router.fetch_cnpj(client, cnpj)

    if lookup_status != "ok" or company is None:
        return {
            "cnpj": cnpj,
            "is_alphanumeric_cnpj": alnum,
            "status": lookup_status,
            "source": source,
            "checked_at": checked_at,
        }, False

    sanction_match, sanctions_details, effective_sanctions_mode = await screener.check_cnpj(client, cnpj)
    sanctions_checked = sanction_match is not None
    risk_score, risk_level, risk_flags = compute_kyb_risk(
        company,
        sanction_match,
        sanctions_details,
    )
    partners = company.get("partners") or []

    record = {
        "cnpj": cnpj,
        "is_alphanumeric_cnpj": alnum,
        "status": "ok",
        "source": source,
        "data_source_type": company.get("data_source_type"),
        "razao_social": company.get("razao_social"),
        "nome_fantasia": company.get("nome_fantasia"),
        "situacao_cadastral": company.get("situacao_cadastral"),
        "data_inicio_atividade": company.get("data_inicio_atividade"),
        "capital_social": company.get("capital_social"),
        "cnae_fiscal": company.get("cnae_fiscal"),
        "cnae_fiscal_descricao": company.get("cnae_fiscal_descricao"),
        "natureza_juridica": company.get("natureza_juridica"),
        "codigo_natureza_juridica": company.get("codigo_natureza_juridica"),
        "is_branch": company.get("is_branch"),
        "porte": company.get("porte"),
        "uf": company.get("uf"),
        "municipio": company.get("municipio"),
        "partners_count": len(partners),
        "partners": partners,
        "sanctions_checked": sanctions_checked,
        "sanctions_mode": effective_sanctions_mode,
        "sanctions_sources": screener.sources if sanctions_checked else [],
        "sanctions_snapshot_dates": screener.snapshot_dates if sanctions_checked else {},
        "sanction_match": sanction_match,
        "sanctions_details": sanctions_details,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "risk_flags": risk_flags,
        "checked_at": checked_at,
    }
    return record, True


async def main() -> None:
    started_at = time.monotonic()
    async with Actor:
        actor_input = await Actor.get_input() or {}
        raw_cnpjs: list[str] = actor_input.get("cnpjs") or []
        max_concurrency = max(1, min(int(actor_input.get("maxConcurrency", 3)), 5))
        include_sanctions = bool(actor_input.get("includeSanctions", True))
        sanctions_cache_ttl_days = int(actor_input.get("sanctionsCacheTtlDays", 7))
        sanctions_cache_store_name = actor_input.get("sanctionsCacheStoreName", "brazil-kyb-sanctions-cache")
        sanctions_csv_url: str | None = actor_input.get("sanctionsCsvUrl")
        portal_api_key: str | None = actor_input.get("portalTransparenciaApiKey")
        contact_email: str | None = actor_input.get("contactEmail")

        if not raw_cnpjs:
            Actor.log.warning("No CNPJs provided in input.")
            return

        # Deduplicate while preserving input order
        cleaned_list = [clean_cnpj(item) for item in raw_cnpjs if item and clean_cnpj(item)]
        unique_cnpjs = list(dict.fromkeys(cleaned_list))

        valid_cnpjs: list[str] = []
        invalid_count = 0

        # Layer 1: Deterministic local checksum validation ($0 network / $0 PPE charge)
        for cnpj in unique_cnpjs:
            if not is_valid_cnpj(cnpj):
                invalid_count += 1
                await Actor.push_data(
                    {
                        "cnpj": cnpj,
                        "is_alphanumeric_cnpj": is_alphanumeric_cnpj(cnpj),
                        "status": "invalid_checksum",
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                    }
                )
            else:
                valid_cnpjs.append(cnpj)

        if not valid_cnpjs:
            Actor.log.info(
                f"Finished: total_input={len(raw_cnpjs)}, unique={len(unique_cnpjs)}, "
                f"invalid_checksum={invalid_count}, billed=0."
            )
            return

        headers = {"User-Agent": _build_user_agent(contact_email)}
        semaphore = asyncio.Semaphore(max_concurrency)
        router = ProviderRouter()

        ok_billed = 0
        not_found_count = 0
        unavailable_count = 0
        limit_stopped = False

        ssl_context = ssl.create_default_context()
        async with httpx.AsyncClient(headers=headers, verify=ssl_context) as client:
            screener = await initialize_sanctions_screener(
                client,
                include_sanctions=include_sanctions,
                custom_url=sanctions_csv_url,
                byok_api_key=portal_api_key,
                cache_store_name=sanctions_cache_store_name,
                cache_ttl_days=sanctions_cache_ttl_days,
            )

            idx = 0
            while idx < len(valid_cnpjs):
                remaining_budget = _remaining_event_budget(EVENT_NAME)
                if remaining_budget is not None and remaining_budget <= 0:
                    Actor.log.info("User charge limit reached before next batch; stopping without extra API calls.")
                    limit_stopped = True
                    break

                batch_size = max_concurrency if remaining_budget is None else min(max_concurrency, remaining_budget)
                batch = valid_cnpjs[idx : idx + batch_size]
                idx += len(batch)

                results = await asyncio.gather(
                    *(
                        _process_valid_cnpj(
                            cnpj,
                            client=client,
                            semaphore=semaphore,
                            router=router,
                            screener=screener,
                        )
                        for cnpj in batch
                    )
                )

                for record, billable in results:
                    if billable:
                        charge_result = await Actor.push_data(record, charged_event_name=EVENT_NAME)
                        ok_billed += 1
                        if getattr(charge_result, "event_charge_limit_reached", False):
                            Actor.log.info("Maximum user charge limit reached after push_data; stopping run.")
                            limit_stopped = True
                            break
                    else:
                        if record["status"] == "not_found":
                            not_found_count += 1
                        else:
                            unavailable_count += 1
                        await Actor.push_data(record)

                if limit_stopped:
                    break

        elapsed = round(time.monotonic() - started_at, 2)
        Actor.log.info(
            f"Run summary: input={len(raw_cnpjs)}, unique={len(unique_cnpjs)}, valid={len(valid_cnpjs)}, "
            f"invalid_checksum={invalid_count}, ok_billed={ok_billed}, not_found={not_found_count}, "
            f"unavailable={unavailable_count}, sanctions_mode={screener.mode}, "
            f"cache_hit={screener.cache_hit}, limit_stopped={limit_stopped}, elapsed_s={elapsed}"
        )
