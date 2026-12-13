# Plan comercial de MEME RADAR

## Estado de implementación

| Línea | Estado actual | Siguiente hito |
| --- | --- | --- |
| Web oficial | Página estática en `sites/meme-radar/dist`, con logo del token, demo, descarga y sección de acceso | Publicar en el dominio oficial con HTTPS |
| Descarga | Botón `.EXE` con verificación SHA-256 en el navegador | Medir descargas y errores de instalación |
| Acceso Holder | Módulo `app/access.py` con reto, firma Ed25519 y saldo on-chain; página `/acceso` | Configurar la mint real y probar con una wallet con saldo |
| Radar Pro | Seguimiento de billeteras con instantáneas y comparación de cambios en `/pro` | Abrir beta a holders y medir retención |
| Suscripción Pro | Documentada y en diseño | Elegir pasarela, precio, recibo y bajas |
| Afiliados | Divulgación preparada; sin enlaces activos | Solicitar códigos y validar términos por proveedor |
| Contenido de X | Calendario y textos en `CALENDARIO_X.md` | Publicar la semana de lanzamiento |
| Pump.fun | Ficha y guía operativa listas | Firmar la creación y publicar la mint |

## Primera entrega

La web presenta la aplicación de Windows, la descarga verificada y un visor gratuito. El visor abre un informe de demostración o un JSON exportado por la app y lo procesa en el navegador. La consulta en cadena y el historial local pertenecen a la aplicación instalada. La evidencia disponible incluye la prueba del instalador, 125 pruebas automatizadas y una ejecución histórica de 100 mints con 20 cruces independientes en campos disponibles.

| Línea de trabajo | Primera acción | Condición de activación |
| --- | --- | --- |
| Básico gratuito | Mostrar la demo y distribuir Windows 1.1.0 | Descarga comprobada y versión identificada |
| Acceso con RADAR | Probar el acceso en devnet con una mint de prueba y un umbral fijo en unidades del token | Mint definitiva verificada, derechos publicados, servidor de acceso listo y revisión de seguridad |
| Suscripción Pro | Probar una sola alerta útil, por ejemplo cambios de saldo o de actividad en una lista de seguimiento | Usuarios de prueba, precio y vigencia claros, método de cobro y bajas validados |
| Afiliados | Revisar elegibilidad regional y términos de un proveedor a la vez | Enlace propio validado, divulgación visible y prueba del flujo de salida |
| Contenido de X | Usar capturas del producto y el guion de la demo | Cuenta oficial y enlace de producto comprobados |

## Acceso con wallet

Empieza con una cantidad fija de tokens en el piloto, acordada con el equipo y representada en unidades mínimas. Así se puede validar la experiencia antes de decidir si interesa un umbral dinámico en dólares. Un valor equivalente a USD 20 o 50 queda como hipótesis. Si luego se adopta una referencia en dólares, documenta la fuente del precio, la antigüedad máxima, el tratamiento de mercados con poca liquidez y la gracia aplicable a cambios de precio.

