# Despliegue en radarcoin.app (Cloudflare Pages)

La web es estática (carpeta `sites/meme-radar/dist/`): inglés en `/` y
español en `/es/`, con el botón EN|ES en la cabecera. Ya está empaquetada en
`release/radarcoin.app-web.zip` (16 archivos, raíz del ZIP = raíz del sitio).

## Subir la web (una sola vez)

1. Entra en tu Cloudflare → **Workers & Pages** → **Create** → **Pages** →
   **Upload assets**.
2. Nombre del proyecto: `radarcoin`. Sube `release/radarcoin.app-web.zip`
   y confirma el despliegue.
3. En el proyecto → **Custom domains** → **Set up a custom domain** →
   `radarcoin.app` → confirma. Cloudflare crea el registro DNS y el
   certificado HTTPS automáticamente si el dominio está en tu cuenta.
4. Opcional: repite con `www.radarcoin.app` como redirección al dominio raíz.

## Comprobar tras publicar

- `https://radarcoin.app/` carga en inglés, `https://radarcoin.app/es/` en
  español, y el botón EN|ES cambia entre ambas.
- El botón **Download installer .EXE** descarga el instalador 1.2.3 y la
  página muestra `SHA-256 verificado` al comprobarlo (en ES: «SHA-256
  verificado», mismo texto base).
- La demo «Cosmic Duckling» / «Patito Cósmico» se lee y el selector de JSON
  abre `assets/demo.json` sin conexión externa.

## Publicar la mint de Pump.fun (requiere tu wallet)

1. Crea el token en Pump.fun con la imagen y textos de `GUIA_LANZAMIENTO_PUMP_FUN.md`
   (kit en `release/Meme-Radar-Kit-Lanzamiento.zip`).
2. Confirma la dirección mint en cadena.
3. Publica la mint en la web con el script existente (actualiza `mint.json`):
   `python sites/meme-radar/publish_mint.py --help`
4. Vuelve a empaquetar (`python instance/package_web.py`) y re-sube el ZIP
   en Pages (nuevo despliegue). La web mostrará la mint verificada y el
   enlace a Pump.fun automáticamente.

## Cuenta oficial de X

Pasa el handle cuando exista y se añadirá al pie de la web (hoy el pie dice
que se anunciará aquí). No se publica ningún enlace de X hasta tenerlo.

## Estado verificado antes de empaquetar

- `node sites/meme-radar/check.mjs` — instalador idéntico y SHA-256 correcto.
- `pytest -q` — 140 pruebas.
- `python sites/meme-radar/check_browser.py` — escritorio, portátil, móvil,
  demo, importación local, descarga del EXE y versión ES en Chromium.
