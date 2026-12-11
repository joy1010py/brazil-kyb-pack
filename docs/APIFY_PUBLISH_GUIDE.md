# Guía Paso a Paso: Subir a GitHub y Publicar en Apify Store

Esta guía está hecha para que puedas completar la **Fase B** sin conocimientos previos de programación, siguiendo cada pantalla en orden.

---

## Parte 1 — Subir tu código a GitHub (`https://github.com/joy1010py`)

### 1.1 Crear el repositorio vacío en GitHub (en el navegador)
1. Entrá a [https://github.com/new](https://github.com/new) con tu cuenta **joy1010py**.
2. En **Repository name**, escribí exactamente:
   `brazil-kyb-pack`
3. Dejalo en **Public** (o Private; Apify permite ambos, pero **Public** es más simple de conectar y gratis).
4. **MUY IMPORTANTE:** NO marques "Add a README file", NO agregues `.gitignore` y NO elijas licencia (todo eso ya está listo en tu carpeta local).
5. Hacé clic en **Create repository**.

### 1.2 Subir la carpeta desde PowerShell (en tu PC)
Abrí PowerShell y pegá estos comandos uno por uno (reemplazá `TU_EMAIL_DE_GITHUB@ejemplo.com` por el correo real de tu cuenta de GitHub):

```powershell
Set-Location "d:\Proyectos Escuelas\Proyecto 01 BRA\brazil-kyb-pack"

# 1. Configurar tu nombre y correo de GitHub (solo se hace una vez en tu PC)
git config user.name "joy1010py"
git config user.email "TU_EMAIL_DE_GITHUB@ejemplo.com"

# 2. Preparar los archivos y crear el primer commit
git add .
git status
git commit -m "Initial release: Brazil KYB & Risk Pack v0.1"

# 3. Conectar con tu repositorio en GitHub y subirlo
git remote add origin https://github.com/joy1010py/brazil-kyb-pack.git
git push -u origin main
```

> **Nota sobre el login:** Al correr `git push -u origin main`, Windows te va a abrir una ventanita de **GitHub Sign in with your browser**. Hacé clic en **Authorize** en el navegador y listo, se sube todo solo.
>
> Verificá en [https://github.com/joy1010py/brazil-kyb-pack](https://github.com/joy1010py/brazil-kyb-pack) que ya se ven las carpetas `.actor/`, `src/`, `Dockerfile` y `README.md`.

---

## Parte 2 — Conectar GitHub con Apify Console

1. Creá o abrí tu cuenta en [https://console.apify.com](https://console.apify.com) (podés empezar con el plan **Free (\$0)** para construir y hacer tu primera prueba).
2. En el menú izquierdo, andá a **Actors → My Actors** y hacé clic en **Create new** (o **Develop new → Link Git repository**).
3. Elegí **Link Git repository** y pegá la URL:
   `https://github.com/joy1010py/brazil-kyb-pack`
   - Si tu repo es privado, conectá tu cuenta de GitHub cuando Apify te lo pida.
   - Dejá **Branch**: `main`.
4. Hacé clic en **Save** y luego en **Build** (botón azul arriba a la derecha).
5. Esperá 1–2 minutos hasta que el estado diga **Succeeded**.

---

## Parte 3 — Primera prueba real en Apify Cloud (256 MB)

Antes de cobrarle a nadie, verificamos cuánto consume realmente en la nube de Apify:

1. En tu Actor dentro de Apify Console, andá a la pestaña **Source** o **Input**.
2. En **Memory**, elegí **256 MB** (el mínimo, para proteger tu margen).
3. En **Input (JSON)** pegá esta prueba mixta:
```json
{
  "cnpjs": [
    "00.000.000/0001-91",
    "33000167000101",
    "19131243000197",
    "03890190000158",
    "10013491000169",
    "19131243000190"
  ],
  "maxConcurrency": 3,
  "includeSanctions": true
}
```
4. Hacé clic en **Start**.
5. Al terminar (debería tardar pocos segundos):
   - Andá a **Output**: deberías ver 6 filas (`03890190000158` y `10013491000169` con `sanction_match: true`, y `19131243000190` con `status: "invalid_checksum"`).
   - Andá a **Run info / Usage**: anotá el valor exacto de **Compute Units (CU)** y **Cost** en la planilla `docs/MONITORING_30_DAYS.md`.

---

## Parte 4 — Configurar Monetización Pay-Per-Event (PPE)

1. En tu Actor, abrí la pestaña **Publication** / **Monetization**.
2. Elegí el modelo **Pay per event (PPE)**.
3. Configurá la tabla de eventos **exactamente así**:
   - **`apify-actor-start`**: dejalo habilitado con el valor sugerido por Apify (cubre el arranque inicial de 5s gratis).
   - **`kyb-company-check`**:
     - Title: `Verified Company Check (CNPJ + QSA + Sanctions + Risk Score)`
     - Price per event: **`0.008`** USD (`$8` cada 1.000 empresas).
   - **CRÍTICO:** NO agregues ni habilites `apify-default-dataset-item`. Si ese evento queda desactivado, los registros `invalid_checksum`, `not_found` y `unavailable` cuestan **\$0** al usuario tal como prometemos.
4. En **Store listing / Publication**:
   - **Category:** elegí **Business** / **Developer tools** / **AI agents**.
   - **SEO Title:** `Brazil KYB & Risk Pack (CNPJ, QSA & Sanctions)`
   - **README:** Apify toma automáticamente el `README.md` de tu GitHub.
5. Guardá los cambios y hacé clic en **Publish to Apify Store**.

> **Nota sobre Creator Plan:** Para publicar Actors pagos y tener créditos de desarrollo/pruebas sin consumir un plan caro, podés revisar en Apify Billing el **Creator Plan** (\$6 por 6 meses con \$500 en créditos de uso).