El servidor emite un reto de un solo uso, con dominio, nonce y caducidad. La wallet firma un mensaje de acceso y el servidor verifica firma y contenido antes de crear una sesión. El backend consulta cuentas por propietario y por la mint fija del proyecto con compromiso `finalized`. Compara los enteros brutos con el umbral, limita la duración del acceso y revalida el saldo. Si el RPC falla, comunica indisponibilidad. El saldo nunca se sustituye por un dato enviado por el navegador. [Autenticación con Solana](https://solana.com/developers/docs/frontend/messages-and-auth) · [RPC de cuentas por propietario](https://solana.com/developers/docs/rpc/http/gettokenaccountsbyowner).

Casos de aceptación. Saldo justo, saldo insuficiente, mint con el mismo símbolo, varias cuentas para la misma mint, transferencia posterior, nonce reutilizado, firma de otro dominio y proveedor caído. El acceso básico permanece operativo si el proveedor avanzado cae.

### Implementación actual

- `app/access.py`: reto de un solo uso, mensaje con dominio, wallet, nonce y caducidad; verificación Ed25519 con `solders`; suma de cuentas SPL Token y Token-2022; comparación del saldo bruto con el umbral; sesión con caducidad y revalidación.
- `app/access_routes.py`: `/acceso`, `/acceso/reto`, `/acceso/verificar`, `/acceso/salir`, `/pro`, `/pro/agregar`, `/pro/eliminar` y `/pro/actualizar`.
- `app/db.py`: tablas `watchlist` y `watch_snapshots` para Radar Pro.
- `app/templates/access.html`, `pro.html` y `app/static/access.js`: interfaz sin dependencias externas.
- Pruebas: `tests/test_access.py` cubre firma real con `Keypair`, reto reutilizado, wallet distinta, saldo insuficiente, RPC incompleto, CSRF y seguimiento de billeteras.
- Configuración: `RADAR_GATE_ENABLED`, `RADAR_MINT`, `RADAR_MIN_TOKENS`, `RADAR_TOKEN_DECIMALS`, `RADAR_ACCESS_HOURS` y `SECRET_KEY`.

El acceso falla cerrado si el RPC no entrega todas las cuentas de token. La firma no mueve fondos. La app básica no depende de la puerta.

### Qué falta antes de cobrar o abrir la beta

1. Decidir el umbral fijo y publicarlo.
2. Probar con una wallet real que tenga la mint y otra que no.
3. Definir la política de cambios de umbral y la ventana de gracia.
4. Publicar términos, privacidad y aviso de riesgo.
5. Elegir la pasarela de la suscripción Pro y probar recibo, renovación y baja.
6. Medir cuántos holders usan Radar Pro y cuántos vuelven.

## Suscripción Pro

El primer piloto debe medir una función concreta. Una alerta de actividad tiene un evento verificable, hora y dirección. Si se incorpora rentabilidad por billetera, documenta la ventana, datos faltantes, comisiones, transferencias y diferencia entre PnL realizado y no realizado. Los resultados históricos se muestran con sus límites y no se convierten en afirmaciones sobre operaciones futuras.

Para un piloto de cobro, USDC puede servir como unidad de facturación y SOL como alternativa si el precio, la conversión y la vigencia quedan claros. Antes de cobrar, prepara la cuenta receptora, las condiciones, el recibo, las cancelaciones y el soporte. El servidor debe comprobar red, destinatario, mint del pago, importe, referencia exclusiva y confirmación de la transacción. Cada referencia se acredita una vez. Renueva con consentimiento separado.

## Afiliados

El 20–35 % del planteamiento inicial no es una tasa general verificable. Confirma por escrito la elegibilidad y el cálculo de cada programa antes de fijar una previsión. Usa un enlace de cuenta propia cuando exista, abre el servicio externo por decisión del usuario y muestra la divulgación junto al enlace. Texto preparado «MEME RADAR puede recibir una comisión si utilizas este enlace». [Condiciones de Trojan](https://trojanonsolana.com/terms) · [Condiciones de BullX](https://bullx.gitbook.io/bullx).

## Primera semana de operación

1. Publica la ficha del software y registra incidencias de instalación. Separa instalaciones, descargas y uso repetido en tus notas.
2. Comparte la demo con voluntarios y mide cuántos abren un informe, interpretan un dato ausente y exportan sin ayuda.
3. Usa el [guion y borradores de X](CONTENIDO_X.md). Compara publicaciones equivalentes y conserva impresiones, clics, respuestas pertinentes y fecha. Para medir descargas reales, hace falta una medición de descarga consentida o un registro del alojamiento.
4. Escoge una sola alerta para Pro según el problema que más hayan repetido los probadores. Registra precisión, latencia y alertas que el usuario consideró útiles.
5. Separa los hitos de publicación de software, emisión del token y cobro. Revisa responsables, operación y permisos de datos antes de cada paso.
