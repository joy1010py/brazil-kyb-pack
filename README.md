# Brazil KYB & Risk Pack

**Zero-CPF Brazilian company KYB enrichment, sanctions screening (CEIS & CNEP), and deterministic risk scoring — ready for compliance workflows, fintech onboarding, procurement, n8n, Make, and AI agents (MCP).**

Unlike legacy Brazil scrapers or official REST integrations that require a Brazilian CPF/Gov.br account, **Brazil KYB & Risk Pack** runs **100% on official open government data** out of the box (with optional Bring-Your-Own-Key support if you already have a Portal da Transparência token).

---

## Key Capabilities

- **Local Numeric & 2026 Alphanumeric CNPJ Validation (\$0 cost):** Strips formatting, deduplicates inputs, and mathematically validates Modulo 11 check digits (including the new **July 2026 alphanumeric CNPJ format**, IN RFB nº 2.229/2024) before touching the network.
- **4-Provider Open-Data Failover:** Automatically queries Receita Federal open company & partner (**QSA**) data across **BrasilAPI → Minha Receita → CNPJ.ws → OpenCNPJa**, normalizing every response into a single consistent JSON schema.
- **Official CEIS & CNEP Sanctions Screening:** Downloads and caches the official Controladoria-Geral da União (CGU) **CEIS** (*Cadastro de Empresas Inidôneas e Suspensas*) and **CNEP** (*Cadastro Nacional de Empresas Punidas*) daily snapshots (cached up to 7 days in your Apify Key-Value Store) — no Gov.br login or CPF required.
- **Optional BYOK Live Sanctions Mode:** Provide your own `portalTransparenciaApiKey` (`chave-api-dados`) to query the Portal da Transparência REST API in real time, with automatic fallback to the open-data snapshot if the API is unavailable.
- **Deterministic, Auditable KYB Risk Score (0–100):** Transparent rule-based scoring (`LOW`, `MEDIUM`, `HIGH`) with explicit `risk_flags` and smart exemptions for branches (`Filial`), MEI/Empresário Individual, non-profits, and public entities to avoid false positives.
- **Pure HTTP (256 MB RAM):** No headless browser, no residential proxies, fast cold starts, and strict respect for your `maxTotalChargeUsd` budget limit.

---

## Pay-Per-Event (PPE) Pricing

| Event | Price | When it is charged |
| --- | --- | --- |
| `kyb-company-check` | **\$0.008 / company** (\$0.80 per 100, \$8.00 per 1,000) | Charged **only** for companies successfully enriched (`status: "ok"`). |
| `apify-actor-start` | Standard Apify Actor start event | Charged once per Actor run (covers initial startup). |
| Invalid / Not Found / Unavailable | **\$0.00** | `invalid_checksum`, `not_found`, `unavailable`, and deduplicated CNPJs are **never** charged the `kyb-company-check` event. |

> **Budget protection:** The Actor checks your remaining `maxTotalChargeUsd` budget before each micro-batch and stops cleanly before making extra API calls when the limit is reached.

---

## Input Parameters

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `cnpjs` | `string[]` | `["19131243000197"]` | **Required.** List of Brazilian CNPJs (masked or unmasked, numeric or alphanumeric). Automatically deduplicated. |
| `maxConcurrency` | `integer` | `3` | Concurrent public API requests (`1` to `5`). Keep at `2–3` to respect community rate limits. |
| `includeSanctions` | `boolean` | `true` | Enable CEIS & CNEP sanctions screening. |
| `sanctionsCacheTtlDays` | `integer` | `7` | Days to reuse the cached CEIS/CNEP index in your Key-Value Store (`0` forces a fresh download). |
| `sanctionsCacheStoreName` | `string` | `"brazil-kyb-sanctions-cache"` | Named Apify Key-Value Store in your account used to cache the sanctions index. Leave empty to disable persistent caching. |
| `sanctionsCsvUrl` | `string` | — | Optional direct URL to a custom CEIS/CNEP CSV or ZIP file overriding the official snapshots. |
| `portalTransparenciaApiKey` | `string` | — | Optional secret `chave-api-dados` token for live Portal da Transparência REST API queries (BYOK). |
| `contactEmail` | `string` | — | Optional contact email included in the HTTP `User-Agent` header per BrasilAPI fair-use guidelines. |

### Example Input

```json
{
  "cnpjs": [
    "00.000.000/0001-91",
    "19131243000197",
    "03890190000158",
    "19131243000190"
  ],
  "maxConcurrency": 3,
  "includeSanctions": true,
  "sanctionsCacheTtlDays": 7
}
```

---

## Output Schema

Each item pushed to the dataset contains:

