# $RADAR: utilidad, suministro y transparencia

Este documento fija la política pública del token. No es una promesa de precio ni una recomendación de compra. Cualquier cambio futuro debe publicarse antes de aplicarse.

## 1. Qué es $RADAR

`$RADAR` es el token comunitario de MEME RADAR en Solana. Su función prevista es desbloquear funciones avanzadas de la app y coordinar el acceso a la beta de Radar Pro. No representa acciones, participaciones, deuda ni derecho a beneficios.

La app básica seguirá disponible gratis. El token no es necesario para analizar una mint, abrir la demo, consultar el historial o exportar un informe.

## 2. Utilidad prevista

| Función | Estado | Cómo funciona |
| --- | --- | --- |
| Acceso Holder a Radar Pro | Beta técnica | Wallet firma un mensaje; el servidor comprueba el saldo de la mint con el RPC |
| Seguimiento de billeteras | Beta técnica | Guarda billeteras y compara instantáneas de saldo |
| Alertas avanzadas | En diseño | Se activarán cuando exista un motor de alertas probado y un límite de falsos positivos |
| Suscripción Pro | En diseño | Pago en SOL o USDC para quien prefiera no comprar el token |
| Comunidad | En preparación | Pruebas cerradas, prioridades del producto y avisos del lanzamiento |

Las funciones en diseño no se anuncian como disponibles. La beta puede cerrarse, cambiar de requisitos o pausarse si los datos no son fiables.

## 3. Umbral de acceso

El umbral se expresa en unidades de `$RADAR`, no en dólares. Es una decisión operativa y debe publicarse antes de abrir la beta.

Ejemplo de configuración:

```dotenv
RADAR_GATE_ENABLED=1
RADAR_MINT=LA_MINT_VERIFICADA
RADAR_MIN_TOKENS=1000000
RADAR_TOKEN_DECIMALS=6
RADAR_ACCESS_HOURS=24
```

Reglas:

- El servidor consulta la mint del proyecto y suma las cuentas de token de la wallet.
- La comprobación usa compromiso `finalized`.
- Si el RPC no entrega todos los datos, el acceso se deniega.
- El saldo nunca se toma del navegador.
- El acceso caduca y se vuelve a comprobar.
- La firma es un mensaje, no una transacción; no mueve fondos.
- La wallet no se custodiza y no se pide la clave privada.

Si más adelante se usa un umbral en dólares, hay que documentar la fuente del precio, la antigüedad máxima, la liquidez, la manipulación posible y la política de gracia. No se debe cambiar el umbral en silencio.

## 4. Suministro y distribución

La creación en Pump.fun determina el suministro y la distribución inicial. Antes de anunciar cifras, confirma en cadena:

- suministro total;
- decimales;
- mint authority;
- freeze authority;
- cuenta del creador;
- comisiones de creador;
- estado de la curva de liquidez.

Política propuesta:

| Concepto | Política |
| --- | --- |
| Preventa | No |
| Asignación privada | No |
| Asignación del equipo | No se asigna una reserva oculta; cualquier compra del creador se divulga |
| Suministro inicial | El que fije Pump.fun; se verifica antes de publicar |
| Comisiones de creador | A tesorería del proyecto; dirección pública |
| Liquidez | La que gestione Pump.fun según sus condiciones vigentes; no se promete bloqueo sin verificarlo |
| Recompras o quemas | No se prometen; si existen, se anuncian con reglas y evidencia |

No inventes una tabla de tokenomics con porcentajes que no controlas. Si no hay reserva de equipo, dilo. Si hay una compra inicial, publica el importe aproximado y la wallet.

## 5. Tesorería

- Dirección pública: se publica antes del lanzamiento.
- Control: multisig si es posible.
- Uso: desarrollo, infraestructura, RPC, diseño, soporte y marketing.
- Reporte: resumen mensual de entradas y salidas, sin datos personales.
- Separación: la wallet creadora no debe ser la misma que la wallet personal del fundador.
- Seguridad: hardware wallet o multisig; nunca una seed en la nube.

## 6. Modelo de negocio

1. **Gratis**: app básica, demo, historial y exportaciones.
2. **Holder**: acceso a Radar Pro con saldo mínimo de `$RADAR`.
3. **Pro**: suscripción en SOL o USDC para funciones avanzadas, sin necesidad de token.
4. **Afiliados**: enlaces identificados a herramientas externas, con divulgación visible. No hay enlaces activos todavía.

El objetivo es que el producto tenga valor por sí mismo. El token es un mecanismo de acceso y comunidad, no una promesa de rentabilidad.

## 7. Divulgaciones obligatorias

- `$RADAR` es un token de utilidad, no una inversión garantizada.
- El precio puede caer a cero.
- La liquidez puede ser insuficiente para vender.
- Las funciones futuras pueden retrasarse o no existir.
- Los datos de la app son informativos y pueden estar incompletos.
- La app no ejecuta operaciones ni custodia fondos.
- Nadie del proyecto pedirá tu frase semilla.
- Las cifras de mercado y las comisiones de afiliados deben verificarse con cada proveedor.

## 8. Cambios de política

Cualquier cambio en el umbral, la tesorería, las comisiones o la utilidad se publica con:

1. fecha y hora UTC;
2. motivo;
3. versión anterior y nueva;
4. impacto para holders;
5. periodo de gracia, si aplica;
6. evidencia o transacción cuando corresponda.

La transparencia no elimina el riesgo, pero permite que la comunidad evalúe las decisiones con información.
