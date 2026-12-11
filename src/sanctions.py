"""CEIS & CNEP sanctions screening via official Portal da Transparência open data + optional BYOK."""

import asyncio
import codecs
import csv
import io
import itertools
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx
from apify import Actor

from .cnpj import clean_cnpj

CEIS_ZIP_URL = "https://portaldatransparencia.gov.br/download-de-dados/ceis/{date_str}"
CNEP_ZIP_URL = "https://portaldatransparencia.gov.br/download-de-dados/cnep/{date_str}"
BYOK_CEIS_URL = "https://api.portaldatransparencia.gov.br/api-de-dados/ceis"
BYOK_CNEP_URL = "https://api.portaldatransparencia.gov.br/api-de-dados/cnep"
CACHE_RECORD_KEY = "sanctions_index_v1"
MAX_DATE_LOOKBACK_DAYS = 10


def _detect_encoding(sample: bytes) -> str:
    """Detect encoding from a leading byte sample without decoding the full file."""
    if sample.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    try:
        codecs.getincrementaldecoder("utf-8")().decode(sample, final=False)
        return "utf-8"
    except UnicodeDecodeError:
        return "latin-1"


def _parse_text_stream(
    text_stream: io.TextIOBase,
    registry_label: str,
    index: dict[str, list[dict[str, str]]],
) -> int:
    first_line = text_stream.readline()
    if not first_line:
        return 0

    delimiter = ";" if first_line.count(";") >= first_line.count(",") else ","
    fieldnames = next(csv.reader([first_line], delimiter=delimiter), [])

    doc_col = next(
        (col for col in fieldnames if "CNPJ" in col.upper() or ("SANCIONADO" in col.upper() and "CPF" in col.upper())),
        None,
    )
    person_type_col = next((col for col in fieldnames if "TIPO DE PESSOA" in col.upper()), None)
    category_col = next((col for col in fieldnames if "CATEGORIA" in col.upper()), None)
    agency_col = next(
        (col for col in fieldnames if "ÓRGÃO SANCIONADOR" in col.upper() or "ORGAO SANCIONADOR" in col.upper()),
        None,
    )
    start_col = next((col for col in fieldnames if "INÍCIO" in col.upper() or "INICIO" in col.upper()), None)
    end_col = next((col for col in fieldnames if "FINAL" in col.upper() or "FIM" in col.upper()), None)
    registry_col = next((col for col in fieldnames if col.strip().upper() == "CADASTRO"), None)

    matched_rows = 0

    if doc_col:
        reader = csv.DictReader(text_stream, fieldnames=fieldnames, delimiter=delimiter)
        for row in reader:
            if person_type_col:
                ptype = (row.get(person_type_col) or "").strip().upper()
                if ptype and ptype != "J":
                    continue
            cnpj = clean_cnpj(row.get(doc_col))
            if len(cnpj) != 14:
                continue

            reg = (row.get(registry_col) or registry_label).strip().upper() if registry_col else registry_label
            cat = (row.get(category_col) or "").strip() if category_col else ""
            agency = (row.get(agency_col) or "").strip() if agency_col else ""
            start_dt = (row.get(start_col) or "").strip() if start_col else ""
            end_dt = (row.get(end_col) or "").strip() if end_col else ""

            existing = index.get(cnpj)
            if existing and any(
                item["registry"] == reg and item["category"] == cat and item["start_date"] == start_dt
                for item in existing
            ):
                continue

            index.setdefault(cnpj, []).append(
                {
                    "registry": reg,
                    "category": cat,
                    "agency": agency,
                    "start_date": start_dt,
                    "end_date": end_dt,
                }
            )
            matched_rows += 1
    else:
        raw_reader = csv.reader(itertools.chain([first_line], text_stream), delimiter=delimiter)
        for row in raw_reader:
            for cell in row[:6]:
                cnpj = clean_cnpj(cell)
                if len(cnpj) == 14:
                    existing = index.get(cnpj)
                    if not existing or not any(item["registry"] == registry_label for item in existing):
                        index.setdefault(cnpj, []).append(
                            {
                                "registry": registry_label,
                                "category": "",
                                "agency": "",
                                "start_date": "",
                                "end_date": "",
                            }
                        )
                        matched_rows += 1
                    break

    return matched_rows


