# Plan de Monitoreo de 30 Días — Experimento #1 (MICROGOLD)

Objetivo del experimento: pasar de **E1** (publicado en Apify Store) a **E2** (primera ganancia neta verificada de usuarios en planes pagos).

**Fórmula económica real en Apify Store:**
$$\text{Ganancia neta} = (0.80 \times \text{Ingresos brutos de usuarios pagos}) - \text{Costos de plataforma}$$
*(Las corridas de usuarios en plan Free de Apify no generan ganancia.)*

---

## Criterio de Decisión al Día 30

| Resultado | Criterio | Acción |
| --- | --- | --- |
| **ÉXITO (Escalar / Replicar)** | `>= 5` usuarios pagos distintos **Y** ganancia neta acumulada `>= US$ 15` | Mantener, optimizar marketing/SEO y replicar el patrón en otro país LatAm o vertical KYB. |
| **PIVOTE / ABANDONO** | `0` usuarios pagos tras 30 días **O** bloqueo sistemático de las APIs abiertas sin reemplazo gratuito | Archivar sin gastar más presupuesto y pasar al Experimento #2. |

---

## Registro Semanal (Completar desde Apify Console → Analytics & Billing)

| Semana | Fechas | Corridas totales | Usuarios Free | Usuarios Pagos (únicos) | Eventos `kyb-company-check` pagos | Ingreso bruto (USD) | Costo plataforma real (USD) | Ganancia neta estimada (`0.8*Ing - Costo`) | Errores / `429` observados | Notas |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Prueba Cloud | — | 1 | — | — | — | \$0.00 | *(anotar CU)* | — | 0 | Baseline 256 MB |
| Semana 1 | Días 1–7 | | | | | | | | | |
| Semana 2 | Días 8–14 | | | | | | | | | |
| Semana 3 | Días 15–21 | | | | | | | | | |
| Semana 4 | Días 22–30 | | | | | | | | | |
| **Total 30 días** | | | | | | | | | | |

---

## Checklist de Distribución (Sin gastar en publicidad)

Subir el Actor a la tienda rara vez trae 5 clientes pagos por sí solo en 30 días. Acciones gratuitas de alto retorno en los primeros 10 días:

1. **Comunidad n8n / Make:** publicar un flujo de ejemplo ("Validar proveedores de Brasil automáticamente antes de pagar: CNPJ + socios QSA + lista de sanciones CEIS/CNEP") con enlace directo a tu Actor.
2. **LinkedIn / Comunidades Fintech & Compliance (Brasil / LatAm):** post corto en inglés y portugués mostrando el caso real de ahorro (sin necesitar clave Gov.br ni CPF, soporte listo para **CNPJ Alfanumérico 2026**).
3. **Apify Discord / Forum (`#show-and-tell`):** compartir el Actor destacando el soporte MCP para agentes de IA y la protección de margen/presupuesto.
4. **Revisión técnica semanal (5 min):** abrir los logs de las últimas 5 corridas en Apify Console y verificar si aumentó la tasa de `unavailable` o `429` en BrasilAPI/Minha Receita.
