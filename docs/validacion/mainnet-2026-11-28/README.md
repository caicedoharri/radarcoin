# Validación de Solana mainnet del 28 de noviembre de 2026

El MVP se instaló en **PROYECTO RADAR** con Python 3.12.14. Pasaron 119 pruebas automatizadas y `pip check`. `start.ps1` inició Flask en `127.0.0.1:8008` con depuración desactivada. La configuración local usa el nodo público de RpcNode para los datos básicos y conserva la opción de usar otro RPC autorizado.

## Resultado

| Comprobación | Resultado |
| --- | --- |
| Consultas de formulario con informe real en SQLite | 100 de 100 |
| Programa confirmado según la muestra | 100 de 100 · 85 SPL Token y 15 Token-2022 |
| Suministro y autoridades disponibles | 100 de 100 |
| Nombre verificado en cadena | 97 de 100 |
| Contrastes con un RPC independiente | 20 de 20 |
| Campos coincidentes entre ambos RPC | 143 de 143 |
| Concentración disponible en los informes | 0 de 100 |
| Tiempo de consulta en el ensayo con pausas | Mediana de 1,625 s · p95 de 1,688 s |

El formulario usó RpcNode. El cruce usó PublicNode/Allnodes y su método `getMultipleAccounts` con compromiso `finalized`. Se compararon el programa, los decimales, el suministro bruto y las autoridades. También se contrastaron nombre, símbolo o extensiones cuando ambos registros tenían esos datos. Los CSV conservan slots y hora UTC. Los 143 campos se refieren a lo observado en ambos RPC. La concentración no forma parte de ese total. [PublicNode](https://solana.publicnode.com/) · [getMultipleAccounts](https://solana.com/developers/docs/rpc/http/getmultipleaccounts)

El ensayo de HTTP local registró una entrada inválida con respuesta 422 y tres informes válidos. Se probaron la demo ficticia, BONK como SPL Token y USDG como Token-2022. Los dos informes reales presentaron suministro y metadatos verificados. Las exportaciones JSON y CSV conservaron la distinción entre datos reales y demo, y el historial se recuperó al reabrir la base. [Ensayo HTTP local](ensayo-local.json)

## Muestra y evidencia

Se fijaron 100 mints antes de ejecutar el formulario y se marcaron 20 para contraste independiente. El catálogo, los pools y los datos recientes procedieron de los endpoints publicados de Raydium. Se comprobó en cadena que cada dirección correspondía a una mint inicializada. La muestra cubre casos recientes, actividad y baja cobertura de mercado, varios pools, SPL Token y Token-2022. Los diez casos de menor suministro bruto dentro de la submuestra sustituyeron el grupo de saldos grandes porque la fuente pública carecía de esa lectura. El criterio mide cobertura del software sobre la muestra. [Documentación de Raydium](https://github.com/raydium-io/raydium-docs-v1/blob/main/sdk-api/rest-api.mdx) · [Esquema de datos](https://github.com/raydium-io/raydium-sdk-V2/blob/master/src/api/type.ts)

- [Muestra y procedencia](muestra.json)
- [100 consultas e IDs de informe](resultados.csv)
- [20 contrastes y slots de ambas fuentes](contrastes.csv)
- [Resumen de la ejecución](resumen.json)

Los CSV contienen cantidades brutas exactas en texto. Impórtalas como texto si el programa de hojas de cálculo redondea enteros largos. La base del ensayo se conserva por separado en `instance/qa-mainnet-20261128T011032Z.sqlite3`. Los IDs del ensayo HTTP corresponden a una segunda base temporal, usada para comprobar la persistencia sin mezclar su historial con la matriz.

## Concentración y sesiones pendientes

Solana documenta que sus RPC públicos desactivan `getTokenLargestAccounts`. La prueba directa a RpcNode devolvió HTTP 403 y confirmó la misma restricción del endpoint público. PublicNode restringió las consultas indexadas, MagicBlock devolvió 403, Solana Vibe Station agotó el tiempo de conexión, dRPC denegó acceso en el plan público y OnFinality pidió clave tras 429. La prueba de solo lectura de Pipeworx informó `upstream_unavailable` para BONK y USDG. [Restricción de Solana](https://solana.com/developers/docs/rpc/http/gettokenlargestaccounts) · [Nodos públicos de RpcNode](https://rpcnode.dev/es/public-nodes) · [Fuentes de Pipeworx](https://www.pipeworx.io/docs/reference/solana-rpc/)

El adaptador omite la operación en los endpoints públicos de Solana y RpcNode con restricción conocida. Conserva las lecturas básicas y registra `unsupported_public_rpc`. Para verificar la concentración en vivo hace falta un endpoint autorizado con el método habilitado. La siguiente comprobación consiste en consultar BONK y USDG, registrar saldos y suministro con sus slots y verificar la aritmética del informe. Si la cobertura de cuentas resulta insuficiente por el propio programa del token, el informe conserva esa limitación.

La beta está preparada y el ensayo técnico está hecho. Las sesiones con personas requieren participantes voluntarios y un canal autorizado de coordinación. [Protocolo de beta privada](../../BETA_PRIVADA.md)

## Repetir la matriz

Desde la raíz del proyecto, usa una carpeta de salida nueva para conservar la evidencia de esta ejecución. El intervalo limita el ritmo de las consultas públicas y la base de cada pasada queda aislada del historial de la aplicación.

```powershell
$env:SOLANA_RPC_ALLOWED_HOSTS = 'public-solana-mainnet.rpcnode.dev,solana-rpc.publicnode.com'
.\.venv\Scripts\python.exe -m quality.mainnet --muestra .\docs\validacion\mainnet-2026-11-28\muestra.json --rpc https://public-solana-mainnet.rpcnode.dev --contraste https://solana-rpc.publicnode.com --salida .\instance\qa-repeticion --intervalo 0.55
```
