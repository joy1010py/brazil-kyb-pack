"""Offline deterministic unit tests for Brazil KYB & Risk Pack."""

import io
import zipfile
from datetime import date

from src.cnpj import clean_cnpj, compute_cnpj_check_digits, is_alphanumeric_cnpj, is_valid_cnpj
from src.providers import normalize_provider_payload
from src.sanctions import parse_sanctions_payload
from src.scoring import compute_kyb_risk


def test_numeric_cnpj_validation() -> None:
    assert clean_cnpj("00.000.000/0001-91") == "00000000000191"
    assert is_valid_cnpj("00000000000191") is True
    assert is_valid_cnpj("19131243000197") is True
    assert is_alphanumeric_cnpj("19131243000197") is False

    # Bad check digits, repeated digits, wrong lengths
    assert is_valid_cnpj("19131243000190") is False
    assert is_valid_cnpj("11111111111111") is False
    assert is_valid_cnpj("00000000000000") is False
    assert is_valid_cnpj("12345") is False


def test_alphanumeric_cnpj_validation_rfb_2026() -> None:
    base = "12ABC3450001"
    dvs = compute_cnpj_check_digits(base)
    valid_alnum = base + dvs

    assert len(valid_alnum) == 14
    assert is_valid_cnpj(valid_alnum) is True
    assert is_alphanumeric_cnpj(valid_alnum) is True
    assert is_valid_cnpj(clean_cnpj("12.abc.345/0001-" + dvs)) is True

    # Alter last check digit -> invalid
    bad_dv = str((int(dvs[-1]) + 1) % 10)
    assert is_valid_cnpj(base + dvs[0] + bad_dv) is False

    # Letters in check digit positions are never valid
    assert is_valid_cnpj(base + "AB") is False


def test_provider_normalizers_parity() -> None:
    brasilapi_payload = {
        "razao_social": "EMPRESA EXEMPLO LTDA",
        "nome_fantasia": "EXEMPLO",
        "descricao_situacao_cadastral": "ATIVA",
        "data_inicio_atividade": "2020-05-10",
        "capital_social": 100000,
        "cnae_fiscal": 6201501,
        "cnae_fiscal_descricao": "Desenvolvimento de programas",
        "uf": "SP",
        "municipio": "SAO PAULO",
        "natureza_juridica": "Sociedade Empresária Limitada",
        "codigo_natureza_juridica": 2062,
        "identificador_matriz_filial": 1,
        "porte": "DEMAIS",
        "qsa": [{"nome_socio": "JOAO SILVA", "qualificacao_socio": "Sócio-Administrador"}],
    }
    cnpjws_payload = {
        "razao_social": "EMPRESA EXEMPLO LTDA",
        "capital_social": "100000.00",
        "natureza_juridica": {"id": "2062", "descricao": "Sociedade Empresária Limitada"},
        "porte": {"id": "05", "descricao": "DEMAIS"},
        "estabelecimento": {
            "nome_fantasia": "EXEMPLO",
            "situacao_cadastral": "Ativa",
            "tipo": "Matriz",
            "data_inicio_atividade": "2020-05-10",
            "atividade_principal": {"id": "6201501", "descricao": "Desenvolvimento de programas"},
            "estado": {"sigla": "SP"},
            "cidade": {"nome": "SAO PAULO"},
        },
        "socios": [{"nome": "JOAO SILVA", "qualificacao_socio": {"descricao": "Sócio-Administrador "}}],
    }
    opencnpja_payload = {
        "alias": "EXEMPLO",
        "founded": "2020-05-10",
        "head": True,
        "status": {"id": 2, "text": "Ativa"},
        "address": {"state": "SP", "city": "SAO PAULO"},
        "mainActivity": {"id": 6201501, "text": "Desenvolvimento de programas"},
        "company": {
            "name": "EMPRESA EXEMPLO LTDA",
            "equity": 100000,
            "nature": {"id": 2062, "text": "Sociedade Empresária Limitada"},
            "size": {"acronym": "DEMAIS"},
            "members": [{"person": {"name": "JOAO SILVA"}, "role": {"text": "Sócio-Administrador"}}],
        },
    }

    n1 = normalize_provider_payload("brasilapi", brasilapi_payload)
    n2 = normalize_provider_payload("minhareceita", brasilapi_payload)
    n3 = normalize_provider_payload("cnpjws", cnpjws_payload)
    n4 = normalize_provider_payload("opencnpja", opencnpja_payload)

    for field in (
        "razao_social",
        "nome_fantasia",
        "situacao_cadastral",
        "data_inicio_atividade",
        "capital_social",
        "cnae_fiscal",
        "cnae_fiscal_descricao",
        "uf",
        "municipio",
        "natureza_juridica",
        "codigo_natureza_juridica",
        "is_branch",
        "porte",
        "partners",
    ):
        assert n1[field] == n2[field] == n3[field] == n4[field], f"Mismatch on field {field}"


