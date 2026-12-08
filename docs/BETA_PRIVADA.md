# Beta privada de MEME RADAR AI

El protocolo está preparado. Las sesiones con participantes quedan pendientes de ejecución.

## Alcance

Valida si una persona puede iniciar el MVP local, distinguir una demo de una consulta real, interpretar el informe y recuperar su evidencia. Realiza de 3 a 5 sesiones individuales de 25 minutos en Windows 11. Incluye al menos a una persona familiarizada con Solana y a una que aún no conozca el concepto de mint. Estos tamaños sirven para detectar dificultades de uso.

## Preparación

1. Identifica la versión o el commit que se probará. Inicia la aplicación en el equipo de prueba con el procedimiento del [README](../README.md) y confirma que la web abre en `127.0.0.1`.
2. Usa una copia local de prueba con una base SQLite independiente de cualquier historial personal. Mantén mercado y Ollama desactivados en la prueba base. Si se habilita mercado en una sesión adicional, registra qué autorización permite esa consulta.
3. Usa BONK como mint principal y USDG como reserva. Ambas se comprobaron en el [ensayo HTTP local](validacion/mainnet-2026-11-28/ensayo-local.json). Usa la principal en todas las sesiones comparables. Registra cualquier sustitución. Deja una consulta inválida y la demo listas como casos de control.
4. Organiza la participación por invitación privada y aceptación voluntaria. Asigna un código como `B01` y pide consentimiento para tomar notas anónimas. Si necesitas datos de contacto para coordinar una sesión, mantenlos separados del registro y bórralos al cerrar la beta. Usa solo mints públicas de prueba. La sesión se completa con la aplicación local y un navegador, sin conectar wallets, firmar mensajes ni realizar transacciones.

Texto de invitación para participantes autorizados.

> Estoy probando una herramienta local para interpretar datos de tokens de Solana. Busco personas que puedan dedicar 25 minutos a probar una demo, abrir un informe y contarme qué se entiende y qué causa dudas. La participación es voluntaria. La sesión se hace sin conectar una cartera y puedo registrar el feedback de forma anónima con tu consentimiento.

## Guion de sesión

Lee al inicio «Vamos a probar la aplicación. Piensa en voz alta si te resulta cómodo. Puedes detenerte cuando quieras». Entrega una tarea cada vez. Si la persona se atasca, pregunta «¿Qué intentarías ahora?». Registra la primera duda antes de orientar, la ayuda que diste y si la tarea se completó, falló o quedó bloqueada.

| Tarea | Evidencia de aceptación |
| --- | --- |
| Iniciar la app y abrir la página local | La página carga y se encuentra el formulario de consulta o el botón de demo sin guía adicional. |
| Abrir la demo y explicar qué clase de información contiene | La persona reconoce los datos ficticios en el informe y en el historial con ayuda de la interfaz. |
| Probar una entrada inválida, como `invalida` | Se muestra un error comprensible, se puede corregir la entrada y el historial no recibe un informe real de esa prueba. |
| Analizar una mint pública y explicar el resultado | Ante disponibilidad de RPC, la mint coincide con la entrada. La persona encuentra la fuente y hora UTC de una métrica, distingue un dato ausente de un cero, e interpreta la concentración como saldos de cuentas de token sobre el suministro total. |
| Buscar una señal o limitación | La persona puede localizar su evidencia, explicar qué falta por comprobar y evitar inferir que el token es seguro a partir del estado general. |
| Recuperar ambos informes y exportarlos | Se reabre cada informe cuando existe. JSON y CSV conservan mint, modo, proveedor, estado y UTC. Las marcas de real y demo coinciden con la vista. |

Si la RPC falla, registra UTC, tipo de fallo y resultado del reintento dentro de los límites del proveedor. Termina el flujo accesible con la demo y conserva la consulta real como bloqueada si sigue indisponible. Usa el [control técnico de 100 mints y contraste de 20](../QA_MANUAL.md) para la cobertura de datos.

## Registro por sesión

| Campo | Resultado |
| --- | --- |
| Código, fecha y hora UTC | |
| Versión, Windows, navegador y ancho aproximado | |
| Familiaridad con Solana | Ninguna / básica / habitual |
| Configuración de fuentes, sin credenciales | RPC por nombre del proveedor, mercado y Ollama habilitados o deshabilitados |
| Mint pública e IDs de los informes | |
| Resultado por tarea y minutos aproximados | Sin ayuda / con ayuda / falló / bloqueada |
| Evidencia o discrepancia | Pantalla, campo, valor esperado y observado, fecha UTC y pasos para reproducir |
| Frase anónima o sugerencia | |
| Impacto y seguimiento | Bloqueante / importante / menor. Acción y resultado de la repetición |

En el cierre, pide a la persona que responda estas preguntas.

- ¿Qué parte del informe te ayudó a entender la mint y cuál te costó interpretar?
- ¿Cómo distinguiste datos ficticios, reales y sin valor disponible?
- ¿Qué esperabas encontrar al abrir el historial o una exportación?

Mantén el historial SQLite y las exportaciones en el entorno local de prueba. Comparte con el equipo solo notas anonimizadas y extractos imprescindibles. Usa capturas recortadas con consentimiento y retira cualquier dato ajeno a la prueba. Elimina las capturas y copias de trabajo cuando se hayan verificado las incidencias pertinentes.

## Cierre de la beta

- Revisa los resultados por tarea. Da prioridad a los fallos que impidan iniciar, consultar, distinguir demo y real, interpretar una señal o recuperar la evidencia. Cualquier exposición de un secreto es bloqueante.
- Considera aprobada la beta cuando las 3 a 5 sesiones estén registradas, todas permitan reconocer el informe demo, al menos dos participantes completen sin ayuda el flujo real hasta exportar y no queden fallos bloqueantes abiertos. Repite los escenarios afectados después de corregirlos.
- Resume cuántas sesiones se realizaron, cuántas completaron cada tarea, qué fallos se corrigieron y qué dependencias o casos quedaron pendientes. Si una condición de cierre queda incumplida, registra el estado como pendiente junto a su causa.
