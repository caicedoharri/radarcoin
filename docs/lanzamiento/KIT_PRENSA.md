# Kit de prensa y textos oficiales

Usa estos textos solo después de comprobar la mint y la web. No añadas enlaces de afiliado a la biografía ni al tuit fijado.

## 1. Descripciones

### Una línea

> MEME RADAR es una app de análisis informativo de Solana para Windows, con informes que conservan fuentes y hora de consulta.

### 50 palabras

> MEME RADAR analiza mints y billeteras públicas de Solana desde Windows. Genera informes con permisos, suministro, concentración y señales, guarda el historial y exporta JSON o CSV. La versión básica es gratuita. `$RADAR` está previsto para desbloquear Radar Pro y funciones avanzadas.

### 100 palabras

> MEME RADAR es una aplicación local para Windows que examina mints de Solana y consulta billeteras públicas. Cada informe muestra la fuente, la hora UTC y el estado de cada dato: verificado, parcial, no disponible, obsoleto o demo. El historial se guarda en SQLite y las exportaciones están disponibles en JSON y CSV. La app no ejecuta operaciones ni custodia fondos. La versión básica y el visor web son gratuitos. `$RADAR` es el token comunitario del proyecto y su utilidad prevista es abrir la beta de Radar Pro; las funciones aún en diseño se identifican como futuras.

### English, 50 words

> MEME RADAR is a Windows app for informational Solana analysis. It reads public mints and wallets, saves reports with sources and timestamps, and exports JSON or CSV. Basic access is free. `$RADAR` is planned to unlock Radar Pro and advanced features.

## 2. Biografías

### X, 160 caracteres

> App de análisis de Solana para Windows. Datos, fuentes y $RADAR. No es asesoramiento financiero. Beta de Radar Pro para holders.

### Web, pie de página

> MEME RADAR es una herramienta informativa de solo lectura. No ejecuta operaciones, no custodia fondos y no ofrece asesoramiento financiero.

### Pitch de 30 segundos

> MEME RADAR convierte una mint de Solana en un informe con permisos, suministro, concentración y señales. Cada dato lleva su fuente y su hora. La app es local, guarda el historial y exporta JSON o CSV. Ahora estamos preparando `$RADAR` para abrir Radar Pro a los holders y construir la comunidad alrededor del producto.

## 3. Hechos verificables

- Instalador `Meme-Radar-Setup-1.2.1-x64.exe`.
- Video de la app instalada `release/Meme-Radar-Demo-Windows.mp4`, de 18 segundos. El informe del video usa datos simulados identificados en el propio clip.
- Windows x64; incluye Python y usa WebView2.
- SHA-256: `71281f397fde0068487229fae3c72c7c38292377401635804f9b6f6b725ce8dc`.
- 144 pruebas automatizadas en la última ejecución local.
- La app funciona sin red para la demo.
- Las consultas reales dependen de un RPC de Solana.
- La app no firma transacciones ni mueve fondos.
- El acceso con `$RADAR` verifica la firma de una wallet y el saldo de la mint en el servidor.

No afirmes que la app es “auditada” ni que el token es “seguro”. No publiques métricas que no puedas respaldar.

## 4. Preguntas frecuentes para prensa

**¿Qué hace la app?**
Analiza una mint de Solana y consulta billeteras públicas. Genera un informe con fuentes, hora y estado de cada dato. Guarda el historial y permite exportar.

**¿Es una app de trading?**
No. Es de solo lectura. No ejecuta órdenes, no conecta tu wallet para operar y no custodia fondos.

**¿Qué es `$RADAR`?**
El token comunitario del proyecto en Solana. Su utilidad prevista es el acceso a Radar Pro y a la beta de funciones avanzadas. No es una promesa de rendimiento.

**¿Hay preventa?**
No. El plan es un lanzamiento público en Pump.fun.

**¿Cómo se comprueba el acceso?**
La wallet firma un mensaje. El servidor verifica la firma y consulta el saldo de la mint con el RPC. El navegador no decide el acceso.

**¿Dónde está la mint oficial?**
Se publica en la web y en la cuenta oficial después de confirmarla en cadena. Cualquier otra dirección debe considerarse sospechosa.

## 5. Activos

| Archivo | Uso |
| --- | --- |
| `assets/brand/hero.jpg` | Arte principal y portada |
| `assets/brand/logo-badge.png` | Avatar, ficha de Pump.fun y sello de la web |
| `assets/brand/logo.png` | Robot con fondo transparente para composiciones |
| `assets/brand/meme-radar-x-banner.png` | Banner de X |
| `sites/meme-radar/dist/assets/og.jpg` | Tarjeta social de la web |
| `app/static/meme-radar-logo.png` | Logo de la app |
| `sites/meme-radar/dist/assets/ventana.webp` | Captura de la app instalada |
| `assets/brand/kit-marca.zip` | Paquete descargable |

## 6. Contacto

Añade aquí un correo de soporte controlado por el proyecto antes de publicar. No uses un correo personal que no puedas mantener. No publiques un número de teléfono.