def parse_sanctions_payload(
    raw_bytes: bytes,
    registry_label: str,
    index: dict[str, list[dict[str, str]]] | None = None,
) -> tuple[dict[str, list[dict[str, str]]], int]:
    """Stream-parse CEIS/CNEP CSV or ZIP bytes into a compact PJ CNPJ -> sanctions index."""
    if index is None:
        index = {}

    if raw_bytes[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")] or zf.namelist()
            if not csv_names:
                raise ValueError("ZIP archive is empty.")
            csv_name = csv_names[0]
            with zf.open(csv_name) as sample_fh:
                encoding = _detect_encoding(sample_fh.read(8192))
            with zf.open(csv_name) as fh, io.TextIOWrapper(
                fh, encoding=encoding, errors="replace", newline=""
            ) as text_stream:
                matched_rows = _parse_text_stream(text_stream, registry_label, index)
        return index, matched_rows

    encoding = _detect_encoding(raw_bytes[:8192])
    with io.BytesIO(raw_bytes) as bio, io.TextIOWrapper(
        bio, encoding=encoding, errors="replace", newline=""
    ) as text_stream:
        matched_rows = _parse_text_stream(text_stream, registry_label, index)
    return index, matched_rows


async def _download_latest_official_zip(
    client: httpx.AsyncClient,
    kind: str,
    url_template: str,
) -> tuple[bytes, str]:
    """Download the most recent available daily snapshot ZIP for CEIS or CNEP."""
    today = datetime.now(timezone.utc).date()
    last_status: int | str = "unknown"
    for delta in range(MAX_DATE_LOOKBACK_DAYS):
        date_str = (today - timedelta(days=delta)).strftime("%Y%m%d")
        url = url_template.format(date_str=date_str)
        try:
            resp = await client.get(url, timeout=45.0, follow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 100 and resp.content[:2] == b"PK":
                return resp.content, date_str
            last_status = resp.status_code
        except httpx.RequestError as exc:
            last_status = str(exc)
    raise RuntimeError(f"Unable to fetch official {kind.upper()} snapshot in last {MAX_DATE_LOOKBACK_DAYS} days (last={last_status}).")


@dataclass
class SanctionsScreener:
    """Handles open-data snapshot caching and optional BYOK live sanctions lookups."""

    checked: bool = False
    mode: str = "disabled"
    sources: list[str] = field(default_factory=list)
    snapshot_dates: dict[str, str] = field(default_factory=dict)
    index: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    cache_hit: bool = False
    byok_api_key: str | None = None
    _byok_disabled: bool = False
    _open_fallback_attempted: bool = False
    _cache_store_name: str = ""
    _cache_ttl_days: int = 7

    async def check_cnpj(self, client: httpx.AsyncClient, cnpj: str) -> tuple[bool | None, list[dict[str, str]], str]:
        """Screen a single CNPJ and return (sanction_match, details, effective_mode)."""
        if self.byok_api_key and not self._byok_disabled:
            byok_result = await self._query_byok_api(client, cnpj)
            if byok_result is not None:
                return len(byok_result) > 0, byok_result, "byok_api"
            # BYOK failed/rejected -> disable BYOK for remaining items and fall back to open data
            self._byok_disabled = True
            if not self._open_fallback_attempted:
                self._open_fallback_attempted = True
                await self._load_open_data(client)

        if not self.checked:
            return None, [], self.mode

        details = self.index.get(cnpj, [])
        return len(details) > 0, details, self.mode

    async def _query_byok_api(self, client: httpx.AsyncClient, cnpj: str) -> list[dict[str, str]] | None:
        headers = {
            "Accept": "application/json",
            "chave-api-dados": self.byok_api_key or "",
        }
        details: list[dict[str, str]] = []

        async def fetch_registry(url: str, registry: str) -> list[dict[str, str]] | None:
            resp = await client.get(
                url,
                headers=headers,
                params={"codigoSancionado": cnpj, "pagina": 1},
                timeout=15.0,
            )
            if resp.status_code in (401, 403):
                Actor.log.warning(f"BYOK Portal da Transparência returned HTTP {resp.status_code}; falling back to open-data snapshot.")
                return None
            if resp.status_code >= 500 or resp.status_code == 429:
                Actor.log.warning(f"BYOK Portal da Transparência unavailable (HTTP {resp.status_code}); falling back to open-data snapshot.")
                return None
            resp.raise_for_status()
            rows = resp.json()
            if not isinstance(rows, list):
                return []
            parsed: list[dict[str, str]] = []
            for item in rows:
                if not isinstance(item, dict):
                    continue
                tipo = item.get("tipoSancao") or {}
                orgao = item.get("orgaoSancionador") or {}
                parsed.append(
                    {
                        "registry": registry,
                        "category": str(tipo.get("descricaoResumida") or tipo.get("descricaoPortal") or "").strip(),
                        "agency": str(orgao.get("nome") or "").strip(),
                        "start_date": str(item.get("dataInicioSancao") or "").strip(),
                        "end_date": str(item.get("dataFimSancao") or "").strip(),
                    }
                )
            return parsed

        try:
            ceis_res, cnep_res = await asyncio.gather(
                fetch_registry(BYOK_CEIS_URL, "CEIS"),
                fetch_registry(BYOK_CNEP_URL, "CNEP"),
            )
            if ceis_res is None or cnep_res is None:
                return None
            details.extend(ceis_res)
            details.extend(cnep_res)
            return details
        except Exception as exc:
            Actor.log.warning(f"BYOK Portal da Transparência request failed ({exc}); falling back to open-data snapshot.")
            return None

    async def _load_open_data(self, client: httpx.AsyncClient) -> None:
        kv_store = None
        if self._cache_store_name and self._cache_ttl_days > 0:
            try:
                kv_store = await Actor.open_key_value_store(name=self._cache_store_name)
                cached = await kv_store.get_value(CACHE_RECORD_KEY)
                if isinstance(cached, dict) and cached.get("updated_at") and isinstance(cached.get("index"), dict):
                    updated_at = datetime.fromisoformat(cached["updated_at"])
                    if updated_at.tzinfo is None:
                        updated_at = updated_at.replace(tzinfo=timezone.utc)
                    age = datetime.now(timezone.utc) - updated_at
                    if age < timedelta(days=self._cache_ttl_days):
                        self.index = cached["index"]
                        self.sources = list(cached.get("sources") or ["CEIS", "CNEP"])
                        self.snapshot_dates = dict(cached.get("snapshot_dates") or {})
                        self.checked = True
                        self.cache_hit = True
                        self.mode = "open_data_cache"
                        Actor.log.info(
                            f"Loaded {len(self.index)} sanctioned PJ CNPJs from KV cache "
                            f"(snapshots={self.snapshot_dates}, age={age.days}d)."
                        )
                        return
            except Exception as exc:
                Actor.log.warning(f"Unable to read sanctions KV cache '{self._cache_store_name}' ({exc}); downloading fresh snapshot.")
                kv_store = None

        try:
            index: dict[str, list[dict[str, str]]] = {}

            # Download and stream-parse sequentially to keep peak memory well under 256 MB
            ceis_bytes, ceis_date = await _download_latest_official_zip(client, "ceis", CEIS_ZIP_URL)
            parse_sanctions_payload(ceis_bytes, "CEIS", index=index)
            del ceis_bytes

            cnep_bytes, cnep_date = await _download_latest_official_zip(client, "cnep", CNEP_ZIP_URL)
            parse_sanctions_payload(cnep_bytes, "CNEP", index=index)
            del cnep_bytes

            self.index = index
            self.sources = ["CEIS", "CNEP"]
            self.snapshot_dates = {"CEIS": ceis_date, "CNEP": cnep_date}
            self.checked = True
            self.cache_hit = False
            self.mode = "open_data_live"

            Actor.log.info(
                f"Downloaded official CEIS ({ceis_date}) & CNEP ({cnep_date}): "
                f"{len(self.index)} unique sanctioned PJ CNPJs indexed."
            )

            if kv_store is not None:
                try:
                    await kv_store.set_value(
                        CACHE_RECORD_KEY,
                        {
                            "updated_at": datetime.now(timezone.utc).isoformat(),
                            "sources": self.sources,
                            "snapshot_dates": self.snapshot_dates,
                            "index": self.index,
                        },
                    )
                    Actor.log.info(f"Saved CEIS/CNEP index to KV store '{self._cache_store_name}'.")
                except Exception as exc:
                    Actor.log.warning(f"Failed to persist sanctions KV cache ({exc}); continuing.")
        except Exception as exc:
            self.checked = False
            self.mode = "failed"
            Actor.log.warning(f"Official CEIS/CNEP download failed ({exc}); sanction_match will be null.")


async def initialize_sanctions_screener(
    client: httpx.AsyncClient,
    *,
    include_sanctions: bool,
    custom_url: str | None,
    byok_api_key: str | None,
    cache_store_name: str | None,
    cache_ttl_days: int,
) -> SanctionsScreener:
    """Initialize sanctions screener according to input preferences."""
    screener = SanctionsScreener(
        byok_api_key=(byok_api_key or "").strip() or None,
        _cache_store_name=(cache_store_name or "").strip(),
        _cache_ttl_days=max(0, int(cache_ttl_days)),
    )

    if not include_sanctions:
        screener.checked = False
        screener.mode = "disabled"
        return screener

    if screener.byok_api_key:
        screener.checked = True
        screener.mode = "byok_api"
        screener.sources = ["CEIS", "CNEP"]
        Actor.log.info("Sanctions screening configured in BYOK live API mode (with open-data fallback).")
        return screener

    clean_custom_url = (custom_url or "").strip()
    if clean_custom_url:
        try:
            resp = await client.get(clean_custom_url, timeout=45.0, follow_redirects=True)
            resp.raise_for_status()
            index, rows_count = parse_sanctions_payload(resp.content, "CUSTOM")
            screener.index = index
            screener.checked = True
            screener.mode = "custom_url"
            screener.sources = ["CUSTOM"]
            Actor.log.info(f"Loaded {len(index)} CNPJs ({rows_count} entries) from custom sanctions URL.")
            return screener
        except Exception as exc:
            screener.checked = False
            screener.mode = "failed"
            Actor.log.warning(f"Failed to load custom sanctions URL ({exc}); sanction_match will be null.")
            return screener

    await screener._load_open_data(client)
    return screener
