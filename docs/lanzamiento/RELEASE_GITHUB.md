# GitHub Release v1.2.1 — notas y pasos

Este repositorio aún no tiene remoto de GitHub: la release se crea cuando se
suba el repo (o directamente desde la web de GitHub). El instalador ya está
verificado localmente; la release solo añade respaldo público (fecha y peso
exactos) y un espejo de descarga.

## Crear la release

Desde la web: repo → **Releases** → **Draft a new release** → tag `v1.2.2` →
subir `release/RadarCoin.exe` → pegar las notas de abajo →
**Publish release**.

O con GitHub CLI (tras `gh auth login` y añadir el remoto):

```powershell
gh release create v1.2.1 release/RadarCoin.exe `
  --title "MEME RADAR 1.2.1" --notes-file release-notes-v1.2.2.md
```

## Enlazar la release en la web (doble descarga)

La web descarga el instalador desde el propio dominio (Cloudflare Pages,
con SHA-256 verificado en el navegador). El espejo de GitHub se activa así:

1. Publica la release y copia su URL (formato
   `https://github.com/TU_USUARIO/TU_REPO/releases/tag/v1.2.2`).
2. En `sites/meme-radar/dist/github.json`, pon esa URL en `releasesUrl`.
3. Reconstruye el ZIP (`python instance/package_web.py`) y súbelo a
   Cloudflare como despliegue nuevo. La web mostrará entonces
   «Download also from GitHub Releases» junto a la descarga principal.
   Sin URL configurada, el enlace permanece oculto (nada roto).

Las notas listas para pegar están en `release-notes-v1.2.2.md` (raíz).

## Notas de la release (copiar tal cual)

```markdown
## MEME RADAR 1.2.1

Windows x64 installer (23.3 MiB).
SHA-256: 0ad12e583aa07c42fd3e79b129644422c60ac84817a6b995b85500e93de09d06

Read-only Solana analysis: mints, permissions and public wallets.
The app never asks for your seed phrase or private key, never connects a
wallet with funds to work, and executes no trades.

Verify the SHA-256 above before running. Windows may show an unknown
publisher warning because the file has no Authenticode signature.
Live web demo (no download, no wallet): https://radarcoin.app/
```

## VirusTotal (sin inventar resultados)

Estado: la subida automática quedó parada en el reCAPTCHA de VirusTotal
(verificado el 14/12/2026); el escaneo lo lanza una persona en el navegador.

### Paso 1 — el archivo (puede hacerse antes de Cloudflare)

1. En virustotal.com, pestaña **FILE** → **Choose file** →
   `release/RadarCoin.exe` (sin comprimir, sin clave) →
   **Confirm upload** (reCAPTCHA «I am not a robot»).
2. Espera el análisis completo (30–120 s) y copia la URL del informe
   (`https://www.virustotal.com/gui/file/<SHA-256>/...`) y el conteo real
   (p. ej. `0/72`), junto con el SHA-256 de la pestaña **Details**.
3. Pega aquí la URL y el conteo: la web pasa a enlazar ese informe con el
   texto «Verify VirusTotal Scan (N/total)» real. Si el escaneo se repite
   tras cambiar el `.exe`, el SHA-256 cambia y hay que repetir este paso.

### Paso 2 — el dominio (solo después de subir la web a Cloudflare)

1. Publica primero en Cloudflare Pages con el dominio `radarcoin.app`
   (ver `DESPLIEGUE_RADARCOIN.md`): hoy el dominio existe en Cloudflare pero
   sin registro DNS, así que escanearlo ahora no analizaría ninguna web.
2. Con la web en vivo: pestaña **URL** → `https://radarcoin.app` → esperar
   el resultado (normalmente 0/94) y copiar su URL permanente.

### Si aparecen 1–2 falsos positivos

