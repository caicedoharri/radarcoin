# MEME RADAR para Windows

El instalador coloca la aplicación en el perfil de Windows y crea un acceso en el menú Inicio. Abre MEME RADAR, prueba **Ver informe demo** y usa el campo **Dirección mint** para consultar Solana con conexión a internet.

- Instalador `Meme-Radar-Setup-1.2.1-x64.exe`.
- Windows x64 con Microsoft Edge WebView2 Runtime. La aplicación lleva intérprete y dependencias de Python. [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/)
- Los datos se guardan en `%LOCALAPPDATA%\Meme Radar\Datos`. Los informes descargados aparecen en **Abrir exportaciones** dentro de la ventana. La desinstalación conserva el historial. Para configurar otra fuente RPC, guarda tu `.env` en esa carpeta.
- El logo cuadrado está en `app/static/meme-radar-logo.png` y el icono de Windows en `desktop/meme-radar.ico`.
- El instalador carece de firma Authenticode. Windows puede identificarlo como aplicación de editor desconocido.

## Compilación y verificación

Desde la raíz del proyecto, ejecuta `desktop/build.py` con Python. Indica el directorio de CPython 3.12 x64 en `--python-root`, los paquetes ya instalados del proyecto en `--site-packages`, el SDK Microsoft WebView2 en `--webview-sdk`, el compilador C# de .NET Framework en `--compiler` y la carpeta de entrega en `--output`. El SDK debe tener las bibliotecas Core y WinForms en la raíz y el cargador x64 en `runtimes/win-x64/native/`. La compilación empaqueta solo el código de la app, el runtime y sus dependencias. [Distribución de WebView2](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution#files-to-ship-with-your-app)

El control integral instala el ejecutable en un directorio aislado, abre la ventana WebView2, navega por la demo, prueba las descargas, vuelve a abrir el historial y desinstala la aplicación conservando SQLite. El verificador usa `requests` y `websockets` en el entorno de pruebas.

La versión 1.2.0 pasó el control integral de Windows x64. La demo y las exportaciones JSON y CSV funcionaron en la ventana instalada. El historial persistió al reabrir la aplicación y la base de datos se conservó tras desinstalar. La salida del verificador indica la carpeta que contiene las capturas reales.

```powershell
.\.venv\Scripts\python.exe .\desktop\verify.py .\release\Meme-Radar-Setup-1.2.0-x64.exe
```

## Identidad visual

El robot radar con aro verde identifica la web, la app y el icono del instalador. La imagen cuadrada para Pump.fun está en `release/Meme-Radar-PumpFun.png`.
