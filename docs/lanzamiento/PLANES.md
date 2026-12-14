# Planes de MEME RADAR — definición definitiva

## Básico (gratis, sin cuenta ni wallet)

| Función | Límite |
|---|---|
| Analizar una mint (programa, suministro, autoridades, concentración) | Sin límite de consultas en la app |
| Demo web en vivo (pegar mint/wallet, datos públicos) | Sin registro, sin wallet |
| Compartir/analizar billeteras pegadas a mano | Hasta 5 direcciones por consulta |
| **Descubrimiento desde un token** | **Vista previa: 5 dueños** de las cuentas más grandes, con puntuación y grupos |
| Historial local + exportar JSON/CSV | Incluido |
| Seguir billeteras / grupos (watchlist) | **No** (eso es Pro) |

## Radar Pro — Holder con $RADAR (beta cerrada)

Mismo conjunto Pro que la suscripción; se entra verificando el saldo de
`$RADAR` firmado por tu wallet (sin clave privada, sin mover fondos).

| Función | Límite |
|---|---|
| Todo lo del plan Básico | — |
| **Descubrimiento completo** | **12 dueños** examinados por mint |
| **Seguir billeteras y grupos** (botón Seguir en cada resultado) | Hasta **20** (`WATCH_LIMIT`) |
| **Alertas de saldo** (monitor cada 60 s con la página Pro abierta) | Cambios de SOL y de tokens por billetera seguida |

## Radar Pro — Suscripción en USDC (misma puerta, otro pago)

| Función | Límite |
|---|---|
| Todo lo del plan Holder | Idéntico |
| Activación | Pago único mensual en USDC de Solana verificado en cadena (`RADAR_PRO_RECIPIENT` + `RADAR_PRO_USDC` en el servidor); 30 días por pago |

## El método RPC del descubrimiento (resuelto)

`getTokenLargestAccounts` lo bloquean o limitan los RPC públicos gratuitos
(RpcNode público lo desactiva; el oficial de Solana devuelve 429; otros lo
declinan bajo carga). Resolución definitiva en la app:

1. Se intenta con el RPC configurado.
2. Respaldo automático: RPC oficial de Solana y Pocket Network.
3. Si ninguno completa, la app lo dice claramente (sin datos inventados).

Para descubrimiento fiable desde el primer día, configura un RPC propio con
ese método (plan gratuito de Helius, por ejemplo):

1. Crea una cuenta gratuita en Helius y copia tu endpoint
   `https://mainnet.helius-rpc.com/?api-key=TU_CLAVE`.
2. En `%LOCALAPPDATA%\Meme Radar\Datos\` crea/edita `.env` con
   `SOLANA_RPC_URL=https://mainnet.helius-rpc.com/?api-key=TU_CLAVE`.
3. Reinicia la app. El resto de funciones usa ese mismo RPC.

La web alojada en Cloudflare es estática: no necesita ningún RPC propio y
este bloqueo no impide subirla; su demo en vivo ya prueba dos endpoints y
degrada con «No data» donde un método está bloqueado.
