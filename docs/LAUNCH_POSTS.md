# Posts Listos para Lanzamiento (Sin gastar en publicidad)

Objetivo: conseguir tus primeros **5 usuarios en planes pagos** en los próximos 30 días usando tráfico orgánico de alto intento (personas que ya automatizan compliance, onboarding B2B o flujos en n8n/Make/Apify).

Link oficial de tu Actor:
`https://apify.com/joy1010/brazil-kyb-risk-pack`

---

## Calendario Simple (3 días, 10 minutos cada día)

- **Día 1 (Hoy):** Publicar el **Post 1** en **Apify Discord** (`#show-and-tell`).
- **Día 3:** Publicar el **Post 2** en la comunidad de **n8n** (`community.n8n.io` → *Built with n8n* o Reddit `r/n8n`).
- **Día 7:** Publicar el **Post 3** en **LinkedIn** (elegí la versión en portugués si tus contactos son de Brasil/Mercosur, o la versión en inglés si tu red es global).

---

## Post 1 — Apify Discord (`#show-and-tell`)

```text
Hey builders 👋 Just launched **Brazil KYB & Risk Pack** on Apify Store!

Link: https://apify.com/joy1010/brazil-kyb-risk-pack

Built it to solve a real pain point for LatAm/global teams doing B2B onboarding or supplier checks in Brazil: the official Portal da Transparência REST API requires a Gov.br account linked to a Brazilian CPF.

What it does (pure HTTP, 256 MB RAM, zero browser/proxies):
- Validates numeric AND the new **July 2026 alphanumeric CNPJs** (IN RFB 2.229/2024) locally at $0 before touching the network
- Fetches Receita Federal registration + **QSA partners** with 4-provider open-data failover (BrasilAPI → Minha Receita → CNPJ.ws → OpenCNPJa)
- Screens official **CEIS & CNEP sanctions** via daily CGU open-data snapshots (streamed at ~32 MB peak Python RAM + 7-day KV Store cache) — plus optional BYOK token support
- Computes an auditable 0–100 KYB risk score with smart exemptions (Filial, MEI, non-profits)
- PPE pricing: **$0.008 per enriched company** (`kyb-company-check`) — `invalid_checksum`, `not_found`, and `unavailable` records cost $0 in event charges and respect `maxTotalChargeUsd`.

Ready for n8n, Make, and Apify MCP for AI agents. Would love any feedback!
```

---

## Post 2 — Comunidad n8n / Make (`community.n8n.io` / `r/n8n`)

```text
**Workflow Pattern: Automated Brazilian Supplier KYB + Sanctions Screening in 1 HTTP Node (No Gov.br Key Required)**

If you onboard Brazilian companies or suppliers in n8n/Make, checking registration status, partners (QSA), and federal sanctions (CEIS/CNEP) usually breaks because the government REST API requires a Brazilian CPF/Gov.br login.

Here is a clean 2-node pattern using **Brazil KYB & Risk Pack** on Apify (`$0.008` per valid company, $0 for invalid CNPJs):

1. **HTTP Request Node (`POST`)**
   - URL: `https://api.apify.com/v2/acts/joy1010~brazil-kyb-risk-pack/run-sync-get-dataset-items?token=YOUR_APIFY_TOKEN&maxTotalChargeUsd=1.00`
   - Body:
     ```json
     {
       "cnpjs": ["{{ $json.cnpj }}"],
       "includeSanctions": true,
       "maxConcurrency": 2
     }
     ```
2. **IF Node (Compliance Gate)**
   - Route to manual review when:
     `{{ $json.risk_level === "HIGH" || $json.sanction_match === true || $json.status === "invalid_checksum" }}`

It validates both traditional numeric CNPJs and the new **2026 alphanumeric CNPJs**, pulls QSA partners across 4 public open-data providers with automatic failover, and returns a deterministic `risk_score` (0–100) + `risk_flags`.

Actor page & schema: https://apify.com/joy1010/brazil-kyb-risk-pack
```

---

## Post 3A — LinkedIn (Portugués PT-BR, ideal para Brasil / Fintech / Compliance)

```text
Automação de KYB e triagem de sanções (CEIS/CNEP) para CNPJs no Brasil — sem precisar de chave Gov.br e já pronto para o CNPJ Alfanumérico (julho/2026). 🇧🇷

Acabei de publicar o **Brazil KYB & Risk Pack** na Apify Store para equipes de compliance, onboarding B2B, compras e agentes de IA (n8n, Make e MCP):

✅ Validação matemática local (custo zero) para CNPJs numéricos e alfanuméricos (IN RFB nº 2.229/2024)
✅ Consulta cadastral + QSA (sócios) com failover automático em 4 fontes abertas (BrasilAPI → Minha Receita → CNPJ.ws → OpenCNPJa)
✅ Cruzamento oficial nos cadastros **CEIS e CNEP** do Portal da Transparência via dados abertos (com opção BYOK para chave própria)
✅ Score de risco determinístico e auditável (0 a 100) com isenções inteligentes para filiais, MEI/EI e associações
✅ Modelo Pay-Per-Event: **US$ 0,008 por empresa validada** (US$ 8 / 1.000 empresas) — CNPJs com dígito inválido não geram cobrança do evento.

Ideal para integrar direto em fluxos do n8n, Make ou agentes MCP sem manter servidores próprios.

Teste aqui: https://apify.com/joy1010/brazil-kyb-risk-pack

#KYB #Compliance #Brasil #CNPJ #Fintech #n8n #Automacao #DadosAbertos
```

---

## Post 3B — LinkedIn (Inglés, ideal para red internacional / SaaS / AI Agents)

```text
Doing KYB checks on Brazilian companies from outside Brazil? You can now screen registration status, QSA partners, and federal sanctions (CEIS/CNEP) without a Brazilian CPF or Gov.br account.

I just launched **Brazil KYB & Risk Pack** on Apify Store:
👉 https://apify.com/joy1010/brazil-kyb-risk-pack

Built for fintech onboarding, supplier due diligence, n8n/Make workflows, and AI agents (MCP):
- Supports both numeric and **July 2026 alphanumeric CNPJs** (IN RFB 2.229/2024)
- 4-provider open-data failover (BrasilAPI, Minha Receita, CNPJ.ws, OpenCNPJa)
- Official CEIS & CNEP sanctions screening via CGU open data (+ optional BYOK token)
- Auditable 0–100 `risk_score` and `risk_flags`
- **$0.008 per enriched company** (invalid checksums and not-found lookups incur zero event charges)

Happy to help anyone wiring this into n8n, Make, or an MCP workflow!

#KYB #Compliance #Brazil #Fintech #n8n #AIAgents #MCP #Apify
```
