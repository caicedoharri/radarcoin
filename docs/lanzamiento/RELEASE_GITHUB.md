# GitHub Release v1.2.0 — notas y pasos

Este repositorio aún no tiene remoto de GitHub: la release se crea cuando se
suba el repo (o directamente desde la web de GitHub). El instalador ya está
verificado localmente; la release solo añade respaldo público (fecha y peso
exactos) y un espejo de descarga.

## Crear la release

Desde la web: repo → **Releases** → **Draft a new release** → tag `v1.2.0` →
subir `release/Meme-Radar-Setup-1.2.0-x64.exe` → pegar las notas de abajo →
**Publish release**.

O con GitHub CLI (tras `gh auth login` y añadir el remoto):

```powershell
gh release create v1.2.0 release/Meme-Radar-Setup-1.2.0-x64.exe `
  --title "MEME RADAR 1.2.0" --notes-file release-notes-v1.2.0.md
```

## Notas de la release (copiar tal cual)

```markdown
## MEME RADAR 1.2.0

Windows x64 installer (23.3 MiB).
SHA-256: 9be1802b3ed7c555667b6cf7564962ab140ad4d22aaef3aae2b47a4bf30d58df

Read-only Solana analysis: mints, permissions and public wallets.
The app never asks for your seed phrase or private key, never connects a
wallet with funds to work, and executes no trades.

Verify the SHA-256 above before running. Windows may show an unknown
publisher warning because the file has no Authenticode signature.
Live web demo (no download, no wallet): https://radarcoin.app/
```

## VirusTotal (sin inventar resultados)

1. Abre el enlace «Verify this SHA-256 on VirusTotal» de la web
   (`virustotal.com/gui/search/<SHA-256>`).
2. Si no hay análisis previo, sube ahí el `.exe` (botón Upload) y espera a
   que termine el escaneo completo.
3. Copia el enlace permanente del resultado **solo cuando exista** y ponlo
   junto al botón de descarga. No afirmes «0 detecciones» hasta verlo.

## Sobre el dominio .app

`.app` no es un problema: obliga a HTTPS (Cloudflare Pages lo emite), es un
TLD válido para software y `radarcoin.app` ya es canónico en la web
(`canonical`, `og:url`, `hreflang`). La confianza viene del HTTPS, el
SHA-256 publicado, la demo sin descarga y la release de GitHub, no del TLD.
Único detalle: la renovación de `.app` cuesta más que un `.com` (~15–20 $/año).
