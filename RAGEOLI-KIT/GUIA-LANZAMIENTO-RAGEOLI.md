# Lanzamiento RAGEOLI — todo en orden para hoy

Kit en esta carpeta `RAGEOLI-KIT/` (y copias en tu Escritorio):
- `rageoli-web.zip` — la web (tu ZIP de Descargas, verificado: todos los enlaces locales existen)
- `01-token-image-1024.png` — imagen del token para Pump.fun (tu personaje)
- `02-avatar-x-400.png` — avatar para X
- `03-banner-x-1500x500.jpg` — banner de perfil de X

## 1) Subir la web a Cloudflare (5 minutos)

1. Cloudflare → **Workers & Pages** → **Create application** → **Upload your static files**.
2. Nombre del proyecto: `rageoli` → Continue.
3. Arrastra **`rageoli-web.zip`** (Escritorio o esta carpeta) → **Deploy**.
4. Espera **Success** sin tocar nada → pulsa **Visit** y comprueba que carga (EN por defecto, botón ES arriba).
5. Copia la dirección que te dé al visitar (será `rageoli.pages.dev` o con un sufijo). **Esa es la URL oficial de la web** para Pump.fun y X. (Dominio propio después, si lo compras.)

> La mint está vacía a propósito en la web (`SOLANA_MINT` en `app.js`): tras crear el token, me pasas la dirección y te devuelvo el ZIP con la mint ya puesta en la sección Project & risks.

## 2) X @RageoliMeme (10 minutos)

1. Avatar: `02-avatar-x-400.png` · Banner: `03-banner-x-1500x500.jpg`
2. Bio (pegar):
   `The angriest little ravioli on Solana 🍝🔥 Italian pasta. Zero patience. Make your own meme ↓`
3. Link del perfil: la URL de tu web del paso 1.
4. Primer post (adjunta una captura de la web o un meme generado):
   ```
   Rageoli lost his patience again. 🍝🔥

   Meet the angriest little ravioli on Solana — and make your own meme free at rageoli.pages.dev

   Italian pasta. Zero patience.
   ```

## 3) Crear el token en Pump.fun (ventana 16:00–20:00 Madrid)

1. pump.fun → **Connect Wallet** → **Create coin**
2. Imagen: `01-token-image-1024.png`
3. Name: `RAGEOLI` · Ticker: `RAGEOLI`
4. Description (pegar):
   `Meet RAGEOLI. The world's angriest little ravioli. Born in Italy, raised by chaos. Every inconvenience makes him boil. 🍝🔥`
5. Links: Website = tu URL de Cloudflare · X = `https://x.com/RageoliMeme`
6. Mayhem Mode: **ON** (decisión del creador para RAGEOLI): el bot oficial de Pump.fun
   compra/vende al azar durante las primeras 24 h (supply temporal de 2.000 millones;
   lo no vendido se quema al terminar). Da volumen/movimiento inicial a cambio de
   volatilidad alta y presión vendedora del propio bot. No sumar compras de varias
   wallets propias encima: eso sí parece manipulación y queda en cadena.
7. Initial buy: 0 o una cantidad pequeña declarada. **Create coin** → confirma en tu wallet.
8. Copia la **mint** de la URL del token (`pump.fun/coin/<MINT>`).

## 4) Anuncio (2 minutos después)

```
RAGEOLI is LIVE on Pump.fun 🍝🔥

Meet the world's angriest little ravioli. Born in Italy, raised by chaos.

Contract (verify on the website):
<MINT>

Italian pasta. Zero patience. NFA.
```
Adjunta `01-token-image-1024.png` o una captura del token, y fíjalo en tu X.

## 5) Cierre

Pásame la mint aquí: incrusto la mint verificada en la web, recompilo `rageoli-web.zip` (misma ruta, en tu Escritorio) y lo re-subes en Cloudflare con **New deployment**. A partir de ahí, el juego es el de siempre: memes diarios con tu generador, análisis y comunidad en X.