def test_scoring_edge_cases() -> None:
    # Non-profit association (3999) with 0 declared capital -> LOW risk, no false ZERO_DECLARED_CAPITAL
    assoc = {
        "situacao_cadastral": "ATIVA",
        "capital_social": 0.0,
        "codigo_natureza_juridica": "3999",
        "natureza_juridica": "Associação Privada",
        "is_branch": False,
        "partners": [{"nome": "DIRETOR", "qualificacao": "Diretor"}],
        "data_inicio_atividade": "2013-10-03",
    }
    score, level, flags = compute_kyb_risk(assoc, False, reference_date=date(2026, 12, 11))
    assert score == 0
    assert level == "LOW"
    assert flags == []

    # Empresário Individual (2135) with empty QSA -> exempt from EMPTY_QSA_PARTNERS
    ei = {
        "situacao_cadastral": "ATIVA",
        "capital_social": 5000.0,
        "codigo_natureza_juridica": "2135",
        "natureza_juridica": "Empresário (Individual)",
        "is_branch": False,
        "partners": [],
        "data_inicio_atividade": "2020-01-01",
    }
    score, level, flags = compute_kyb_risk(ei, False, reference_date=date(2026, 12, 11))
    assert score == 0
    assert level == "LOW"
    assert flags == []

    # Filial -> exempt from empty QSA & zero capital
    branch = {
        "situacao_cadastral": "ATIVA",
        "capital_social": 0.0,
        "codigo_natureza_juridica": "2062",
        "natureza_juridica": "Sociedade Empresária Limitada",
        "is_branch": True,
        "partners": [],
        "data_inicio_atividade": "2018-06-01",
    }
    score, level, flags = compute_kyb_risk(branch, False, reference_date=date(2026, 12, 11))
    assert score == 0
    assert level == "LOW"
    assert flags == []

    # Cross-year boundary young company (Dec 2025 -> Jan 2026 = <365 days)
    young = {
        "situacao_cadastral": "ATIVA",
        "capital_social": 10000.0,
        "codigo_natureza_juridica": "2062",
        "natureza_juridica": "Sociedade Empresária Limitada",
        "is_branch": False,
        "partners": [{"nome": "SOCIO", "qualificacao": "Sócio"}],
        "data_inicio_atividade": "2025-12-15",
    }
    score, level, flags = compute_kyb_risk(young, False, reference_date=date(2026, 1, 20))
    assert score == 15
    assert "COMPANY_UNDER_1_YEAR" in flags

    # Sanctioned + inactive -> capped at 100, HIGH
    sanctioned = {
        "situacao_cadastral": "BAIXADA",
        "capital_social": 0.0,
        "codigo_natureza_juridica": "2062",
        "natureza_juridica": "Sociedade Empresária Limitada",
        "is_branch": False,
        "partners": [],
        "data_inicio_atividade": "2010-01-01",
    }
    score, level, flags = compute_kyb_risk(
        sanctioned,
        True,
        [{"registry": "CEIS", "category": "Inidoneidade", "agency": "CGU", "start_date": "01/01/2024", "end_date": ""}],
        reference_date=date(2026, 12, 11),
    )
    assert score == 100
    assert level == "HIGH"
    assert "SANCTION_LIST_MATCH" in flags
    assert "SANCTION_CEIS" in flags
    assert "STATUS_BAIXADA" in flags

    # Unchecked sanctions -> explicit flag, not silent False
    _, _, unchecked_flags = compute_kyb_risk(assoc, None, reference_date=date(2026, 12, 11))
    assert "SANCTIONS_NOT_CHECKED" in unchecked_flags


def test_ceis_latin1_zip_parser() -> None:
    csv_content = (
        '"CADASTRO";"CÓDIGO DA SANÇÃO";"TIPO DE PESSOA";"CPF OU CNPJ DO SANCIONADO";'
        '"NOME DO SANCIONADO";"CATEGORIA DA SANÇÃO";"DATA INÍCIO SANÇÃO";"DATA FINAL SANÇÃO";"ÓRGÃO SANCIONADOR"\n'
        '"CEIS";"1";"F";"20747810753";"PESSOA FISICA";"Multa";"01/01/2025";"";"CGU"\n'
        '"CEIS";"2";"J";"03890190000158";"CONSTRUTORA CBA LTDA";"Declaração de Inidoneidade";"14/12/2012";"";"ÓRGÃO PÚBLICO"\n'
    ).encode("latin-1")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("20261210_CEIS.csv", csv_content)

    index, count = parse_sanctions_payload(buf.getvalue(), "CEIS")
    assert count == 1
    assert "03890190000158" in index
    assert "20747810753" not in index
    assert index["03890190000158"][0]["registry"] == "CEIS"
    assert index["03890190000158"][0]["agency"] == "ÓRGÃO PÚBLICO"
