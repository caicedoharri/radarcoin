# Guía de lanzamiento de $RADAR en Pump.fun

Esta guía deja el lanzamiento listo para ejecutar, pero **no crea la moneda por ti**. La creación exige conectar una wallet, revisar los datos y firmar una transacción. La identidad definitiva del token es su dirección mint, no su nombre ni su ticker.

> Aviso: este documento es operativo e informativo. No es asesoramiento financiero, fiscal ni jurídico. No prometas precio, rendimientos, liquidez garantizada ni respaldo de capital. Si el proyecto se dirige a la UE, revisa con asesoramiento local la clasificación y las obligaciones de MiCA antes de promocionar el token.

## 1. Estado de partida

| Elemento | Estado |
| --- | --- |
| App de Windows 1.2.0 | Instalación, demo, exportaciones y desinstalación verificadas |
| Web oficial | Entrega estática en `release/Meme-Radar-Web-1.2.0.zip` |
| Logo del token | `release/Meme-Radar-PumpFun.png` (1024 × 1024) |
| Banner de X | `assets/brand/meme-radar-x-banner.png` (1500 × 500) |
| Acceso con `$RADAR` | Implementado; se activa al configurar la mint y el umbral |
| Radar Pro | Seguimiento con alertas de saldo y módulo de suscripción USDC en pruebas |
| Mint de Pump.fun | Pendiente de firma y confirmación |
| Cuenta de X | Debe existir y estar controlada por el proyecto antes del anuncio |
| Dominio público | Debe estar publicado con HTTPS antes de añadirlo a Pump.fun |

## 2. Decisiones que hay que cerrar antes de firmar

### 2.1 Nombre, ticker e identidad

- Nombre: **Meme Radar**.
- Ticker: **RADAR**.
- Red: **Solana mainnet**.
- Imagen: `Meme-Radar-PumpFun.png`.
- Web: la URL pública de `sites/meme-radar/dist`, comprobada desde una ventana sin sesión.
- X: solo la cuenta oficial controlada por el proyecto.
- Telegram/Discord: solo si hay moderación real. Un enlace vacío o sin moderadores es peor que no tenerlo.

La metadata de Pump.fun queda fijada al crear la moneda. Revisa dos veces el nombre, el ticker, la imagen y los enlaces. No publiques una mint hasta verla en el explorador y en la ficha de Pump.fun.

### 2.2 Wallet creadora y tesorería

1. Crea una wallet **exclusiva** para el proyecto. No uses una wallet personal, de exchange o que hayas compartido en capturas.
2. Guarda la frase semilla fuera del equipo, en papel o en un gestor de secretos. Nunca en Discord, Telegram, X, Google Drive ni en una nota del navegador.
3. Si es posible, usa una hardware wallet para la tesorería. Para la firma de creación, una wallet de software dedicada con fondos limitados es aceptable; después mueve los ingresos a una multisig.
4. Separa tres funciones:
   - **Creadora**: firma la creación y figura como creador en Pump.fun.
   - **Tesorería**: recibe comisiones de creador; idealmente una multisig (por ejemplo, Squads).
   - **Operación**: paga pruebas, RPC y servicios; nunca guarda el grueso de los fondos.
5. Financia la wallet creadora con SOL suficiente para la comisión de red y, si decides hacerlo, una compra inicial pequeña. No uses dinero que no puedas perder.
6. Comprueba la dirección pública antes de firmar. Guarda una captura y el hash de la transacción.

### 2.3 Compra inicial y comisiones

- La compra inicial es opcional. Si la haces, que sea pequeña, decidida antes de mirar el precio y **divulgada** en X o en la web.
- No compres una asignación grande para venderla después: es la forma más rápida de destruir la confianza.
- Decide qué harás con las comisiones de creador antes del lanzamiento. Publica la dirección de tesorería y una política simple:
  - porcentaje para desarrollo;
  - porcentaje para infraestructura y RPC;
  - porcentaje para marketing;
  - porcentaje para la comunidad.
