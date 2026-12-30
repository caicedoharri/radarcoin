# MEME RADAR AI v1.0

Aplicación local en español para examinar una mint de Solana. Genera un informe con permisos de emisión y congelación, suministro, concentración bruta, señales reproducibles, fuentes y hora UTC. Incluye una demo ficticia que funciona sin red, historial en SQLite y exportaciones JSON y CSV.

La [edición de escritorio para Windows x64](desktop/README.md) abre el análisis en su propia ventana e incluye un instalador.

## Entrega 1.2.0

- `release/Meme-Radar-Setup-1.2.0-x64.exe` instala la app gratuita.
- `release/Meme-Radar-Web-1.2.0.zip` contiene la web lista para alojamiento estático, con el mismo instalador, demo y logo.
- `release/Meme-Radar-Kit-Lanzamiento.zip` agrupa imagen de Pump.fun, banner, video real y textos. La [ficha de lanzamiento](docs/lanzamiento/PUMP_FUN.md) incluye la comprobación en Solana.

## Instalación en Windows 11

En Windows x64 necesitas Python 3.12 o 3.11 y PowerShell. La instalación descarga dependencias gratuitas de PyPI. El análisis real requiere conexión con Solana. Abre PowerShell en la carpeta extraída `meme-radar-ai` y ejecuta los comandos de instalación y arranque.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Abre [http://127.0.0.1:8008](http://127.0.0.1:8008). Usa **Ver informe demo** para comprobar el flujo sin red. Para una consulta real, pega una mint y pulsa **Analizar**. El historial guarda cada informe generado. Detén el servidor con **Ctrl+C** en su ventana de PowerShell.

La copia instalada en **PROYECTO RADAR** ya tiene su entorno virtual. En esa carpeta puedes ejecutar directamente el comando de arranque.

Para iniciar RADAR y abrir la pantalla de billeteras en el navegador, ejecuta este comando desde la carpeta del proyecto.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -OpenWallets -SolanaPublicRpc
```

Pega hasta cinco direcciones públicas de Solana, una por línea, y pulsa **Analizar billeteras**. Verás el saldo de SOL y los tokens SPL y Token-2022 agrupados por mint. El análisis necesita conexión a internet y muestra los datos faltantes de cada consulta. `-SolanaPublicRpc` usa el RPC público oficial de Solana para ese arranque. Si omites la opción, RADAR usa su proveedor configurado. Las consultas de billeteras no se guardan en el historial de mints.

`setup.ps1` crea `.venv`, instala las dependencias y copia `.env.example` a `.env` si todavía no existe. Si Python no está en el lanzador `py`, indica su ruta con `-PythonPath`.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1 -PythonPath 'C:\ruta\a\Python312\python.exe'
```

Si el puerto 8008 está ocupado, arranca en 8010 y abre [http://127.0.0.1:8010](http://127.0.0.1:8010).

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Port 8010
```

`Bypass` se aplica únicamente a ese proceso de PowerShell. El servidor escucha en `127.0.0.1` con depuración desactivada.

## Safe Top 10 (Auto-Filter)

En la pantalla principal de Meme Radar, pulsa **Safe Top 10 (Auto-Filter)**. La lista muestra hasta diez resultados, ordenados por el puntaje de riesgo de RugCheck (de menor a mayor), con enlaces a GMGN y Solscan. En consola, ejecuta el mismo escáner con el entorno virtual del proyecto.

```powershell
.\.venv\Scripts\python.exe .\scanner.py
```

La consola guarda `safe-top-AAAA-MM-DD.json` y `safe-top-AAAA-MM-DD.csv` en `instance/safe-top`, con fecha UTC. Puedes elegir otra carpeta con `--output-dir`. Un escaneo sin resultados guarda el informe y el CSV con encabezados. El JSON distingue un ranking vacío de un fallo de cobertura.

La búsqueda reúne perfiles, tokens impulsados, comunidades y anuncios de DEX Screener, mints de las listas públicas de RugCheck y búsquedas por tramos de liquidez y valoración de DexPaprika. El JSON indica cuántas mints aportó cada fuente antes de deduplicarlas entre sí. El escaneo puede tardar varios minutos por el límite de consultas públicas de RugCheck. [DEX Screener](https://docs.dexscreener.com/api/reference) · [RugCheck](https://fluxrpc.com/docs/rugcheck/getting-started) · [DexPaprika](https://docs.dexpaprika.com/tutorials/token-screener)

Para cada candidato toma el pool de mayor liquidez que DEX Screener informa con la mint como activo base. Exige liquidez superior a 30.000 USD, capitalización informada de 60.000 a 2.000.000 USD, más de una hora desde la creación del pool y una razón de volumen de 24 horas a liquidez inferior a 40. [Referencia de DEX Screener](https://docs.dexscreener.com/api/reference)

RugCheck debe indicar que al menos el 99% de la liquidez del mismo pool está bloqueada o quemada. El filtro exige menos del 5% de suministro asociado a redes detectadas, hasta cinco cuentas vinculadas activas y ninguna alerta `danger`. La detección de redes se limita a las señales y a la cobertura de RugCheck. [Informe de RugCheck](https://fluxrpc.com/docs/rugcheck/getTokenReport) · [Detección de insiders](https://fluxrpc.com/docs/rugcheck/insider-trading-detection)

El RPC público de Solana confirma las autoridades de emisión y congelación revocadas. Para pasar el límite de concentración, las cuentas del censo deben sumar el suministro leído en cadena y los diez mayores propietarios deben reunir menos del 20%. Se incluyen los propietarios de cuentas de pools. Los Token-2022 pasan esta comprobación solo si sus extensiones de mint son compatibles con el análisis. Si el RPC no permite completar el censo, el candidato queda fuera. El escáner funciona con APIs públicas, sin claves ni conexión de billetera. [Solana RPC](https://solana.com/developers/docs/rpc/http/getprogramaccounts) · [Extensiones de Solana](https://solana.com/developers/docs/tokens/extensions)

## Configuración

Edita `.env` y reinicia la aplicación. Cada línea activa contiene un par literal `NOMBRE=valor`. Los comentarios ocupan líneas completas. Las variables ya definidas en PowerShell tienen prioridad.

| Variable | Valor inicial | Uso |
| --- | --- | --- |
| `PORT` | `8008` | Puerto local |
| `SOLANA_RPC_URL` | `https://api.mainnet.solana.com` | RPC de Solana mainnet. Con una clave propia de Helius, usa `https://mainnet.helius-rpc.com/?api-key=TU_CLAVE` |
| `SOLANA_RPC_ALLOWED_HOSTS` | Vacío | Dominios de confianza adicionales separados por coma. El RPC requiere HTTPS en el puerto 443 y usa la URL de configuración, nunca una URL del formulario |
| `MARKET_ENABLED` | `0` | Activa el adaptador opcional de DEX Screener junto con la segunda variable |
| `DEXSCREENER_AUTHORIZED` | `0` | Usa `1` si has confirmado el permiso aplicable a tu prueba |
| `OLLAMA_ENABLED` | `0` | Activa el resumen opcional con un modelo local instalado |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Servicio Ollama en bucle local |
| `OLLAMA_MODEL` | `mistral` | Nombre de un modelo instalado |
| `OLLAMA_TIMEOUT_SECONDS` | `30` | Tiempo de respuesta permitido por petición local. Admite de 3 a 60 segundos |
| `CACHE_TTL_SECONDS` | `90` | Segundos durante los que se reutiliza una observación en memoria |
| `CACHE_STALE_SECONDS` | `900` | Edad máxima para reutilizar como obsoleta una observación ante fallos transitorios |
| `TOP10_THRESHOLD_PCT` | `40` | Umbral estricto de concentración bruta de hasta diez cuentas |
| `LARGEST_THRESHOLD_PCT` | `10` | Umbral estricto de concentración bruta de la mayor cuenta |
| `LIQUIDITY_THRESHOLD_USD` | `10000` | Umbral inferior de liquidez del pool seleccionado |
| `RADAR_GATE_ENABLED` | `0` | Activa el acceso con `$RADAR`; exige mint y umbral |
| `RADAR_MINT` | Vacío | Dirección mint pública del token del proyecto |
| `RADAR_MIN_TOKENS` | `0` | Cantidad mínima de `$RADAR` en unidades del token |
| `RADAR_TOKEN_DECIMALS` | `6` | Decimales de la mint; confírmalos en cadena |
| `RADAR_ACCESS_HOURS` | `24` | Horas de duración de una sesión verificada |
| `SECRET_KEY` | Vacío | Clave de sesión para producción; si está vacía se genera al arrancar |

Los RPC públicos de Solana desactivan `getTokenLargestAccounts`. El endpoint público de RpcNode también lo restringe. El MVP sigue leyendo los datos básicos y deja la concentración sin valor con la explicación correspondiente. Un endpoint autorizado que sirva ese método permite validar las cuentas y calcular la concentración. Guarda su URL en `.env` y, si usa un dominio nuevo, añádelo a `SOLANA_RPC_ALLOWED_HOSTS`. [Restricción de la RPC pública de Solana](https://solana.com/developers/docs/rpc/http/gettokenlargestaccounts) · [Alcance de los nodos públicos de RpcNode](https://rpcnode.dev/es/public-nodes)

Para repetir sin credenciales la configuración pública del ensayo técnico del 28 de noviembre de 2026, usa estos valores para las lecturas de mint, suministro y metadatos.

```dotenv
SOLANA_RPC_URL=https://public-solana-mainnet.rpcnode.dev
SOLANA_RPC_ALLOWED_HOSTS=public-solana-mainnet.rpcnode.dev
```

Para una prueba de mercado autorizada, configura ambos valores de mercado en `1`. La API devuelve pares para la mint consultada. El informe usa únicamente la mint como activo base, elimina duplicados por ID y elige la mayor liquidez USD informada. Desempata por ID de pool. Si ningún pool elegible informa liquidez, conserva el primer ID en orden lexicográfico y la liquidez queda sin evaluar. Los datos corresponden al pool mostrado y la hora UTC indica cuándo se consultaron. La capitalización explícita del proveedor se marca como parcial porque la oferta circulante carece de verificación independiente. FDV y capitalización van en campos separados. [Referencia de DEX Screener](https://docs.dexscreener.com/api/reference) · [Condiciones de la API](https://docs.dexscreener.com/api/api-terms-and-conditions)

Para usar la IA, inicia tu instalación local de Ollama con sus funciones en la nube desactivadas (`OLLAMA_NO_CLOUD=1` en el proceso de Ollama) y carga previamente el modelo elegido. Después activa `OLLAMA_ENABLED=1` en MEME RADAR AI. La aplicación comprueba el modelo instalado y solo le envía métricas numéricas normalizadas y reglas aplicadas. Ollama elige el orden y el estilo de frases aprobadas. Ante indisponibilidad o respuesta inválida se conserva el resumen determinista. [Modo local de Ollama](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features) · [Respuestas estructuradas](https://docs.ollama.com/capabilities/structured-outputs)

## Cómo interpretar los informes

- Una mint se identifica por su programa propietario y su tipo de cuenta. El nombre y el símbolo proceden de la cuenta canónica de Metaplex en SPL Token, o de metadatos incorporados y vinculados a la propia mint en Token-2022. Son campos registrados en cadena por sus responsables. Los archivos enlazados desde los metadatos quedan fuera de la consulta. [Solana RPC](https://solana.com/developers/docs/rpc/http/getaccountinfo) · [Metaplex Token Metadata](https://www.metaplex.com/docs/smart-contracts/token-metadata) · [Metadatos Token-2022](https://solana.com/developers/docs/tokens/extensions/metadata)
- La RPC devuelve hasta 20 cuentas de token. La concentración divide los saldos de hasta las 10 mayores y el saldo de la mayor entre el suministro total. Se conserva la aritmética exacta en unidades mínimas para evaluar las reglas. Las cuentas pueden pertenecer a personas, pools, custodios u otros programas. El informe deja sin calcular los porcentajes cuando el suministro o la cobertura son insuficientes, por ejemplo con suministro cero o con los saldos especiales de wrapped SOL. [Cuentas mayores](https://solana.com/developers/docs/rpc/http/gettokenlargestaccounts) · [Suministro](https://solana.com/developers/docs/rpc/http/gettokensupply)
- Los umbrales son ejemplos configurables. Las reglas aplican comparaciones estrictas `>` para concentración y `<` para liquidez. Se registran versión, umbral, valor y fuente. Las alertas altas tienen prioridad en el estado general. La cobertura incompleta aparece como una señal adicional aunque haya otras alertas.
- `Verificado` indica un valor leído y validado en la fuente indicada. `Parcial` señala cobertura limitada o falta de corroboración. `No disponible` indica que no hay valor utilizable. `Obsoleto` conserva un valor anterior marcado con su hora original y excluido de las alertas vigentes. `Demo` identifica datos ficticios. Los informes del historial son instantáneas fechadas.

La evaluación es informativa. Los umbrales no están calibrados estadísticamente. El MVP tiene cobertura parcial para extensiones Token-2022. La coordinación de wallets, el bloqueo de liquidez y la posibilidad de vender quedan fuera de su alcance. El servidor y la RPC pública están destinados al prototipo local. [Endpoints públicos de Solana](https://solana.com/developers/docs/references/clusters)

## Acceso con `$RADAR` y Radar Pro

La app incluye una puerta de acceso para holders. La página `/acceso` conecta una wallet compatible, solicita la firma de un mensaje y comprueba el saldo de la mint configurada con el RPC de Solana. La firma no es una transacción y no mueve fondos. Si el RPC no entrega todas las cuentas de token, el acceso se deniega.

`/pro` es la beta de Radar Pro: guarda billeteras públicas y compara sus saldos entre instantáneas. La app básica, el análisis de mints, el historial y las exportaciones siguen siendo gratuitos y no requieren token.

Para activarlo después del lanzamiento, edita `.env`:

```dotenv
RADAR_GATE_ENABLED=1
RADAR_MINT=LA_MINT_VERIFICADA
RADAR_MIN_TOKENS=1000000
RADAR_TOKEN_DECIMALS=6
RADAR_ACCESS_HOURS=24
SECRET_KEY=UNA_CLAVE_LARGA_Y_ALEATORIA
```

El umbral se expresa en unidades del token, no en dólares. No se debe cambiar en silencio. La política y los casos de aceptación están en [PLAN_COMERCIAL.md](docs/lanzamiento/PLAN_COMERCIAL.md) y [TOKENOMICS_Y_UTILIDAD.md](docs/lanzamiento/TOKENOMICS_Y_UTILIDAD.md).

## Web oficial y lanzamiento

La web estática está en `sites/meme-radar/dist`. Incluye el logo del token, la demo, la descarga verificada, la explicación del acceso y la ficha de `$RADAR`. Para previsualizarla:

```powershell
.\.venv\Scripts\python.exe -m http.server 8010 --directory .\sites\meme-radar\dist
```

Abre [http://127.0.0.1:8010](http://127.0.0.1:8010). La descarga directa guarda un solo `.EXE`. La sección de descarga también permite comprobar su SHA-256 antes de guardarlo. Después de crear la moneda y copiar la firma pública de creación, prepara el registro con:

```powershell
.\.venv\Scripts\python.exe .\sites\meme-radar\publish_mint.py LA_MINT --signature FIRMA_PUBLICA_DE_CREACION --pumpfun https://pump.fun/coin/LA_MINT
```

La guía completa está en [GUIA_LANZAMIENTO_PUMP_FUN.md](docs/lanzamiento/GUIA_LANZAMIENTO_PUMP_FUN.md). El calendario de X está en [CALENDARIO_X.md](docs/lanzamiento/CALENDARIO_X.md) y los textos de prensa en [KIT_PRENSA.md](docs/lanzamiento/KIT_PRENSA.md).

## Historial y exportaciones

SQLite guarda los informes en `instance/meme-radar.sqlite3`, excluido de Git junto con la configuración local. La demo usa datos separados de las cachés y conserva su marca en el historial, JSON y CSV. Para respaldar la base detén la aplicación y copia el archivo SQLite. JSON incluye métricas, señales, cuentas y evidencia acotada. CSV contiene una fila por métrica, con coma como separador y UTF-8 con BOM. Los importes en JSON se conservan como texto decimal para evitar pérdida de precisión.

## Pruebas y solución de problemas

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

Las pruebas automatizadas usan fixtures o dobles locales. `pytest.ini` guarda los temporales en `.pytest-tmp` para evitar bloqueos de la carpeta temporal del sistema en Windows. Consulta la [lista de aceptación](QA_MANUAL.md), la [validación en mainnet del 28 de noviembre de 2026](docs/validacion/mainnet-2026-11-28/README.md) y el [protocolo de beta privada](docs/BETA_PRIVADA.md).

### Verificación de la entrega

- Windows x64, Python 3.12.14, 176 pruebas de pytest superadas y dependencias consistentes con `pip check`.
- Inicio y demo comprobados en Edge en tamaños de escritorio y móvil. Por HTTP local se verificaron informes, historial SQLite y exportaciones JSON y CSV.
- Consultas de solo lectura a BONK y USDC en Solana mainnet el 26 de noviembre de 2026. Se obtuvieron la mint, autoridades, suministro y metadatos de cadena. La RPC pública aplicó límites y el RPC alternativo bloqueó la consulta de cuentas grandes. Los informes mostraron la concentración como no disponible. El cálculo exacto y las señales se comprobaron con fixtures.
- Ollama local con Mistral respondió con un resumen válido sobre métricas de prueba. También se comprobó el resumen determinista tras un tiempo de espera.
- DEX Screener quedó desactivado y se comprobó con fixtures. El registro de mainnet del 28 de noviembre recoge la ejecución posterior de la muestra y sus contrastes.

| Síntoma | Acción |
| --- | --- |
| La dirección no es válida | Pega una dirección pública de mint en base58. Una cuenta de token o de wallet no identifica la mint |
| La mint no existe | Comprueba la dirección y que tu RPC esté conectada a mainnet |
| RPC limitada o caída | Espera y reintenta. Si persiste, revisa la conectividad o configura un RPC mainnet autorizado. La demo sigue operativa |
| Sin mercado | Comprueba el estado de las dos variables de mercado y si hay pools elegibles |
| Ollama no aparece como fuente | Revisa servicio, modelo instalado, modo local y tiempo de respuesta. El informe muestra la fuente efectiva de su resumen |
| El formulario caducó | Recarga la página tras reiniciar el servidor |

## Archivos

- `run.py`, `setup.ps1` y `start.ps1` controlan configuración, instalación y arranque.
- `app/routes.py`, `app/templates/` y `app/static/` implementan las vistas y exportaciones.
- `app/services/` contiene los adaptadores, el transporte HTTP y la caché.
- `app/analysis.py`, `app/risk.py`, `app/demo.py` y `app/db.py` componen informes, reglas, datos ficticios y persistencia.
- `tests/` y `QA_MANUAL.md` contienen la verificación reproducible.
