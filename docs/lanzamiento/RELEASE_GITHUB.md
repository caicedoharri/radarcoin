# Instaladores de RadarCoin en revisión

Actualización del 14 de diciembre de 2026. La web y el repositorio anuncian archivos diferentes. Consultar cada informe por su SHA-256. Los recuentos corresponden al momento de la revisión.

| Distribución | SHA-256 | Informe |
| --- | --- | --- |
| Web pública 1.2.1 | `ddbda3d7b097220b2f13747e9089f7fd19ef0c188bf4f6d77bf93b4378e61318` | [4/61](https://www.virustotal.com/gui/file/ddbda3d7b097220b2f13747e9089f7fd19ef0c188bf4f6d77bf93b4378e61318/detection) |
| Histórica 1.2.2 | `65f36254a34f6c36b51b07dd423e65b45f358c5a1900b9a794d607e8fe99db28` | Manifiesto de Git 251c2d6. Sin recuento actualizado en esta revisión. |
| Repositorio y paquete web local 1.2.3 | `0ad12e583aa07c42fd3e79b129644422c60ac84817a6b995b85500e93de09d06` | [1/68](https://www.virustotal.com/gui/file/0ad12e583aa07c42fd3e79b129644422c60ac84817a6b995b85500e93de09d06/detection) |
| Candidato de prueba | `cddfc317883e086dff6aaf797eefae39d1a5c1b6c450663a01fa4237af88df82` | [2/68](https://www.virustotal.com/gui/file/cddfc317883e086dff6aaf797eefae39d1a5c1b6c450663a01fa4237af88df82/detection) |

Microsoft y DeepInstinct marcaron el candidato. En la 1.2.3 aparece DeepInstinct. Defender local informó que no encontró amenazas en esos dos archivos. Ninguna de estas comprobaciones basta para certificar la seguridad. Los detalles de la revisión están en `release/RADARCOIN_Revision_Antivirus.txt` en la copia de trabajo.

## Demo web durante la revisión

Desde la raíz, `python sites/meme-radar/demo_only.py` genera `release/RADARCOIN_WEB_DEMO.zip` con las dos páginas, la demo y los recursos permitidos. El ZIP de distribución anterior y `dist` siguen incluyendo el instalador. Reservarlos para revisión. El script local no publica cambios.

Al desplegar la demo, comprobar las rutas públicas `/` y `/es/` y confirmar que `/downloads/RadarCoin.exe` ya no devuelve el instalador. Revisar la caché y los espejos de GitHub Releases por separado. Conservar los archivos originales, informes y huellas como evidencia.

## Revisión y siguiente versión

1. Revisar los informes con los [proveedores que detectan cada archivo](https://docs.virustotal.com/docs/false-positive-contacts). Microsoft ofrece el [canal para desarrolladores](https://www.microsoft.com/en-us/wdsi/filesubmission). Adjuntar solo la muestra del informe correspondiente si el titular autoriza el envío.
2. Verificar el origen de las dependencias y las acciones del instalador en un entorno limpio de pruebas, incluidos los avisos sobre certificados y DLL. Documentar la resolución o corregir el problema identificado.
3. Identificar el commit de compilación y alinear la versión de la app, el lanzador, el instalador y el manifiesto. Comprobar el binario final después de firmarlo si se dispone de certificado. Registrar la huella exacta y el tamaño en las notas de esa versión.
4. `prepare.py` bloquea las huellas en revisión antes de copiar archivos y comprueba la huella contra las notas. Actualizar la versión de destino al preparar una futura entrega. Conservar el bloqueo sobre archivos pendientes aunque se cambie el nombre.
5. Tras la revisión, actualizar el enlace de GitHub Releases en `dist/github.json` y comprobar el contenido de `downloads/windows.json`, las dos páginas y las descargas reales. Usar `node sites/meme-radar/check.mjs` para comprobar integridad y referencias. El resultado de integridad no sustituye al análisis de seguridad.

## Sobre el dominio .app

`.app` no es un problema: obliga a HTTPS (Cloudflare Pages lo emite), es un
TLD válido para software y `radarcoin.app` ya es canónico en la web
(`canonical`, `og:url`, `hreflang`). La confianza viene del HTTPS, el
SHA-256 publicado, la demo sin descarga y la release de GitHub, no del TLD.
Único detalle: la renovación de `.app` cuesta más que un `.com` (~15–20 $/año).