| Field | Type | Description |
| --- | --- | --- |
| `cnpj` | `string` | Cleaned 14-character uppercase CNPJ. |
| `is_alphanumeric_cnpj` | `boolean` | `true` if the CNPJ uses letters in the 12-char base (2026+ format). |
| `status` | `string` | `"ok"` (billed), `"invalid_checksum"` (\$0), `"not_found"` (\$0), or `"unavailable"` (\$0). |
| `source` | `string` | Provider used (`brasilapi`, `minhareceita`, `cnpjws`, `opencnpja`). |
| `data_source_type` | `string` | Always `"open_data_monthly_snapshot"` for company registry data. |
| `razao_social` | `string` | Official legal entity name. |
| `nome_fantasia` | `string \| null` | Trade / DBA name. |
| `situacao_cadastral` | `string` | Registration status (`ATIVA`, `BAIXADA`, `INAPTA`, `SUSPENSA`, `NULA`). |
| `data_inicio_atividade` | `string` | Founding date (`YYYY-MM-DD`). |
| `capital_social` | `number` | Declared share capital in BRL. |
| `cnae_fiscal` | `string` | Primary CNAE activity code. |
| `cnae_fiscal_descricao` | `string` | Primary CNAE description. |
| `natureza_juridica` | `string` | Legal entity classification description. |
| `codigo_natureza_juridica` | `string` | 4-digit Receita Federal legal nature code. |
| `is_branch` | `boolean` | `true` for branch (`Filial`), `false` for headquarters (`Matriz`). |
| `porte` | `string \| null` | Company size classification (`ME`, `EPP`, `DEMAIS`). |
| `uf` | `string` | 2-letter Brazilian state code. |
| `municipio` | `string` | Municipality name. |
| `partners_count` | `integer` | Total QSA partners/officers returned. |
| `partners` | `array` | List of `{ "nome", "qualificacao" }` objects. |
| `sanctions_checked` | `boolean` | `true` when CEIS/CNEP screening ran successfully (never silently faked). |
| `sanctions_mode` | `string` | `"open_data_live"`, `"open_data_cache"`, `"byok_api"`, `"custom_url"`, `"disabled"`, or `"failed"`. |
| `sanctions_sources` | `string[]` | Registries screened (e.g., `["CEIS", "CNEP"]`). |
| `sanctions_snapshot_dates` | `object` | Snapshot date (`YYYYMMDD`) used per registry. |
| `sanction_match` | `boolean \| null` | `true` if sanctioned, `false` if clean, `null` if sanctions check could not run. |
| `sanctions_details` | `array` | Matching sanction records (`registry`, `category`, `agency`, `start_date`, `end_date`). |
| `risk_score` | `integer` | Deterministic KYB risk score from `0` (lowest risk) to `100` (critical). |
| `risk_level` | `string` | `"LOW"` (`< 20`), `"MEDIUM"` (`20–49`), or `"HIGH"` (`>= 50`). |
| `risk_flags` | `string[]` | Auditable list of triggered rules (e.g., `STATUS_BAIXADA`, `SANCTION_LIST_MATCH`, `SANCTION_CEIS`). |
| `checked_at` | `string` | UTC ISO-8601 timestamp. |

### Example Output (`status: "ok"`, sanctioned company)

```json
{
  "cnpj": "03890190000158",
  "is_alphanumeric_cnpj": false,
  "status": "ok",
  "source": "brasilapi",
  "data_source_type": "open_data_monthly_snapshot",
  "razao_social": "CONSTRUTORA CBA LTDA",
  "nome_fantasia": "CBA",
  "situacao_cadastral": "BAIXADA",
  "data_inicio_atividade": "2000-06-15",
  "capital_social": 0.0,
  "cnae_fiscal": "4120400",
  "cnae_fiscal_descricao": "Construção de edifícios",
  "natureza_juridica": "Sociedade Empresária Limitada",
  "codigo_natureza_juridica": "2062",
  "is_branch": false,
  "porte": "DEMAIS",
  "uf": "AM",
  "municipio": "MANAUS",
  "partners_count": 2,
  "partners": [
    { "nome": "EXAMPLE PARTNER", "qualificacao": "Sócio-Administrador" }
  ],
  "sanctions_checked": true,
  "sanctions_mode": "open_data_cache",
  "sanctions_sources": ["CEIS", "CNEP"],
  "sanctions_snapshot_dates": { "CEIS": "20261210", "CNEP": "20261210" },
  "sanction_match": true,
  "sanctions_details": [
    {
      "registry": "CEIS",
      "category": "Declaração de Inidoneidade com prazo determinado",
      "agency": "MINISTÉRIO DA TRANSPARÊNCIA E CONTROLADORIA-GERAL DA UNIÃO",
      "start_date": "14/12/2012",
      "end_date": ""
    }
  ],
  "risk_score": 100,
  "risk_level": "HIGH",
  "risk_flags": [
    "STATUS_BAIXADA",
    "SANCTION_LIST_MATCH",
    "SANCTION_CEIS",
    "ZERO_DECLARED_CAPITAL"
  ],
  "checked_at": "2026-12-11T10:52:00+00:00"
}
```

---

## Deterministic Risk Scoring Rules

