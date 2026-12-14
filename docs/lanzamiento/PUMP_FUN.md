# Ficha de lanzamiento de MEME RADAR

Este documento resume los datos que se revisan antes de crear la moneda en Solana. La guía operativa completa está en [GUIA_LANZAMIENTO_PUMP_FUN.md](GUIA_LANZAMIENTO_PUMP_FUN.md). La identidad del token quedará determinada por su dirección mint, no por el nombre ni el ticker.

## Datos para el formulario

| Campo | Valor preparado |
| --- | --- |
| Red | Solana mainnet |
| Nombre | Meme Radar |
| Símbolo | RADAR |
| Imagen | `assets/brand/logo-badge.png` (1024 × 1024) |
| Página web | URL oficial accesible sin cuenta, comprobada desde una sesión ajena al propietario |
| X y comunidad | Añadir únicamente cuentas controladas por el proyecto y ya verificadas |
| Dirección mint | Se registra después de la creación y se comprueba por dirección exacta |
| Preventa | No |
| Compra inicial | Se decide antes de firmar y se divulga si existe |

### Descripción para Pump.fun

> Meme Radar es una comunidad alrededor de una app de análisis informativo de Solana. La app consulta mints y billeteras públicas, y guarda informes con fuentes y hora de consulta. La versión de escritorio y el visor web ofrecen acceso básico gratuito. $RADAR está previsto para desbloquear funciones avanzadas; lo que aún está en diseño se identifica como futuro.

### Antes de confirmar la creación

1. Verifica los datos en [el formulario oficial de Pump.fun para Solana](https://solana.pump.fun/create). Comprueba el nombre, el ticker, el recorte de la imagen y los enlaces. El formulario advierte que los datos de creación quedan fijados.
2. Usa la página pública del producto después de confirmar la descarga desde una ventana sin sesión. Publica el significado de `RADAR` y los beneficios que ya estén activos. Las funciones en diseño se identifican como futuras.
3. Determina el mercado y el público al que irá dirigida la oferta antes de cualquier promoción del token. Si se dirige a la UE, revisa con asesoramiento local la clasificación, las obligaciones de oferta y las comunicaciones aplicables. [MiCA, artículos 4 y 7](https://eur-lex.europa.eu/eli/reg/2023/1114/oj).
4. Revisa las condiciones y comisiones vigentes de Pump.fun. Confirma la billetera del creador, el par y la configuración de recompensas que queden bajo tu control. Para una primera emisión, considera mantener desactivados los modos especiales hasta haber entendido y aceptado sus efectos. La transacción requiere la revisión y firma del titular de la billetera. [Condiciones](https://pump.fun/docs/terms-and-conditions) · [Creación de moneda](https://solana.pump.fun/docs/create-coin).
5. Decide la tesorería y publica su dirección. No uses la wallet personal del fundador.
6. Prepara el tuit de lanzamiento sin enlace externo y la primera respuesta con la web y Pump.fun. Ver [CALENDARIO_X.md](CALENDARIO_X.md).

### Después de confirmar en cadena

- Guarda la dirección mint, el enlace de la moneda, la firma de la transacción y la hora UTC. Contrasta la identidad en Pump.fun y en un explorador de Solana.
- Ejecuta `python sites/meme-radar/publish_mint.py <MINT> --signature <FIRMA_PÚBLICA> --pumpfun <URL>`. El comando comprueba la inicialización de la mint por Pump.fun en una transacción finalizada de Solana. Publica el sitio actualizado y contrasta la dirección visible con Pump.fun.
- Configura `RADAR_MINT` y `RADAR_MIN_TOKENS` en `.env` y prueba el acceso con una wallet con saldo y otra sin saldo.
- Busca esa misma dirección en GMGN y Fomo y comprueba la imagen cuando se indexe. Publica la dirección verificada en la web y la cuenta oficial antes de añadir enlaces a mercados. [Búsqueda en GMGN](https://docs.gmgn.ai/index/quick-start) · [Búsqueda en Fomo](https://help.fomo.family/en/articles/14430486-navigating-the-app).
- Mantén la aplicación básica disponible. Publica por separado qué funcionalidades se pueden usar con una licencia Pro o con un saldo de `RADAR` cuando esas integraciones hayan pasado su beta.
- Revisa a las 2, 24 y 72 horas: web, descarga, RPC, acceso, soporte y suplantaciones.