- No prometas recompras, quemas ni pagos a holders si no existe un mecanismo verificable y probado.

### 2.4 Suministro y autoridades

Pump.fun crea la moneda con su configuración estándar. Antes de anunciar nada, verifica en el explorador:

- dirección mint exacta;
- programa propietario (SPL Token o Token-2022);
- decimales (los tokens de Pump.fun suelen usar 6, pero confirma la ficha);
- suministro total;
- mint authority y freeze authority;
- metadata y enlaces;
- que la cuenta mint no sea un token falso con el mismo nombre.

No afirmes que la liquidez está bloqueada, que el contrato está auditado o que las autoridades están revocadas hasta comprobarlo en cadena. Si no lo has comprobado, dilo.

## 3. Activos y textos listos

### 3.1 Ficha para Pump.fun

| Campo | Valor |
| --- | --- |
| Nombre | Meme Radar |
| Símbolo | RADAR |
| Imagen | `release/Meme-Radar-PumpFun.png` |
| Web | URL oficial con HTTPS |
| X | Cuenta oficial del proyecto |
| Telegram | Opcional, solo con moderación |
| Descripción | Usa una de las versiones siguientes |

Descripción breve en español:

> Meme Radar es una comunidad alrededor de una app de análisis informativo para Solana. La app consulta mints y billeteras públicas, guarda informes con fuentes y hora de consulta y ofrece una versión básica gratuita para Windows. $RADAR está previsto para desbloquear funciones avanzadas; lo que aún está en diseño se identifica como futuro.

Descripción breve en inglés:

> Meme Radar is a community around an informational Solana analysis app. It reads public mints and wallets, saves reports with sources and timestamps, and offers a free basic Windows app. $RADAR is planned to unlock advanced features; anything still in design is labeled as future work.

No incluyas en la descripción promesas de rentabilidad, “100x”, “safe”, “audited” ni enlaces a grupos no oficiales.

### 3.2 Kit de marca

- `assets/brand/hero.jpg`: arte principal, 1920 × 1080 px.
- `assets/brand/logo.png`: robot radar, 1024 × 1024 px con fondo transparente.
- `assets/brand/logo-badge.png`: robot sobre disco oscuro, para avatar y ficha de Pump.fun.
- `assets/brand/meme-radar-x-banner.png`: banner de X.
- `assets/brand/ventana.webp`: vista de la interfaz usada en la web.
- `sites/meme-radar/dist/assets/og.jpg`: imagen social de la web.
- `assets/brand/kit-marca.zip`: paquete listo para descargar.
- `assets/brand/FICHA_MARCA.md`: paleta, nombres y reglas de comunicación.

### 3.3 Enlaces que deben estar listos

1. Web oficial con HTTPS y sin errores.
2. Cuenta de X con biografía, avatar, banner y enlace a la web.
3. Ficha de Pump.fun creada.
4. Página `/acceso` de la app con la mint configurada, aunque la beta esté cerrada.
5. Documento de términos y aviso de riesgo en la web. Si no hay términos, al menos un aviso claro de que es información y no asesoramiento.

## 4. Creación en Pump.fun, paso a paso

