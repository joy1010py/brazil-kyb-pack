"""Deterministic validation for numeric and alphanumeric Brazilian CNPJs (IN RFB 2.229/2024)."""

import re

_WEIGHTS_DV1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_WEIGHTS_DV2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_BASE_PATTERN = re.compile(r"^[0-9A-Z]{12}[0-9]{2}$")


def clean_cnpj(raw: str | None) -> str:
    """Strip formatting characters and normalize alphanumeric CNPJs to uppercase."""
    if not raw:
        return ""
    return re.sub(r"[^0-9A-Za-z]", "", str(raw)).upper()


def is_alphanumeric_cnpj(cnpj: str) -> bool:
    """Return True if the cleaned 14-char CNPJ uses letters in its 12-char base."""
    return len(cnpj) == 14 and any("A" <= ch <= "Z" for ch in cnpj[:12])


def _char_value(ch: str) -> int:
    """Convert ASCII character to Modulo 11 numeric weight value (ord(ch) - 48)."""
    return ord(ch) - 48


def _calc_dv(prefix: str, weights: tuple[int, ...]) -> str:
    total = sum(_char_value(ch) * w for ch, w in zip(prefix, weights))
    remainder = total % 11
    return "0" if remainder < 2 else str(11 - remainder)


def compute_cnpj_check_digits(base12: str) -> str:
    """Compute the two Modulo 11 check digits for a 12-character numeric or alphanumeric base."""
    normalized = clean_cnpj(base12)
    if len(normalized) != 12 or not re.fullmatch(r"[0-9A-Z]{12}", normalized):
        raise ValueError("CNPJ base must be exactly 12 alphanumeric characters [0-9A-Z].")
    dv1 = _calc_dv(normalized, _WEIGHTS_DV1)
    dv2 = _calc_dv(normalized + dv1, _WEIGHTS_DV2)
    return dv1 + dv2


def is_valid_cnpj(cnpj: str) -> bool:
    """Validate numeric and alphanumeric CNPJ format and Modulo 11 check digits."""
    if not cnpj or not _BASE_PATTERN.fullmatch(cnpj):
        return False
    if cnpj == cnpj[0] * 14:
        return False
    expected_dvs = compute_cnpj_check_digits(cnpj[:12])
    return cnpj[-2:] == expected_dvs
