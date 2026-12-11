"""Deterministic, auditable KYB risk scoring engine."""

from datetime import date, datetime, timezone
from typing import Any

# Natureza Jurídica codes exempt from empty QSA / zero capital false-positive penalties
_NON_PROFIT_OR_PUBLIC_PREFIXES = ("1", "3")  # 1xxx Administração Pública, 3xxx Entidades Sem Fins Lucrativos
_INDIVIDUAL_NATURE_CODES = {"2135", "2305"}  # Empresário Individual, EIRELI


def _parse_start_date(raw_date: str | None) -> date | None:
    if not raw_date:
        return None
    text = raw_date.strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def compute_kyb_risk(
    company: dict[str, Any],
    sanction_match: bool | None,
    sanctions_details: list[dict[str, str]] | None = None,
    *,
    reference_date: date | None = None,
) -> tuple[int, str, list[str]]:
    """Compute deterministic KYB risk score (0-100), risk level, and audit flags."""
    score = 0
    flags: list[str] = []

    situacao = str(company.get("situacao_cadastral") or "").strip().upper()
    if situacao != "ATIVA":
        score += 55
        flags.append(f"STATUS_{situacao or 'UNKNOWN'}")

    if sanction_match is True:
        score += 50
        flags.append("SANCTION_LIST_MATCH")
        registries = sorted(
            {
                str(item.get("registry") or "").strip().upper()
                for item in (sanctions_details or [])
                if item.get("registry")
            }
        )
        for reg in registries:
            flags.append(f"SANCTION_{reg}")
    elif sanction_match is None:
        flags.append("SANCTIONS_NOT_CHECKED")

    is_branch = bool(company.get("is_branch", False))
    nat_code = str(company.get("codigo_natureza_juridica") or "").strip()
    nat_desc = str(company.get("natureza_juridica") or "").upper()

    capital = float(company.get("capital_social") or 0.0)
    exempt_zero_capital = is_branch or nat_code.startswith(_NON_PROFIT_OR_PUBLIC_PREFIXES)
    if capital <= 0 and not exempt_zero_capital:
        score += 10
        flags.append("ZERO_DECLARED_CAPITAL")

    partners = company.get("partners") or []
    exempt_empty_qsa = (
        is_branch
        or nat_code in _INDIVIDUAL_NATURE_CODES
        or "INDIVIDUAL" in nat_desc
        or "MICROEMPREENDEDOR" in nat_desc
    )
    if not partners and not exempt_empty_qsa:
        score += 10
        flags.append("EMPTY_QSA_PARTNERS")

    start_dt = _parse_start_date(company.get("data_inicio_atividade"))
    if start_dt is not None:
        today = reference_date or datetime.now(timezone.utc).date()
        age_days = (today - start_dt).days
        if 0 <= age_days < 365:
            score += 15
            flags.append("COMPANY_UNDER_1_YEAR")

    score = min(score, 100)
    level = "HIGH" if score >= 50 else "MEDIUM" if score >= 20 else "LOW"
    return score, level, flags
