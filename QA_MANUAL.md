# Aceptación manual

La [validación del 28 de noviembre de 2026](docs/validacion/mainnet-2026-11-28/README.md) incluye la primera ejecución reproducible, la muestra elegida antes del análisis y los contrastes registrados.

Realiza la revisión contra mainnet con direcciones públicas. Prepara la muestra antes de consultar y deduplica por mint. Consulta de forma secuencial, en bloques pequeños según la cuota del proveedor. Registra los fallos como parte de la cobertura de la prueba.

## Muestra de 100 mints

| Mints | Grupo | Comprobación principal |
| ---: | --- | --- |
| 30 | SPL Token con actividad y metadatos | Mint, programa, decimales, permisos, nombre y símbolo |
| 20 | SPL Token recientes | Concentración, cobertura del RPC y disponibilidad de mercado |
| 15 | SPL Token con poca actividad | Cobertura escasa, liquidez baja y distinción entre cero y falta de valor |
| 15 | Token-2022 con distintas extensiones | Interpretación de metadatos internos y aviso sobre extensiones pendientes |
| 10 | Tokens con cuentas grandes conocidas | Top 10, mayor cuenta y concentración bruta |
| 5 | Oferta cero o casos especiales con suministro verificable | Ausencia de porcentajes cuando el denominador no permite el cálculo |
| 5 | Múltiples pools con actividad | Selección y trazabilidad de un solo pool en una prueba de mercado autorizada |
| **100** | | |

Si no dispones de cinco mints de oferta cero o casos especiales con evidencia fiable, registra cuántos casos verificaste y conserva la diferencia como cobertura pendiente. Haz también pruebas de control con una dirección inválida, una cuenta de token en lugar de una mint y una mint inexistente. Esos controles son adicionales a la muestra.

## Por cada informe

1. Registra mint, programa, UTC, latencia de la consulta, estado general e ID de informe.
2. Comprueba suministro y decimales, autoridades activas o ausentes y origen de nombre/símbolo.
3. Recalcula el saldo de la mayor y de hasta diez cuentas sobre el suministro bruto usando el JSON. Comprueba los slots y las filas descartadas. Describe cualquier desajuste entre consultas.
4. En una prueba autorizada de mercado, anota el identificador y la liquidez USD del pool elegido. Comprueba que el FDV y la capitalización sean campos independientes.
5. Comprueba que las señales reproducen las comparaciones y reflejan los datos faltantes. Conserva JSON y CSV para reproducir discrepancias.
6. Registra error, causa confirmada o desconocida y resultado del reintento sin copiar URLs con claves.

## Contraste de 20 mints

Selecciona antes del análisis cuatro mints de cada grupo de contraste. Usa una fuente independiente autorizada y de solo lectura que muestre la información necesaria.

| Casos | Grupo de contraste | Evidencia a guardar |
| ---: | --- | --- |
| 4 | SPL Token con metadatos | Programa, mint, cuenta Metaplex, nombre y símbolo |
| 4 | SPL Token recientes o de poca actividad | Suministro en unidades base, decimales y autorizaciones |
| 4 | Token-2022 | Programa, extensiones y campos compatibles |
| 4 | Concentración, suministro cero o especial | Saldos, denominador, escala y slots comparables |
| 4 | Pools múltiples o baja liquidez | ID de pool, hora, liquidez, FDV y capitalización cuando exista autorización |

Compara observaciones cercanas en tiempo, del mismo slot cuando sea posible, y por el mismo ID para valores de mercado. Registra campo, valor del informe, valor externo, unidad, UTC/slot de ambas observaciones, diferencia, causa y evidencia. Resume la cobertura por campo, recuento de 429 y timeouts, latencia mediana, latencia p95 y discrepancias pendientes.

## Controles adicionales

- Si el RPC no responde, confirma que la página informa el error o presenta valores obsoletos con su hora original.
- Con Ollama caído o desactivado, comprueba el resumen por reglas y la misma clasificación.
- Genera una demo y un informe real. Reabre ambos desde el historial. Comprueba las marcas de origen y UTC en pantalla, JSON y CSV.
- Revisa las vistas de inicio, informe e historial con teclado y en una ventana estrecha. Comprueba que el formulario, la tabla y las exportaciones siguen accesibles.
