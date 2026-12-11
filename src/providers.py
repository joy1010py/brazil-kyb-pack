"""Multi-provider Brazilian CNPJ open-data client with failover, cooldowns, and schema normalization."""

import asyncio
import random
import re
import time
from typing import Any

import httpx

BRASILAPI_URL = "https://brasilapi.com.br/api/cnpj/v1/{cnpj}"
MINHARECEITA_URL = "https://minhareceita.org/{cnpj}"
CNPJWS_URL = "https://publica.cnpj.ws/cnpj/{cnpj}"
OPENCMPJA_URL = "https://open.cnpja.com/office/{cnpj}"

PROVIDERS: tuple[tuple[str, str], ...] = (
    ("brasilapi", BRASILAPI_URL),
    ("minhareceita", MINHARECEITA_URL),
    ("cnpjws", CNPJWS_URL),
    ("opencnpja", OPENCMPJA_URL),
)


def _digits_only(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\D", "", str(value))


def _to_float(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def normalize_brasilapi_like(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize responses from BrasilAPI and Minha Receita (shared Receita schema)."""
    qsa = data.get("qsa") or []
    partners = [
        {
            "nome": _clean_str(p.get("nome_socio")) or "",
            "qualificacao": _clean_str(p.get("qualificacao_socio")) or "",
        }
        for p in qsa
        if isinstance(p, dict)
    ]
    situacao = (_clean_str(data.get("descricao_situacao_cadastral")) or "").upper()
    matriz_filial_id = data.get("identificador_matriz_filial")
    matriz_filial_desc = (_clean_str(data.get("descricao_identificador_matriz_filial")) or "").upper()
    is_branch = matriz_filial_id == 2 or matriz_filial_desc == "FILIAL"

    return {
        "razao_social": _clean_str(data.get("razao_social")),
        "nome_fantasia": _clean_str(data.get("nome_fantasia")),
        "situacao_cadastral": situacao or None,
        "data_inicio_atividade": _clean_str(data.get("data_inicio_atividade")),
        "capital_social": _to_float(data.get("capital_social")),
        "cnae_fiscal": _digits_only(data.get("cnae_fiscal")) or None,
        "cnae_fiscal_descricao": _clean_str(data.get("cnae_fiscal_descricao")),
        "uf": (_clean_str(data.get("uf")) or "").upper() or None,
        "municipio": _clean_str(data.get("municipio")),
        "natureza_juridica": _clean_str(data.get("natureza_juridica")),
        "codigo_natureza_juridica": _digits_only(data.get("codigo_natureza_juridica")) or None,
        "is_branch": is_branch,
        "porte": _clean_str(data.get("porte")),
        "partners": partners,
        "data_source_type": "open_data_monthly_snapshot",
    }


def normalize_cnpjws(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize responses from publica.cnpj.ws."""
    est = data.get("estabelecimento") or {}
    natureza = data.get("natureza_juridica") or {}
    porte = data.get("porte") or {}
    atividade = est.get("atividade_principal") or {}
    estado = est.get("estado") or {}
    cidade = est.get("cidade") or {}
    socios = data.get("socios") or []

    partners = []
    for s in socios:
        if not isinstance(s, dict):
            continue
        qual = s.get("qualificacao_socio") or {}
        qual_desc = qual.get("descricao") if isinstance(qual, dict) else qual
        partners.append(
            {
                "nome": _clean_str(s.get("nome")) or "",
                "qualificacao": _clean_str(qual_desc) or "",
            }
        )

    tipo = (_clean_str(est.get("tipo")) or "").upper()
    situacao = (_clean_str(est.get("situacao_cadastral")) or "").upper()
    porte_val = porte.get("descricao") if isinstance(porte, dict) else porte

    return {
        "razao_social": _clean_str(data.get("razao_social")),
        "nome_fantasia": _clean_str(est.get("nome_fantasia")),
        "situacao_cadastral": situacao or None,
        "data_inicio_atividade": _clean_str(est.get("data_inicio_atividade")),
        "capital_social": _to_float(data.get("capital_social")),
        "cnae_fiscal": _digits_only(atividade.get("id")) or None,
        "cnae_fiscal_descricao": _clean_str(atividade.get("descricao")),
        "uf": (_clean_str(estado.get("sigla")) or "").upper() or None,
        "municipio": _clean_str(cidade.get("nome")),
        "natureza_juridica": _clean_str(natureza.get("descricao")),
        "codigo_natureza_juridica": _digits_only(natureza.get("id")) or None,
        "is_branch": tipo == "FILIAL",
        "porte": _clean_str(porte_val),
        "partners": partners,
        "data_source_type": "open_data_monthly_snapshot",
    }


def normalize_opencnpja(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize responses from open.cnpja.com."""
    company = data.get("company") or {}
    nature = company.get("nature") or {}
    size = company.get("size") or {}
    status = data.get("status") or {}
    address = data.get("address") or {}
    main_activity = data.get("mainActivity") or {}
    members = company.get("members") or []

    partners = []
    for m in members:
        if not isinstance(m, dict):
            continue
        person = m.get("person") or {}
        role = m.get("role") or {}
        partners.append(
            {
                "nome": _clean_str(person.get("name")) or "",
                "qualificacao": _clean_str(role.get("text")) or "",
            }
        )

    head = data.get("head")
    is_branch = head is False
    situacao = (_clean_str(status.get("text")) or "").upper()

    return {
        "razao_social": _clean_str(company.get("name")),
        "nome_fantasia": _clean_str(data.get("alias")),
        "situacao_cadastral": situacao or None,
        "data_inicio_atividade": _clean_str(data.get("founded")),
        "capital_social": _to_float(company.get("equity")),
        "cnae_fiscal": _digits_only(main_activity.get("id")) or None,
        "cnae_fiscal_descricao": _clean_str(main_activity.get("text")),
        "uf": (_clean_str(address.get("state")) or "").upper() or None,
        "municipio": _clean_str(address.get("city")),
        "natureza_juridica": _clean_str(nature.get("text")),
        "codigo_natureza_juridica": _digits_only(nature.get("id")) or None,
        "is_branch": is_branch,
        "porte": _clean_str(size.get("acronym") or size.get("text")),
        "partners": partners,
        "data_source_type": "open_data_monthly_snapshot",
    }


def normalize_provider_payload(source_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Dispatch payload normalization to the matching provider adapter."""
    if source_name in ("brasilapi", "minhareceita"):
        return normalize_brasilapi_like(payload)
    if source_name == "cnpjws":
        return normalize_cnpjws(payload)
    if source_name == "opencnpja":
        return normalize_opencnpja(payload)
    raise ValueError(f"Unsupported provider: {source_name}")


class ProviderRouter:
    """Routes CNPJ lookups across 4 public providers with cooldowns and jittered backoff."""

    def __init__(self, cooldown_seconds: float = 45.0) -> None:
        self.cooldown_seconds = cooldown_seconds
        self._cooldown_until: dict[str, float] = {}

    def _in_cooldown(self, provider: str) -> bool:
        return time.monotonic() < self._cooldown_until.get(provider, 0.0)

    def _set_cooldown(self, provider: str, seconds: float | None = None) -> None:
        duration = seconds if seconds is not None else self.cooldown_seconds
        self._cooldown_until[provider] = time.monotonic() + duration

    async def fetch_cnpj(
        self,
        client: httpx.AsyncClient,
        cnpj: str,
    ) -> tuple[dict[str, Any] | None, str, str]:
        """Fetch and normalize company data.

        Returns:
            (normalized_data, lookup_status, source_name)
            lookup_status is one of: 'ok', 'not_found', 'unavailable'.
        """
        not_found_sources: list[str] = []

        for source_name, url_template in PROVIDERS:
            if self._in_cooldown(source_name):
                continue

            url = url_template.format(cnpj=cnpj)
            for attempt in range(2):
                try:
                    resp = await client.get(url, timeout=15.0)

                    if resp.status_code == 200:
                        payload = resp.json()
                        return normalize_provider_payload(source_name, payload), "ok", source_name

                    if resp.status_code == 404:
                        not_found_sources.append(source_name)
                        # BrasilAPI & Minha Receita share the same Receita Federal dataset.
                        # If both report 404, avoid burning stricter quotas on cnpjws/opencnpja.
                        if "brasilapi" in not_found_sources and "minhareceita" in not_found_sources:
                            return None, "not_found", "+".join(not_found_sources)
                        break

                    mitigated = resp.headers.get("x-vercel-mitigated", "").lower() == "deny"
                    if resp.status_code == 429 or mitigated:
                        retry_after = resp.headers.get("retry-after")
                        cooldown = float(retry_after) if retry_after and retry_after.isdigit() else self.cooldown_seconds
                        self._set_cooldown(source_name, cooldown)
                        break

                    if resp.status_code in (403, 500, 502, 503, 504):
                        if attempt == 0:
                            await asyncio.sleep(0.8 + random.uniform(0.1, 0.5))
                            continue
                        self._set_cooldown(source_name, 15.0)
                        break

                    # Other unexpected 4xx responses
                    break

                except (httpx.RequestError, ValueError):
                    if attempt == 0:
                        await asyncio.sleep(0.7 + random.uniform(0.1, 0.4))
                        continue
                    self._set_cooldown(source_name, 15.0)
                    break

        if not_found_sources:
            return None, "not_found", "+".join(not_found_sources)

        return None, "unavailable", "unavailable"