La interfaz de Pump.fun cambia. Verifica cada campo en [la página oficial de creación](https://solana.pump.fun/create) y no firmes si algo no coincide.

1. Abre `https://solana.pump.fun/create` desde un navegador actualizado y sin extensiones sospechosas.
2. Conecta la wallet creadora. Comprueba que la dirección que aparece es la correcta.
3. Pulsa la opción de crear una moneda nueva.
4. Sube `logo-badge.png`. Revisa el recorte y que se vea bien en círculo y en cuadrado.
5. Escribe el nombre **Meme Radar** y el ticker **RADAR**. Revisa mayúsculas y espacios.
6. Pega la descripción aprobada.
7. Añade la web oficial y la cuenta de X. No añadas enlaces que no controles.
8. Revisa las opciones avanzadas. Si no entiendes un modo especial, no lo actives en la primera emisión. No actives nada que prometa recompensas o impuestos si no sabes exactamente cómo se calcula y quién lo controla.
9. Decide la compra inicial. Si es 0, escribe 0 y no compres en el mismo formulario. Si compras, revisa el importe y el slippage antes de firmar.
10. Revisa el resumen completo: nombre, ticker, imagen, descripción, enlaces, wallet, importe y comisión estimada.
11. Firma la transacción en la wallet. No firmes una transacción que no hayas revisado.
12. Espera la confirmación. Guarda:
    - dirección mint;
    - firma de la transacción;
    - hora UTC;
    - captura del explorador;
    - URL de la ficha de Pump.fun.
13. Verifica la mint en [Solana Explorer](https://explorer.solana.com/) y en la ficha de Pump.fun. Compara carácter por carácter.
14. Publica la mint primero en la web y en la cuenta oficial. Después añade enlaces a mercados.

## 5. Verificación después de crear

| Comprobación | Evidencia |
| --- | --- |
| La mint existe y es la misma en Pump.fun y en el explorador | Captura con la dirección completa y la firma |
| El ticker y el nombre coinciden | Ficha de Pump.fun y metadata on-chain |
| La imagen es la correcta | Captura de la ficha y del explorador |
| La web y la X son las oficiales | Enlaces abiertos desde una sesión ajena |
| Autoridades y decimales | Lectura del explorador; no supongas |
| Tesorería y creador | Direcciones públicas publicadas |
| Acceso con `$RADAR` | Prueba con una wallet que tenga saldo y otra sin saldo |
| Token falso con el mismo nombre | Búsqueda del ticker y comparación por mint |

## 6. Activar el acceso con `$RADAR` en la app

Cuando la mint esté confirmada, edita `.env`:

```dotenv
RADAR_GATE_ENABLED=1
RADAR_MINT=LA_MINT_VERIFICADA
RADAR_MIN_TOKENS=1000000
RADAR_TOKEN_DECIMALS=6
RADAR_ACCESS_HOURS=24
SECRET_KEY=UNA_CLAVE_LARGA_Y_ALEATORIA
```

Sustituye `1000000` por el umbral aprobado. El umbral se expresa en **unidades del token**, no en dólares. Si quieres un umbral equivalente a USD 20 o 50, necesitas una fuente de precio, una política de actualización y protección contra manipulaciones; no lo improvises con el precio que muestre un solo mercado.

Comprueba:

1. La app arranca sin errores.
2. `/acceso` muestra la mint y el umbral correctos.
3. Una wallet con saldo suficiente puede firmar y entrar en `/pro`.
4. Una wallet sin saldo recibe un mensaje claro y no entra.
5. Una segunda wallet con la misma mint suma sus cuentas de token.
6. Un RPC caído no concede acceso.
7. El acceso caduca y se puede renovar.
8. Nadie puede cambiar el saldo desde el navegador.

Guarda el resultado de las pruebas y la fecha. Si algo falla, desactiva la beta antes de anunciarla.

## 7. Día del lanzamiento

### T-48 horas

- [ ] Web publicada con HTTPS y descarga comprobada.
- [ ] Cuenta de X revisada y con enlace a la web.
- [ ] Mint aún no publicada; no hay anuncios con direcciones falsas.
- [ ] Wallet creadora financiada y probada con una transacción pequeña.
- [ ] Tesorería y política de comisiones decididas.
- [ ] Textos y capturas revisados.
- [ ] Equipo de soporte y moderación disponible.
- [ ] Aviso legal y de riesgo visible.

### T-2 horas

- [ ] Cerrar cambios de código y de metadata.
- [ ] Comprobar que el instalador sigue descargándose y verifica SHA-256.
- [ ] Abrir la web en una ventana sin sesión y en móvil.
- [ ] Preparar los tuits del día.
- [ ] Preparar la primera respuesta con la web y el enlace de Pump.fun.
- [ ] Confirmar que nadie del equipo publicará una mint antes de tiempo.

### T-0

1. Crear la moneda y confirmar la transacción.
2. Publicar la mint en la web.
3. Publicar el tuit principal sin URL externa, con un vídeo o captura del producto.
4. Publicar la primera respuesta con la web y Pump.fun.
5. Fijar el tuit.
6. Verificar la mint en el explorador y en Pump.fun una vez más.
7. Responder preguntas con datos, no con promesas.
8. Vigilar suplantaciones y reportar cuentas falsas.

### T+2 horas

- [ ] Comprobar que la mint publicada es la correcta en todos los canales.
- [ ] Revisar que la app y la web siguen disponibles.
- [ ] Responder a los primeros usuarios.
- [ ] Anotar errores, preguntas y quejas.
- [ ] No entrar en discusiones de precio.
- [ ] No comprar ni vender desde la tesorería para “sostener” el precio.

## 8. Métricas que sí importan

No midas solo el precio. Mide:

- descargas del instalador;
- demo abierta y demo completada;
- wallets que conectan y wallets que verifican saldo;
- usuarios que vuelven a Radar Pro;
- billeteras guardadas y actualizadas;
- incidencias de instalación;
- tiempo de respuesta del RPC;
- holders reales, no solo transacciones;
- retención a 7 y 30 días;
- consultas respondidas con datos.

Las cifras de alcance de X y las penalizaciones por enlaces son hipótesis que debes medir. No las presentes como hechos universales. Compara publicaciones equivalentes, en ventanas de tiempo parecidas, y conserva impresiones, clics, respuestas y fecha.

## 9. Riesgos y reglas de comunicación

- No prometas precio, rendimiento, liquidez, listados ni “auditoría” si no existen.
- No digas “inversión segura”, “sin riesgo” ni “100x”.
- No pidas nunca la frase semilla ni la clave privada.
- No envíes SOL a nadie para “verificar” una wallet.
- No publiques una mint desde una cuenta no oficial.
- Identifica como beta, futura o en diseño toda función que aún no esté operativa.
- Si hay un error, corrígelo en público y explica el impacto.
- Si el proyecto se dirige a la UE, revisa MiCA y las normas de promoción aplicables. [MiCA, artículos 4 y 7](https://eur-lex.europa.eu/eli/reg/2023/1114/oj).
- Si hay afiliados, muestra la divulgación junto al enlace: «MEME RADAR puede recibir una comisión si utilizas este enlace».

## 10. Plan de emergencia

| Situación | Acción |
| --- | --- |
| Se publica una mint falsa | Fijar un tuit con la mint correcta; actualizar la web; reportar la cuenta o el token |
| La web cae | Publicar la mint y un mensaje de estado; no pedir fondos por DM |
| El RPC falla | El acceso debe fallar cerrado; informar y reintentar; el modo básico sigue disponible |
| La wallet creadora se compromete | Mover fondos a la tesorería segura; publicar el incidente; no ocultar |
| Un usuario pierde fondos por una estafa | Guiar sin pedir claves; recopilar evidencia; reportar; no culpar a la víctima |
| Presión de precio | No prometer soporte; recordar que el mercado decide; seguir construyendo |

## 11. Lista final

- [ ] Mint confirmada y publicada.
- [ ] Firma de la transacción guardada.
- [ ] Web actualizada con `publish_mint.py`.
- [ ] X fijado con la mint.
- [ ] `RADAR_MINT` configurada en la app.
- [ ] Prueba de acceso con saldo suficiente e insuficiente.
- [ ] Tesorería y comisiones documentadas.
- [ ] Aviso legal y de riesgo visible.
- [ ] Soporte y moderación activos.
- [ ] Métricas de la primera semana preparadas.