| Rule | Points | Flag | Notes / Exemptions |
| --- | --- | --- | --- |
| Registration status ≠ `ATIVA` | `+55` | `STATUS_<STATE>` | Flags `BAIXADA`, `INAPTA`, `SUSPENSA`, `NULA`, etc. |
| Active match in CEIS or CNEP | `+50` | `SANCTION_LIST_MATCH`, `SANCTION_CEIS` / `SANCTION_CNEP` | If screening failed or was disabled, emits `SANCTIONS_NOT_CHECKED` and `sanction_match: null`. |
| Declared capital `<= 0` | `+10` | `ZERO_DECLARED_CAPITAL` | Exempt for branches (`is_branch: true`), public entities (`1xxx`), and non-profits (`3xxx`). |
| Empty QSA (no partners listed) | `+10` | `EMPTY_QSA_PARTNERS` | Exempt for branches (`is_branch: true`), Empresário Individual (`2135`), EIRELI (`2305`), and MEI. |
| Operating age `< 365 days` | `+15` | `COMPANY_UNDER_1_YEAR` | Exact day-level calculation from `data_inicio_atividade`. |

Score is capped at `100`: `LOW` (`0–19`), `MEDIUM` (`20–49`), `HIGH` (`50–100`).

---

## Integrations (n8n, Make, MCP & cURL)

### 1. cURL (Synchronous Run & JSON Results)

```bash
curl -X POST "https://api.apify.com/v2/acts/YOUR_USERNAME~brazil-kyb-pack/run-sync-get-dataset-items?token=YOUR_APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "cnpjs": ["00000000000191", "19131243000197"],
    "maxConcurrency": 2,
    "includeSanctions": true
  }'
```

### 2. n8n (HTTP Request Node)

1. Add an **HTTP Request** node (`POST`).
2. **URL:** `https://api.apify.com/v2/acts/YOUR_USERNAME~brazil-kyb-pack/run-sync-get-dataset-items`
3. **Query Parameter:** `token` = `{{$credentials.apifyApiToken}}` (or `maxTotalChargeUsd` = `1.00` to cap spend).
4. **JSON Body:**
```json
{
  "cnpjs": ["{{ $json.cnpj }}"],
  "includeSanctions": true,
  "maxConcurrency": 2
}
```
5. Connect a downstream **IF** node checking `{{$json.risk_level === "HIGH" || $json.sanction_match === true}}` to route risky suppliers/customers to manual review.

### 3. Make (Integromat)

1. Add the **Apify → Run an Actor** module (or HTTP "Make a request" to `run-sync-get-dataset-items`).
2. Set **Input JSON** with your `cnpjs` array from the trigger (e.g., HubSpot, Pipedrive, Typeform, or Google Sheets).
3. Follow with **Apify → Get Dataset Items** to map `risk_score`, `risk_level`, `sanction_match`, and `partners` back into your CRM or ERP.

### 4. AI Agents via Apify MCP

Expose this Actor as an MCP tool via Apify's MCP server (`https://mcp.apify.com`) so Claude, Cursor, or custom agents can run automated due diligence before approving B2B payouts or contracts:
- Prompt example: *"Verify CNPJ 03.890.190/0001-58 using Brazil KYB & Risk Pack and summarize its registration status, QSA partners, CEIS/CNEP sanctions, and risk flags."*

---

## Honest Limitations & Fair-Use Notes

1. **Monthly Receita Federal Lag:** Public open-data APIs (BrasilAPI, Minha Receita, CNPJ.ws, OpenCNPJa) mirror monthly Receita Federal dumps. Very recent registrations or changes from the current month may not appear yet.
2. **Community Rate Limits:** Designed for **KYB checks, onboarding workflows, and curated batches** (recommended: 1 to 300 CNPJs per run with `maxConcurrency: 2–3`). It is **not** intended for full-database crawling or scraping millions of leads.
3. **CEIS/CNEP Snapshot Lag:** Official daily CEIS/CNEP open-data archives can lag by up to 1 business day (weekends/holidays). Pass `portalTransparenciaApiKey` if you need live REST queries against the CGU API.
4. **Actor Start Fee:** Even if all submitted CNPJs fail checksum validation (`invalid_checksum`), Apify's standard `apify-actor-start` platform event still applies per run.

---

## Resumo em Português (PT-BR)

O **Brazil KYB & Risk Pack** realiza verificação cadastral (**CNPJ + QSA**) e triagem de sanções (**CEIS e CNEP** do Portal da Transparência) sem exigir chave Gov.br ou CPF brasileiro:

- **Validação local gratuita (US\$ 0):** suporta CNPJs numéricos e o novo **CNPJ alfanumérico** (vigente a partir de julho de 2026, IN RFB nº 2.229/2024).
- **Redundância em 4 fontes abertas:** BrasilAPI → Minha Receita → CNPJ.ws → OpenCNPJa com formato JSON unificado.
- **Cruzamento CEIS/CNEP:** usa os dados abertos oficiais da CGU (com cache opcional de 7 dias no Key-Value Store) ou chave BYOK (`portalTransparenciaApiKey`).
- **Score de Risco Determinístico (0 a 100):** sinaliza empresas inativas/baixadas, sancionadas, recém-abertas ou sem QSA/capital, evitando falsos positivos em MEI, Empresário Individual, filiais e associações.
- **Preço transparente (Pay-Per-Event):** **US\$ 0,008 por empresa consultada com sucesso** (US\$ 8 por 1.000 CNPJs). CNPJs inválidos ou não encontrados não geram cobrança do evento `kyb-company-check`.