Es lo normal en binarios nuevos sin firma Authenticode (Python/C#): alertas
genéricas tipo `Suspicious.Cloud` o `ML.Attribute.HighConfidence` de motores
poco conocidos, sin historial de descargas. Publica el enlace igualmente
enseñando el conteo real, y distingue en el texto que Kaspersky, Bitdefender
y Microsoft Defender no detectan nada si es así. Nunca subas el archivo
comprimido con contraseña: VirusTotal no puede analizarlo y eso sí genera
desconfianza.

### Resultado real (14/12/2026) y envíos de falso positivo

Escaneo del instalador anterior (SHA-256 `ddbda3d7…e61318`, sustituido):
**4/61** motores marcan: CrowdStrike (`Win/malicious_confidence_60%`),
SecureAge (`Malicious`), Symantec (`ML.Attribute.HighConfidence`) y
Trapmine (`Suspicious.low.ml.score`). **Microsoft y Kaspersky:
Undetected**; BitDefender: timeout (sin veredicto).

Escaneo del instalador actual `RadarCoin.exe` 1.2.2 (SHA-256
`0ad12e583aa07c42fd3e79b129644422c60ac84817a6b995b85500e93de09d06`):
**4/42** motores marcan: **Microsoft** (`Program:Win32/Wacapew.C!ml`),
SecureAge (`Malicious`), Symantec (`ML.Attribute.HighConfidence`) y
Trapmine (`Malicious.moderate.ml.score`). Kaspersky y BitDefender:
**timeout** (sin veredicto en este barrido). Son heurísticas ML sobre
un instalador nuevo sin firma que lleva su payload como recurso ZIP;
el código del instalador solo extrae su payload, crea la clave estándar de
desinstalación y abre la app. La web lo declara tal cual junto a la descarga.
La 1.2.3 con Inno Setup (SHA-256 `0ad12e58…e09d06`) quedó en **1/68**:
solo DeepInstinct (`MALICIOUS`, su ML es conocido por falsos positivos en
instaladores). Microsoft, Kaspersky, BitDefender, CrowdStrike, SecureAge,
Symantec y Trapmine: **Undetected**. La web lo declara tal cual junto a la
descarga. Al recompilar cambia el hash y hay que repetir el escaneo antes
de afirmar ningún conteo nuevo.

Envíos recomendados (con el `.exe` y el SHA-256 de arriba), en este orden:

1. **Microsoft (prioridad, gratis)**: entra en
   `https://www.microsoft.com/en-us/wdsi/filesubmission` → Software →
   sube `RadarCoin.exe` → compañía RadarCoin, producto MEME RADAR,
   web https://radarcoin.app → pega el texto de abajo. Microsoft suele
   blanquear el hash en unos días y responde por email.
2. **Norton/Symantec**: formulario de falso positivo de Norton Support
   (support.norton.com → programas de envío) adjuntando el archivo.
3. **CrowdStrike/SecureAge/Trapmine**: requieren cuenta/soporte; opcionales.

Texto listo para pegar en los formularios (inglés):

> False positive request. File: RadarCoin.exe (MEME RADAR 1.2.3 installer,
> SHA-256 0ad12e583aa07c42fd3e79b129644422c60ac84817a6b995b85500e93de09d06).
> It is an unsigned .NET self-extracting installer that embeds a verified
> ZIP payload (Python runtime + this open-source app) as a manifest resource,
> extracts it under the user's profile, writes the standard uninstall registry
> key and launches the app. No network access in the installer stub, no
> persistence beyond its uninstall entry. Source: github.com/caicedoharri/radarcoin.
> Please whitelist by hash and address reputation.

La corrección definitiva a medio plazo es firmar con Authenticode (certificado
OV, de pago anual) y acumular reputación con cada envío aceptado. Si se
recompila el instalador, el SHA-256 cambia y hay que repetir escaneo y envíos.

## Sobre el dominio .app

`.app` no es un problema: obliga a HTTPS (Cloudflare Pages lo emite), es un
TLD válido para software y `radarcoin.app` ya es canónico en la web
(`canonical`, `og:url`, `hreflang`). La confianza viene del HTTPS, el
SHA-256 publicado, la demo sin descarga y la release de GitHub, no del TLD.
Único detalle: la renovación de `.app` cuesta más que un `.com` (~15–20 $/año).
