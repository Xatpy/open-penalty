# Open Penalty · Plan maestro de implementación

**Corte del proyecto 15/12/2026 · Versión 1 del plan · Presupuesto de desembolso 0 €**

Para continuar en otra herramienta, empezar por [INICIO_GEMINI.md](INICIO_GEMINI.md). El [backlog en CSV](BACKLOG.csv) convierte las fases en unidades de trabajo. Los [casos de aceptación](PRUEBAS.md) definen qué demostrar. Esta planificación propone el trabajo futuro. Los únicos resultados ya obtenidos son los descritos en el apartado 2.

## 1. Qué producto estamos construyendo

Open Penalty quiere ser el mayor archivo abierto de penaltis del fútbol mundial. Su primera especialidad es Primera División española. El producto tiene que permitir que un aficionado encuentre a un jugador, entienda de dónde sale una estadística y pueda inspeccionar los tiros. Un analista debe poder descargar exactamente la muestra que está viendo y repetir el cálculo sin una cuenta de pago.

**Mi recomendación para la próxima entrega es que un usuario pueda seguir los dos penaltis del Girona–Real Madrid de agosto de 2018 desde el partido hasta la ficha de cada ejecutor, ver quién defendía la portería si hay prueba suficiente, entender cómo se obtuvo ese dato y descargar la muestra autorizada.** Esa experiencia permite probar las piezas necesarias sin esperar a completar 25 temporadas.

### Compromisos que vienen de la visión del promotor

- Presupuesto de 0 € para adquisición, desarrollo operativo y servicio. Trabajar con los recursos existentes. Sin tarjeta, periodos de prueba, facturación posterior, renovaciones, paquetes de créditos, APIs de pago ni dependencia obligatoria de un modelo remoto. Si se agota un recurso gratuito, detener esa vía y mantener la versión local.
- Consulta y descarga públicas gratuitas. Diseñar el núcleo para reutilización amplia, incluida la profesional. Etiquetar las condiciones que correspondan a cada colección y separar lo que solo pueda investigarse internamente.
- Profundidad histórica en España primero. Mantener sin regresión las otras cuatro ligas ya integradas. Después, extender a fútbol femenino, selecciones, tandas, otros países y temporadas nuevas.
- Calidad por encima de volumen aparente. Desconocido es un resultado legítimo. Un campo inferido conserva su método aunque aparezca en mil gráficos.
- El vídeo sirve para conseguir evidencia y mejorar la cobertura del movimiento. El proyecto debe seguir funcionando aunque nunca consiga derechos para alojar retransmisiones.

### Decisiones de diseño recomendadas, revisables con evidencia

Python y SQLite para los procesos por lotes. Archivos pequeños de configuración revisables. Una aplicación estática al inicio, en español, accesible desde móvil, con datos generados desde una instantánea de publicación. Un servicio persistente se justifica cuando una función concreta lo necesite. El primer objetivo visual es explicar un lanzamiento, su resultado, su contexto y su incertidumbre. No entrenar modelos predictivos en el MVP.

### Medir el progreso

| Indicador | Cálculo | Decisión que informa |
|---|---|---|
| Cobertura de partidos | Partidos auditados con y sin penalti / calendario esperado | Detectar temporadas sesgadas |
| Cobertura de portero | Ejecuciones elegibles con portero identificado / elegibles, separada por método | Elegir la siguiente temporada |
| Archivo abierto completo | Intentos físicos válidos únicos redistribuibles con ambos protagonistas, resultado, lado de balón y acción principal del portero acreditados | Medir la visión de largo plazo |
| Profundidad por persona | Perfiles con ≥10 y ≥20 observaciones de la variable que se muestra | Evitar confundir número total de tiros con evidencia de dirección |
| Calidad de enlace | Aciertos / asignaciones evaluables en una muestra independiente, junto a abstenciones | Ajustar el algoritmo de portero |
| Coste de trabajo | Minutos de búsqueda, anotación y revisión por tiro aprovechable | Elegir entre más fuentes, mejores herramientas o automatización |
| Utilidad | Personas que encuentran lado, perspectiva, denominador y fuente en una tarea observada | Validar la navegación y los gráficos |

Publicar los indicadores por edición, categoría y procedencia, con fecha de corte. El archivo completo tiene hoy cero movimientos de portero almacenados. El objetivo de liderazgo mundial requerirá comparar definiciones y coberturas de archivos públicos antes de afirmarlo.

## 2. Estado real y punto de partida

Comprobado en el directorio de trabajo mediante consultas SQLite y ejecución de la suite. 14 pruebas correctas con caché, integridad correcta, cero errores de claves externas. Esta carpeta no tenía .git al preparar el traspaso. No suponer que existe remoto, historial, CI, despliegue o copia de seguridad. Las cifras siguientes son controles de la versión antigua. Una mejora documentada puede cambiarlas.

| Conjunto | Qué contiene | Precaución |
|---|---|---|
| penalties | 541 registros en 473 de 1.826 partidos de cinco ligas 2017/18. 393 goles, 111 paradas inferidas, 2 documentadas, 16 al marco y 19 fuera | 540 enlaces de incidente con Schoch. 504 porteros por alineación y evento, 1 de emergencia con evento y 36 por alineación |
| laliga | 2.392 registros de 2.048 partidos con incidencias de penalti, 9.500 partidos de 42 clubes, 25 campañas desde 2000/01 a 2024/25 | 1.941 goles incluyendo inferencias, 418 no convertidos incluyendo inferencias, 32 desconocidos, un pase. No son 2.392 tiros directos verificados |
| Intersección | LaLiga 2017/18 tiene 113 tiros de 100 partidos, 81 goles y 33 porteros | 106 porteros por alineación más evento y 7 solo por alineación. Única temporada española con portero en esta versión |
| all_records | 2.820 claves distintas, equivalentes a 2.392 + 541 − 113 | No sumar informes sin resolver su intersección |
| Identidades españolas | 588 grafías, 515 personas, 2.391 asignaciones. 113 Wyscout, 1.583 cruce de goleadores, 20 confirmaciones, 7 correcciones y 668 contextuales | 83 perfiles solo contextuales. Una disputa sin persona. El archivo de goles es del mismo autor |
| Cobertura de acciones | 113 de 2.392 registros españoles con zona del proveedor y portero. 0 con dirección del portero | Quedan 2.279 filas sin portero, entre ellas casos que podrían no ser tiros válidos. La perspectiva de la zona aún requiere contraste |
| Fuentes | 34 archivos registrados en sources, más reglas de identidad versionadas | Los originales y SQLite se regeneran. La mezcla de trabajo no tiene licencia uniforme aprobada |

**Riesgos observados.** En 2000/01–2002/03 faltan incidencias de cualquier clase en 837 partidos. En 2003/04 todos los candidatos registrados son goles. Un calendario completo no demuestra un censo de fallos. El CSV auxiliar de goleadores acaba en noviembre de 2024. Las temporadas 2025/26 y 2026/27 no están en la serie actual. No extrapolar un porcentaje histórico ni etiquetar el producto como actualizado al día.

### Mapa para orientarse en el código existente

| Ruta | Función actual | Cambio futuro más importante |
|---|---|---|
| [pipeline/__main__.py](../pipeline/__main__.py) | Construcción temporal, comprobación y reemplazo de SQLite | Separar candidato, validación, informe de diferencias y promoción |
| [pipeline/sources.py](../pipeline/sources.py) | Descargas fijadas por hash y lectura incremental de ZIP | Manifiestos por origen, reintentos y política de uso |
| [pipeline/reconcile.py](../pipeline/reconcile.py) | Dos fuentes de liga, minutos, expulsiones, porteros y correcciones | Extraer el motor temporal sin romper el piloto |
| [pipeline/history.py](../pipeline/history.py) | 25 ediciones, calendarios, balance de goles, cruce con el piloto | Eliminar dependencias de años y cantidades fijas tras proteger la regresión |
| [pipeline/identities.py](../pipeline/identities.py) | Reglas de nombre por club y campaña, decisiones y evidencia | Compartir personas entre lanzador, portero y otras competiciones |
| [pipeline/schema.sql](../pipeline/schema.sql) | Tablas físicas y vistas de consulta | Introducir el modelo común en paralelo y comparar antes de sustituir |
| [pipeline/report.py](../pipeline/report.py) | Salida tabular y CSV | Añadir informes de candidatos, trazabilidad y publicación |
| [config/history](../config/history/) | Manifiesto español, personas, alias y decisiones | Conservar todos los OP existentes y añadir equivalencias, nunca regenerar por posición |
| [tests](../tests/) | Reglas unitarias e integración con datos reales | Añadir fixtures mínimas sin red y pruebas del recorrido de usuario |

Leer también [requisitos](../REQUISITOS.md), [piloto](../PILOTO.md), [histórico](../LALIGA.md), [identidades](../IDENTIDADES.md), [adquisición](../FASE-0.md), [vídeos](../VIDEOS.md) e [investigación](../INVESTIGACION.md). Estos documentos registran distintas etapas. Por ejemplo, la prioridad de las tandas de 2018 del README inicial se mantiene como prueba específica posterior. El siguiente trabajo español es el portero histórico.

## 3. Orden recomendado de ejecución

| Entrega | Resultado demostrable | Requisitos | Trabajo que puede avanzar si falta una fuente |
|---|---|---|---|
| E0 · Base reproducible | Reconstrucción verificable, catálogo de permisos y comparador | Transversal | Fixtures propias y pruebas |
| E1 · Porteros españoles | Resolver los 113 existentes sin mirar la respuesta y ensayar 2018/19 | F02, F05 | Investigar fuentes y construir cronología con fixtures |
| E2 · Modelo común | Personas, evidencias, ocasiones, tiros y reglas coherentes con las vistas anteriores | F01–F06 | Revisar las 32 incógnitas y normalizar clubes |
| E3 · Explorador local | Buscar, navegar, filtrar, explicar y descargar localmente una muestra | F01–F06 | Diseñar con datos sintéticos separados de la base |
| E4 · Tandas y corrección | Cronología de tanda y flujo de aportación moderada | F04, F07 | Probar casos simulados sin imágenes |
| E5 · Primera versión abierta | Web y descarga reproducibles del subconjunto permitido, con reversión | Todos los P0 | Preparar un paquete local listo para publicar |
| E6 · Continuidad | Más campañas, Segunda si se decide, fútbol femenino y otras ligas | F08 | Importar solo las competiciones ya revisadas |
| E7 · Movimiento del portero | Anotación humana trazable y comparación con el balón | F05, F09 | Ensayo pequeño con material autorizado |
| E8 · Escalado opcional | API, Parquet, asistencia de vídeo y evaluación estadística | F08, F10 | Continuar con exportación estática y revisión humana |

E1 requiere únicamente el mínimo de E0 y una representación provisional de evidencias. No demorar el primer portero hasta acabar una migración global. E3 se puede demostrar localmente antes de E4. Para cumplir toda la especificación inicial de publicación P0, incluir E4. Si se decide publicar antes, denominarlo vista previa de liga, declarar lo pendiente y no presentar el MVP completo como terminado.

### Primera secuencia de trabajo, sesión por sesión

1. **Orientación y auditoría.** Ejecutar las comprobaciones del documento de inicio. Crear un informe con sistema, versión de Python/SQLite, fuentes presentes, SHA-256, recuentos, pruebas omitidas y síntomas reales. No tocar los datos en esta sesión hasta tener un punto de comparación.
2. **Prueba mínima sin red.** Preparar una liga ficticia pequeña con dos porteros, una sustitución y cuatro lanzamientos. Probar cronología antes, después y dentro del minuto ambiguo. Demostrar un fallo deliberado y su recuperación. Trabajar en una carpeta temporal.
3. **Prueba con datos reales ya disponibles.** Leer alineaciones y eventos de partido de 2017/18. Generar candidaturas sin leer el portero de salida. Contrastar con la vista existente después de congelar el resultado. Revisar los tres suplentes y los siete casos sin evento posterior.
4. **Auditoría de 2018/19.** Tomar una muestra de 20 partidos de los 112 con penaltis. Medir cobertura y derechos por fuente. Documentar resultado y alternativas. No iniciar extracción de toda la temporada antes de comprobar que sirve para la pregunta.
5. **Primer corte histórico.** Producir un CSV de resoluciones españolas con fuente y un CSV de abstenciones con causa. Mostrar una ficha del Girona–Real Madrid de 2018. Debe funcionar aun si ambos porteros quedan pendientes.
6. **Decisión de expansión.** Si la fuente permite el uso pretendido y la calidad es suficiente, procesar los 112 partidos completos. Si falla, conservar un informe de límites, buscar otra fuente y avanzar con perfiles, revisión y exportación limitada.

## 4. E0 · Hacer que la base se pueda auditar

### 4.1 Copia, entorno y control de cambios

- Inventariar el árbol y leer las instrucciones locales. Si no existe Git, ofrecer un repositorio local como opción o trabajar sobre copia fechada. No subir nada a un remoto sin instrucción. Mantener fuentes sin redistribución, vídeos, contactos y secretos fuera del código y de los paquetes públicos.
- Preservar el directorio original. Guardar una copia de la base y los informes relevantes antes de reconstruir. Con una base en uso, utilizar una copia coherente de SQLite. La CLI actual reemplaza el fichero final si la construcción termina bien.
- Fijar Python 3.11 o superior, disponibilidad de zoneinfo y SQLite. Documentar plataformas probadas. Mantener la ruta sin paquetes de pago. Si se introduce una dependencia, justificarla, fijar versión y licencia, y tener una alternativa local documentada.
- Generar un manifiesto de ejecución con versión del código o huella del árbol, hashes de datos y configuración, versión del esquema, sistema, conteos y decisiones aplicadas. Mantener las marcas horarias fuera de las huellas deterministas.
- Añadir comandos nuevos solo con pruebas y ayuda de uso. Propuestas de nombre: doctor, build-candidate, diff, validate, publish-local. Hoy no existen. Conservar los comandos históricos hasta documentar y probar una migración.

### 4.2 Calidad del proceso

- Dividir las etapas en adquisición, validación de fichero, normalización por fuente, conciliación, decisiones, estadísticas y exportación. Cada etapa devuelve conteos de entrada, salida, conflictos, descartes por motivo y errores con referencia al registro.
- Una descarga dañada, licencia pendiente de una fuente nueva, cambio de columnas, clave externa rota o explosión de duplicados no deben destruir la última versión utilizable. Distinguir fallos que impiden construir el núcleo de los que solo bloquean una colección opcional o su publicación.
- Para un mismo conjunto de entradas, orden estable por ID y serialización fija. Comparar contenido lógico ordenado y hashes por tabla. La igualdad binaria del fichero SQLite no tiene por qué mantenerse al cambiar la versión del motor.
- Para incorporar datos nuevos, generar un informe de altas, bajas, fusiones, desdoblamientos, cambios de resultado, pérdida de evidencia y variaciones de cobertura. Ninguna baja o reasignación silenciosa. Los controles de 2017/18 deben seguir existiendo como pruebas sobre un corte congelado.
- Añadir una prueba de integración con historial completo y cinco ligas juntos. Las pruebas actuales cubren partes por separado. Comprobar 2.820 claves únicas en el corte, que ninguna vista multiplique filas al añadir evidencias y que los CSV correspondan a la misma construcción.

### 4.3 Registro de derechos y coste

Crear una ficha por versión en un directorio dedicado, fuera del nivel donde la CLI interpreta cada JSON como competición. Campos mínimos: titular, URL, versión, fecha de consulta, huella de condiciones, alcance por archivo y campo, acceso gratuito, atribución, modificaciones, compartir igual, permiso para descargar, guardar, analizar, mostrar agregados, mostrar filas, reexportar, uso comercial, vídeo, entrenamiento, caducidad, responsable y conclusión.

Cada operación se evalúa por separado como permitida, denegada o pendiente. La publicación exige permiso para el uso concreto de todas las evidencias indispensables. Excluir registros o campos restringidos antes de calcular porcentajes y antes de generar búsquedas, rutas o cachés. Una normalización de nombre o cambio de formato no borra el origen. Preparar un escenario de retirada y volver a construir la muestra pública únicamente con evidencias válidas.

Las decisiones jurídicas del estudio previo son hipótesis operativas que deben revisarse con las condiciones vigentes al incorporar o publicar. El plan no concede permisos. No hacer depender el proyecto de contratar asesoría. Si no se puede resolver una duda gratuitamente, mantener esa colección fuera de la publicación y seguir con el resto.

## 5. E1 · Porteros históricos de LaLiga

### 5.1 Qué pregunta resolver

Para cada ejecución, identificar a la persona que actuaba de guardameta del equipo defensor en el instante del golpeo. La persona inscrita como portero, el titular, el último jugador que tocó el balón y quien figura en una estadística final pueden ser distintos. Registrar por separado cinco variables: identidad, rol efectivo, método de identificación, acción observada y desenlace. La primera iteración se ocupa de identidad y rol.

### 5.2 Selección de temporadas

1. **Control 2017/18.** 380 partidos, 100 con tiros, 113 ejecuciones, 33 guardametas históricos del piloto. Usar como referencia de regresión. Las etiquetas derivadas de la misma fuente no son un patrón independiente de verdad.
2. **Prueba 2018/19.** 130 registros en 112 partidos contiguos al piloto, sin guardametas en la serie actual. Medir el beneficio de reutilizar las equivalencias de clubes y jugadores. El objetivo es tener una decisión para cada registro, incluida la abstención.
3. **Prueba reciente 2024/25.** 130 registros en 113 partidos. Comparar accesibilidad de actas, composición de datos y tiempo de revisión. No confiar en el CSV de goleadores para toda la campaña.
4. **Escalado.** 2023/24 hacia 2019/20, después 2016/17 hacia 2009/10, después 2008/09 hacia 2000/01. Reordenar según permisos y ganancia por jornada. Reservar un lote especial para los años con cobertura incompleta.
5. **Actualidad.** Abrir una vía separada para 2025/26 y lo ya jugado de 2026/27. El manifiesto de 25 temporadas y su prueba exacta no deben modificarse a ciegas. Fechar cada corte y distinguir temporada cerrada de temporada en curso.

### 5.3 Investigación de fuentes con salida binaria por uso

| Orden | Candidato | Prueba concreta | Qué hacer si falla |
|---|---|---|---|
| 1 | ZIP de partidos, jugadores y eventos del piloto | Verificar oncenas, banquillos, sustituciones, rol, expulsión y segundos en 2017/18 | Registrar qué queda sin enlace y por qué |
| 2 | Incidencias de Schoch ya descargadas | Por año contar partidos con sustituciones completas, parciales, tarjetas y datos de rol | No dar por supuesto el once inicial. La carpeta formations de la revisión fijada solo contiene ficheros de Premier 2017/18 y 2019/20 |
| 3 | Archivos abiertos de alineaciones de investigación | Buscar por liga, temporada y campo en repositorios académicos y de datos. Leer licencia de la tabla y del origen. Probar 20 partidos | Rechazar si solo hay minutos acumulados, datos sintéticos, licencia insuficiente o condiciones de pago |
| 4 | Actas de federación, fichas oficiales de competición y clubes | Comprobar si existen actas de esa temporada, cómo se identifica portero, cambios y revisiones. Evaluar términos de consulta y reutilización | Usar solo para el alcance permitido. No presuponer autorización de descarga sistemática |
| 5 | Crónicas contemporáneas y archivos audiovisuales autorizados | Resolver conflictos de minuto, suplencias, penaltis repetidos, expulsiones y cambios de rol. Guardar enlaces y referencia temporal | Si el texto no identifica al guardameta, dejar sin resolver |
| 6 | Colaboración de autores, clubes o federaciones | Preparar solicitud de uso gratuito por campos y licencia de redistribución, con modelo de VIDEOS.md | No enviar en nombre del promotor sin autorización. Mantener el producto útil sin respuesta |

**Diseño de muestra propuesto.** Congelar los candidatos antes de buscar. Intentar cinco partidos con más de una incidencia, cinco con incidencias sin gol, cinco con descuento, sustituciones o expulsiones y cinco ordinarios. Selección sin reemplazo, por fecha y clave estable dentro de cada grupo, con desempate determinista. Si un estrato se queda corto, anotarlo y completar con partidos ordinarios. Incluir Girona–Real Madrid del 26/08/2018, con Sergio Ramos en 39 y Benzema en 52. Registrar todos los tiros de los partidos elegidos. La muestra sirve para detectar problemas, no para estimar la prevalencia en la liga.

Por fuente producir una tabla de 20 filas con URL o referencia, fixture, licencia por uso, titular inicial conocido, cambios observados, expulsiones, si hay rol explícito, reloj y precisión, portero al tiro, confianza cualitativa, contradicciones, fecha y minutos trabajados. No dejar en blanco las búsquedas infructuosas. Una matriz vacía también informa sobre viabilidad.

### 5.4 Contrato de entrada y persistencia

| Objeto propuesto | Datos necesarios | Invariante |
|---|---|---|
| Referencia de partido | Competición, temporada, fase, fecha original y local, equipos, resultado, ID de fuente | Cambios de fecha o campo neutral se resuelven explícitamente |
| Participación | Persona o etiqueta original, equipo, titular/suplente, rol inicial, fuente y revisión | Una convocatoria no acredita tiempo de juego |
| Cambio | Entra, sale, periodo, minuto original, añadido, segundos si existen, orden fiable, causa | No aplicar dos veces el mismo evento. Conservar cambios simultáneos como grupo |
| Disciplina | Tipo, destinatario, estaba en campo, periodo y orden | Tarjeta a un suplente o entrenador no altera el once activo |
| Intervalo de rol | Persona, equipo, rol, inicio inclusivo, fin exclusivo, incertidumbre en ambos extremos | Si dos personas son posibles, no forzar unicidad factual |
| Evidencia de guardameta | Clave de ejecución, candidato, clase de evidencia, evento relacionado, fuente, razonamiento | Diferenciar candidato de selección final |
| Resolución | Persona o vacío, estado, versión de método, decisiones y referencias de respaldo | Una resolución vigente por intento y versión, historial inmutable |

Estados propuestos: corroborado por observación directa, corroborado documentalmente, inferido por intervalos completos, candidato ambiguo, conflicto, fuente insuficiente, excluido. Conservar las etiquetas originales de la versión 1. No convertir una puntuación heurística en probabilidad. El permiso de publicación es una dimensión distinta de la certeza.

### 5.5 Algoritmo, en orden de aplicación

1. Resolver el partido mediante identificadores específicos cuando existan. En otro caso usar competición, edición, fase, equipos normalizados, fecha y resultado de control. Si hay una sola coincidencia aproximada por fecha, examinar zona horaria o aplazamiento antes de aceptarla. Si hay dos candidatas, detener la asociación del partido.
2. Determinar equipo atacante en esa ejecución y el rival efectivo. Comprobar que ambos participan. En tanda conservar turno global y turno por equipo. La primera fase trata liga regular.
3. Leer fichas de jugadores de forma independiente del perfil del lanzador. Resolver equivalencias por proveedor, club y campaña. Si una persona aparece como lanzador y portero, reutilizar la identidad acreditada sin cambiar el rol de otros eventos.
4. Construir un reloj estructurado con periodo, minuto base, añadido, segundo opcional, orden de fuente y precisión. 45+3 pertenece al primer tiempo y precede al inicio del segundo. 90+4 precede a la prórroga. En una tabla que solo da 46, conservar la posible ambigüedad. No equiparar automáticamente minuto mostrado y segundos desde el comienzo.
5. Validar la plantilla. Ante diez titulares, dos porteros nominales o faltas de rol, conservar el defecto. Solo construir una hipótesis firme si se sabe quién empezó ejerciendo el rol. Mantener aparte el portero habitual y el portero de emergencia.
6. Aplicar cambios inequívocamente anteriores. El portero que sale deja de estar activo. El entrante puede ser otro portero o un jugador de campo. Una roja o segunda amarilla a un participante activo lo retira desde la sanción efectiva. Si el portero provoca el penalti y es sustituido antes del tiro, no asumir que lo afrontó.
7. Si el reloj no permite ordenar un cambio respecto al tiro, evaluar el estado anterior y posterior. Si ambos producen el mismo guardameta, aceptar la convergencia. Si difieren, dejar ambos candidatos. Buscar orden explícito o evidencia individual en otra fuente. No decidir por el orden arbitrario del CSV.
8. Para eventos Wyscout, usar la heurística actual del evento defensivo inmediato del rival en el mismo partido y periodo, a 0–5 segundos, como pista. Registrar distancia temporal, evento y persona. No ampliar la ventana para conseguir más coincidencias sin medir falsos enlaces. No convertir una intervención posterior a un gol en parada.
9. Si la alineación y la evidencia puntual discrepan, abrir conflicto. Una persona de campo elegible puede haber cambiado de rol. Exigir fuente que lo explique. Un partido sin incidencias completas requiere verificación adicional incluso si no aparece ningún cambio de portero.
10. Guardar todas las candidaturas, la decisión y el motivo de abstención. No sobrescribir una decisión manual aceptada con un recálculo. Si cambian las entradas de las que dependía, marcarla para revalidación conservando el historial.

**Ejemplo de salida esperada, sin inventar una resolución.** Para es:2018/19:362:2 y es:2018/19:362:3, dos tiros del Real Madrid en Girona. Evaluar por separado 39 y 52. Si solo hay un nombre inicial conocido y falta el registro de sustituciones, mostrar «titular conocido, participación al tiro pendiente». Si se confirma el once y la continuidad en ambos periodos, dos resoluciones pueden apuntar a la misma persona con evidencia compartida. No duplicar el partido.

### 5.6 Evaluación y criterio para ampliar

- Guardar un lote de control antes de ajustar el algoritmo. Separar por partido y procedencia, incluyendo los casos difíciles. Para medir el acierto externo, la referencia debe venir de una revisión que no utilice la salida del algoritmo.
- Medir por separado número elegible, asignado, corroborado, ambiguo, conflicto, desconocido y error confirmado. Informar el tamaño de la muestra evaluable, el porcentaje de cobertura, el acierto evaluable y los casos sin referencia. Publicar también el error por cambios y expulsiones.
- Comparar con dos reglas simples: portero titular y titular más sustituciones. La solución elegida debe reducir asignaciones erróneas sin esconder pérdida de cobertura. Para 2017/18 investigar cada diferencia frente al piloto. Si el piloto estaba equivocado, añadir una decisión documentada y una prueba.
- Para 2018/19 proponer una primera puerta de calidad de 20 partidos revisados, cero atribuciones incorrectas conocidas sin corregir, toda identificación con evidencia, todas las dudas visibles y ninguna afirmación de precisión poblacional. Si la fuente se limita al uso privado, no propagar sus campos a la versión abierta.
- Salidas previstas: informe por partido, evaluación por método, catálogo de porteros, registros sin resolver, distribución por temporada y enlaces persona–intento. Los informes pueden generarse sin usuario registrado, cuenta externa ni servidor.

## 6. E2 · Modelo común, migración y saneamiento

### 6.1 Separar lo que dijo una fuente de lo que se publica

Modelo propuesto, todavía sin implementar. Conservar SQLite inicialmente. El fichero de trabajo se puede reconstruir. Las decisiones humanas y asignaciones estables deben vivir en entradas versionadas externas a ese fichero.

| Tabla lógica | Clave y campos | Restricción o consulta principal |
|---|---|---|
| source, source_version, artifact | ID de origen, versión, archivo, huellas, reglas por uso | Nunca confundir una versión histórica y otra nueva |
| competition, edition, stage | IDs independientes del proveedor, categoría, modalidad, ámbito, calendario | No mezclar Primera masculina, Liga F, categorías inferiores, selecciones o amistosos |
| team, team_alias | Club o selección, forma histórica, fuente, vigencia | No fusionar por parecido ni confundir filial y primer equipo |
| fixture, fixture_source | ID interno persistente, edición, equipos, fecha, precisión, marcadores por fase, estado | Varias fuentes por partido. Un partido sin acciones no se elimina |
| person, person_source, alias | Mantener OP existentes, IDs externos, alcance de reglas y revisión | Personas distintas pueden tener el mismo nombre visible |
| participation, role_interval | Equipo, persona, rol y tiempo | Una persona puede tener varios roles sucesivos |
| award, execution | Ocasión, ejecuciones ordenadas, contexto, validez, tipo y desenlace | Cero o varias ejecuciones físicas por ocasión. A lo sumo una computable en la regla que aplique |
| shootout, turn | Equipo inicial si conocido, orden, turno, tanteo anterior, ejecución opcional | No crear un tiro físico por un turno administrativo |
| source_record, observation | ID original, ruta en el archivo, campo, valor original y normalizado, unidad, método | Múltiples observaciones incompatibles preservadas |
| decision, decision_evidence | Valor elegido, estado, revisión, motivo, evidencia y decisión anterior | Una selección activa por campo, edición de datos y objeto |
| review_item | Objeto, severidad, motivo, responsable opcional, estado y resolución | Reabrir al cambiar el fundamento, evitar duplicar tickets en cada carga |
| media_reference, annotation | Autor, enlace, permisos, perspectiva, tiempo, anotador seudónimo, observaciones | Los medios permanecen fuera del paquete de datos por defecto |
| release, release_entry | Versión, esquema, huellas, colecciones, créditos, filtros y fecha de corte | Reconstruir cada fila y agregado publicados |

Indexar edición–fecha, equipo–temporada, participante–rol, ocasión–ordinal, estado de revisión, referencia de fuente y clave de versión. Medir los planes de consulta sobre los filtros usados antes de añadir más índices. Evitar convertir cada campo de consulta en JSON. Reservar la estructura flexible para evidencias originales y atributos verdaderamente variables.

### 6.2 Migración por pasos que preserve el trabajo hecho

1. Congelar el corte actual y las 2.820 claves, más las resoluciones por persona y los resultados. Exportar una captura de solo lectura con huella por tabla. No introducir datos reales en fixtures de distribución dudosa.
2. Crear un registro persistente de equivalencias. Las claves wy: de Wyscout y es: basadas en índices de fichero son referencias antiguas. Mantenerlas consultables. El ID duradero nuevo se asigna una vez y se conserva fuera de la instantánea. Reordenar un JSON no puede cambiar la URL de un lanzamiento.
3. Importar clubes y ediciones. Resolver alias a nivel de fuente. Cargar el calendario de 9.500 partidos de España y añadir los partidos no españoles del piloto. Comprobar 10.946 partidos únicos para este corte si se verifica la equivalencia de los 380 de España. No darlo por bueno solo por la suma.
4. Importar personas. No renumerar OP00001 y siguientes. Separar referencias externas por proveedor. Evitar que el rol de portero cree un duplicado de un lanzador. Un nombre único en una tabla no basta para fusionar en otra.
5. Cargar evidencias crudas y enlaces antiguos antes de las selecciones. Migrar los 113 comunes con las dos fuentes y una ejecución candidata. Una incidencia dudosa conserva el registro aunque falte la prueba de que hubo ejecución. No convertir todas las filas antiguas a válidas por defecto.
6. Construir las nuevas vistas en paralelo. Comparar por clave, no solo por conteo. Exigir un informe para valor cambiado, vacío nuevo, referencia perdida, duplicado o modificación de perspectiva.
7. Reproducir laliga, penalties, all_records y los informes históricos mediante vistas compatibles. Nuevos campos y cambios de semántica van a una versión nueva. Documentar la correspondencia de columnas. Mantener la lectura anterior durante la transición.
8. Ejecutar doble construcción y prueba de retorno a la instantánea anterior. Solo retirar estructuras anteriores cuando las consultas, exportaciones y documentación ya no las utilicen. Conservar las decisiones y las referencias históricas.

### 6.3 Orden de revisión humana

- Primero los conflictos que alteran personas, validez o goles. Después ambigüedades temporales, laterales, detalles visuales y enriquecimiento narrativo.
- Revisar el caso de Contra y el Real Sociedad–Alavés del 18/03/2001. Reconstruir la secuencia completa: una mención a autogol tampoco demuestra por sí sola que nunca hubiera un lanzamiento previo. Mantener la disputa hasta disponer de evidencia.
- Reabrir las 32 incógnitas de desenlace, cruzándolas con los 28 casos de identidad documentada. Una crónica usada para el nombre puede contener además el resultado. Registrar otra decisión específica si la evidencia lo respalda. Las colas se solapan: 24 resultados desconocidos son también atribuciones contextuales.
- Revisar las 668 atribuciones contextuales comenzando por los 83 perfiles sin otro respaldo. Ordenar por homónimo, posible cambio de jugador, efecto sobre la muestra y disponibilidad de nueva prueba. No copiar una corrección de un encuentro al resto de su alias.
- Estudiar las 42 diferencias de reloj y 36 porteros de alineación de las cinco ligas. Los 78 avisos corresponden a 71 tiros. No añadirlos a los 32 casos españoles como si fueran personas o intentos disjuntos.
- Buscar fallos ausentes en 2003/04 y encuentros sin eventos de 2000/01–2002/03. Auditar una muestra aleatoria reproducible de encuentros negativos por año más todos los que otra fuente marque como positivos. Documentar por separado falsos negativos y ausencia de archivo.
- Auditar repeticiones. Ejemplo: Osasuna–Valencia del 21/04/2021, Roberto Torres en 65 y 67. Mantener ambas entradas físicas hasta verificar si corresponden a la misma ocasión y cuál cuenta. No resolver por proximidad temporal. Revisar también el pase Messi–Suárez de 2016 y los goles de rechace.

## 7. E3 · Explorador local y producto

### 7.1 Arquitectura inicial

Partir de la instantánea de trabajo, proyectar únicamente los campos autorizados para el entorno elegido y construir archivos de lectura. La web consume esos archivos. Evitar cargar players.json, vídeos, originales o la base privada en el navegador. Mantener directorios de salida separados para demo local y distribución pública. Si la demo local contiene información no redistribuible, servirla solo en el equipo de trabajo.

Para el primer corte recomiendo HTML semántico, CSS y módulos JavaScript estáticos, o la alternativa que el equipo tenga ya instalada si satisface los mismos requisitos. No crear un backend para ejecutar consultas que caben en el navegador. No añadir telemetría ni dependencias comerciales. Los nombres de rutas son propuestas, adaptables al alojamiento gratuito.

- La compilación genera un manifiesto, índice mínimo de personas, índice de equipos, metadatos de ediciones y archivos de eventos particionados por edición. Los perfiles cargan solo las particiones en las que aparecen.
- Si hace falta evitar dependencias de reescritura de URLs en un servidor, elegir navegación por fragmentos o generar directorios con index.html. Probar apertura de enlaces directos y navegación atrás/adelante.
- Un solo contrato de filtros y una implementación semántica de referencia. Usar muestras de prueba compartidas para validar el motor Python y el navegador. Todos los componentes se basan en el mismo conjunto de IDs filtrados.
- Vincular cachés a versión y huella. Ante un archivo ausente o corrupto, mostrar reintento y versión. No mezclar un índice nuevo con una partición vieja.
- Proponer un presupuesto inicial de 500 KB comprimidos para la primera pantalla sin medios, medirlo y revisarlo con una conexión móvil simulada. Carga objetivo p75 inferior a 2,5 s en condiciones publicadas. Una medición de laboratorio no es un percentil de usuarios reales.

### 7.2 Pantallas y criterios de aceptación

| Pantalla propuesta | Contenido en orden de lectura | Acción y comprobación |
|---|---|---|
| Inicio | Buscador protagonista, alcance de la versión, ejemplos reales, últimos cambios y enlace a datos | Escribir un nombre sin tildes, resolver homónimos con equipo y años. Nunca afirmar «todos los penaltis» sin indicar cobertura |
| Explorador | Filtros, total, elegibles, desconocidos, portería o barras, listado, descarga | Cambiar edición y resultado actualiza muestra, título, URL y CSV. Limpiar un único filtro y volver al conjunto anterior |
| Persona | Nombre, equipos y periodo cubierto, pestañas de roles disponibles, cifras con n, mapa, historial y evidencias | Elegir una campaña, consultar solo tiros con zona, distinguirlos del total histórico |
| Portero | Tiros afrontados, método de identificación, paradas por método, fuera, marco, lado recibido y movimiento por separado | Si no hay observaciones del movimiento mostrar cobertura 0/N y explicación. No dibujar barras que sugieran que siempre se queda en el centro |
| Duelo | Rivales, cara a cara real, distribuciones individuales y contextos | Si nunca coincidieron en la muestra, decir «sin enfrentamientos registrados». Las dos distribuciones individuales no generan un duelo hipotético |
| Partido | Fecha, competición, equipos, resultado, línea temporal, lanzamientos, repeticiones y tanda separada | La selección de un intento abre su detalle y la navegación mantiene el origen |
| Intento | Protagonistas, reloj, resultado oficial y estado, gráfico con perspectiva, referencias, revisión | Poder rastrear por qué se eligió un portero o lado. Enlace de corrección con ID y versión |
| Club y temporada | Partidos esperados y revisados, penaltis a favor y en contra, jugadores, lagunas | La suma de los tiros a favor coincide con el conjunto filtrado. No duplicar al sumar a favor y en contra |
| Datos y metodología | Descargas, licencia por archivo, huellas, columnas, cambios, limitaciones y correcciones | Obtener la muestra y el diccionario sin registro. Ver con claridad qué campos no se ofrecen |
| Revisión interna | Cola filtrable, evidencias en paralelo, decisión, causa y cambios previos | Separada del sitio público. El paquete público no incluye contactos, notas internas o materiales sin permiso |

### 7.3 Ejemplo de interfaz y navegación

Ejemplo ilustrativo sobre la cobertura española del corte privado. Sustituir cada cifra por el resultado de la versión visible.

    OPEN PENALTY        Explorar     Jugadores     Datos     Metodología
    [ Buscar jugador, portero, club o partido                         ]

    LaLiga · 2000/01 a 2024/25       [Temporada] [Resultado] [Filtros]
    2.392 registros                  113 con zona del proveedor

    Colocación del balón             Perspectiva pendiente de validar
    [ Ver zonas reportadas ]         [ Cómo se han obtenido ]
    [ Historial ] [ Solo con zona ]  [ Descargar muestra autorizada ]

    Fecha     Partido     Lanzador     Portero     Resultado     Evidencia

Priorizar legibilidad, tipografía con cifras tabulares, fondos de buen contraste, un color principal y símbolos con texto. Reservar la portería para preguntas espaciales. No usar escudos, retratos, banderas o imágenes sin revisar sus permisos. Las estadísticas del usuario deben entenderse también en blanco y negro y sin gráficos.

### 7.4 Contrato de filtros

- Campos mínimos: versión, colección, competición, temporada, rango de fecha, club, rol del club, ejecutor, portero, contexto, validez, resultado, calidad, pie, lado, altura, técnica y perspectiva. Conservar desconocido como opción consultable.
- Unión dentro de un filtro multiselección e intersección entre filtros. Aplicar primero conjunto autorizado, después ámbito y validez, después filtros del usuario. Definir explícitamente cuándo se ocultan los desconocidos y el efecto sobre los denominadores.
- La perspectiva cambia la representación, no la identidad del evento. Al seleccionar una celda registrar el lado canónico elegido y mantener el mismo conjunto al girar la vista. Mostrar la etiqueta de lado en la nueva perspectiva.
- Orden estable por fecha, partido, periodo, tiempo, orden de ejecución e ID. Los eventos sin tiempo exacto conservan su precisión. No ordenar minutos como texto. Descargar todas las páginas filtradas.
- Estados a diseñar: inicial, cargando, fallo parcial, versión retirada, filtro inválido, sin coincidencias, edición aún no revisada, campo sin cobertura, muestra mínima, conflicto, conexión interrumpida y corrección pendiente. Indicar la acción de recuperación.
- Navegación móvil desde 360 px, foco visible, teclado completo, controles con nombre, gráficos acompañados por una tabla, sin depender de hover ni de rojo/verde. Respetar reducción de movimiento. Pruebas a 360, 390, 768 y 1440 px, ampliación al 200 % y nombres de longitud extrema.

### 7.5 Geometría y semántica del tiro

- Perspectiva de referencia propuesta: una persona en el punto de penalti mirando a portería. Guardar perspectiva original y estado de validación por proveedor. Hasta validar, etiquetar como zona del proveedor. No etiquetar izquierda del lanzador por conjetura.
- Contrastar muestras asimétricas verificables en ambos lados, cámaras desde atrás, fondo contrario y retransmisiones espejadas. Definir el mínimo antes de revisar, por ejemplo 10 por lado y por convención, y ampliar si hay errores. Un error sistemático obliga a detener la conversión y versionar la corrección.
- Para un cruce real en el plano del gol usar horizontal 0–1 de poste a poste y altura 0–1 de suelo a larguero. Tercios con límites explícitos. Para el portero reflejar horizontal con 1−x. Mantener altura, centro y desconocidos. Al reflejar clases ya asignadas, intercambiar etiquetas, no recalcular una celda por redondeo.
- Una posición 3×3 se pinta como celda. Un dato solo de lado se pinta como columna. Fuera y marco tienen zonas separadas. Un punto requiere coordenadas observadas y precisión documentada. No colocar todos los tiros de una misma clase en su centro geométrico como si hubieran pasado por ese punto.
- Distinguir destino reportado, intercepción antes de línea, cruce observado y proyección. Nunca mezclar alturas de una cámara sin calibrar con mediciones físicas. La palabra goal dentro de la taxonomía de destino del proveedor no sustituye al desenlace deportivo.
- El primer paso, dirección principal, técnica, contacto con el balón y parada son variables distintas. El centro como clase de tiro y la ausencia de desplazamiento lateral del portero también son distintos.

## 8. Estadística y ciencia de datos

### 8.1 Catálogo de métricas

Cada métrica debe tener ID, versión, pregunta que responde, unidad de análisis, población, numerador, denominador, motivos de exclusión, tratamiento de inferencias, perspectiva, periodo, pruebas y consulta reproducible. Guardar recuentos enteros y calcular porcentajes solo al mostrar.

| Métrica | Cálculo recomendado | Control esencial |
|---|---|---|
| Ejecuciones directas | Tiros físicos directos válidos dentro del filtro | Excluir pases especiales, anulados y turnos sin golpeo |
| Conversión registrada | Goles directos / tiros directos válidos de desenlace conocido | Separar tandas y juego. No estimar una tasa poblacional con una lista solo de goles |
| Parada por intento | Paradas acreditadas / tiros clasificables con portero | Mostrar por separado cuántas son inferidas. No restar la conversión a 100 |
| Paradas entre goles y paradas | Paradas / (goles + paradas) | Excluir marco sin parada y fuera. No llamar automáticamente «a puerta» a otra taxonomía |
| Dirección del balón | Tiros de cada lado / tiros con lado comparable conocido | Mostrar también número sin dirección y proporción con altura |
| Acción del portero | Intervenciones por clase / acciones principales observables | Otra serie específica si se filtra solo estiradas |
| Coincidencia de lado | Pares laterales coincidentes / pares donde ambos fueron laterales | Misma ejecución y perspectiva. El centro va en matriz aparte |
| Conversión por zona | Goles de una zona / tiros de resultado conocido de esa zona | No confundir con distribución de todos los goles |
| Cobertura | Registros que poseen la variable / registros elegibles | Desglosar por fuente, temporada, sexo deportivo de la competición y desenlace cuando proceda |
| Cambio temporal | Recuentos y proporciones por campaña o últimos N intentos observados | Orden determinista. Distinguir últimos disponibles de últimos de la carrera |
| Presión de tanda | Posibilidad de ganar al marcar o quedar eliminado al fallar, según estado previo | No usar el resultado posterior para inventar el contexto anterior |

Si el denominador es cero mostrar «sin datos suficientes». Si hay menos de diez observaciones mostrar recuentos sin destacar preferencias. Como opción, intervalo de Wilson al 95 % con n, sin confundir incertidumbre de muestreo con sesgo histórico. Incluir vista estricta y vista con inferencias explícitas. Para una temporada con cobertura parcial mostrar recuentos por defecto y advertir qué comparaciones no son fiables.

### 8.2 Ejemplo numérico de prueba, sintético

Crear 12 ejecuciones directas válidas con 9 goles, 2 paradas y 1 fuera. Hay 10 tiros con lado conocido: 6 izquierda, 3 centro y 1 derecha. En 8 es observable el portero. Añadir externamente un pase y un tiro anulado para probar exclusiones. Esperar 14 registros físicos, 12 directos válidos, conversión 9/12, 2/12 paradas por intento, 2/11 paradas entre goles y paradas, distribución izquierda 6/10 y cobertura de lado 10/12. No se puede calcular coincidencia lateral con esos totales marginales. Probar un filtro que deje cero tiros y otro que deje solo desconocidos.

### 8.3 Investigación posterior a la publicación

Antes de atribuir una tendencia, comparar la cobertura entre goles y fallos, porteros y tiradores, equipos grandes y pequeños, competiciones y épocas. Si las imágenes de fallos faltan con más frecuencia, comunicarlo. Para análisis avanzados especificar la pregunta antes de seleccionar observaciones. Comparar un modelo con frecuencia global, frecuencia por competición y frecuencia suavizada por jugador. Separar entrenamiento, validación y prueba por fecha y partido. Prohibir información posterior al instante de predicción. Publicar calibración, pérdida logarítmica, Brier, cobertura y errores por subgrupo. Retirar cualquier predicción que no mejore baselines o no tenga autorización de datos. No convertir la aplicación en recomendador de apuestas.

## 9. E4 · Tandas, aportaciones y revisión

### 9.1 Mundial masculino 2018 como prueba de secuencias

Abrir colección separada con los permisos revisados. Datos de control del estudio anterior: España–Rusia 9, Croacia–Dinamarca 10, Colombia–Inglaterra 10, Rusia–Croacia 10. Suman 39 tiros y 26 goles. Verificar los 39 por identidad, equipo, resultado y orden. El CSV de Fjelstul agrupa por equipo en este corte. No inferir el orden global del número de fila. Contrastar el primer lanzador, el turno y el estado después de cada ejecución con una secuencia fiable.

1. Leer el reglamento aplicable a la temporada y registrar versión. No asumir el mismo orden para todas las competiciones históricas.
2. Mantener resultado del partido antes de tanda, tanteo de tanda, serie, turno global, ordinal por equipo y si es muerte súbita. Modelar turnos perdidos reglamentariamente sin ejecución.
3. Separar intento repetido de turno. Solo aplicar al tanteo el desenlace firme. Guardar quién defendió cada tiro incluso tras un cambio.
4. Al terminar cada intento verificar si el equipo que va por detrás puede alcanzar al rival con los turnos restantes. En muerte súbita no cerrar antes de igualar oportunidades según regla. Comprobar contra el resultado oficial.
5. Presentar cronología paso a paso, control de teclado y enlace a un turno concreto. Mantener separada la conversión de tiros durante partido.
6. Extender después a los 76 intentos femeninos señalados en el archivo histórico, previa conciliación de fuentes y verificación de derechos. Registrar explícitamente el alcance por torneo.

### 9.2 Correcciones comunitarias

MVP sin cuentas: generar una propuesta descargable con ID, versión, campo, valor actual, propuesta, evidencia y explicación. Ofrecer un canal gratuito ya aprobado por el titular, por ejemplo incidencias de un repositorio público si existe. Sin canal autorizado, habilitar únicamente el flujo local y marcar F07 público como pendiente. No enviar nada automáticamente. Avisar de que no se aporten datos personales, retransmisiones o ficheros sin permiso.

Estados propuestos: recibida, duplicada, necesita evidencia, en revisión, aceptada, rechazada, publicada, reabierta. Un revisor compara referencias sin perder la observación antigua. Un segundo revisor valida cambios de identidad, validez o resultado que afecten a estadísticas. La ausencia de segundo revisor deja la propuesta pendiente. No fabricar concordancia entre dos ejecuciones de IA.

Antes de publicar una corrección generar una vista previa de filas, métricas y perfiles afectados. Aplicar el cambio mediante configuración versionada. Recalcular y registrar notas de versión sin exponer correos ni nombres privados. Para una atribución incorrecta puntual excluir el nombre mal atribuido del buscador de alias de esa persona. Para una fusión conservar referencias antiguas y redirecciones. En una división ambigua mostrar desambiguación.

## 10. E5 · Publicación y apertura verificables

### 10.1 Separar entornos

- **Trabajo privado.** Originales, inferencias, decisiones, extractos admisibles para investigación y notas técnicas bajo las condiciones de cada fuente.
- **Demo local.** Solo lo necesario para probar utilidad y diseño. Si hay material restringido, limitar el acceso al equipo local.
- **Distribución.** Generar en un directorio nuevo mediante lista positiva de columnas y evidencia autorizada. Nunca copiar directamente data/, el repositorio completo o la base operativa al servidor.
- **Archivo de versiones.** Mantener copia local recuperable, manifiesto, cambios y procedimiento para quitar una edición de la distribución pública si es necesario.

Antes de entregar una versión pública, revisar las condiciones históricas registradas en FASE-0.md y su vigencia. Para los ficheros académicos consultar cada DOI y guardar créditos. Para Schoch registrar ODC-By, procedencia de los contenidos y aviso de uso. Para Fjelstul tratar por separado compartir igual. Mantener materiales con NC, permisos desconocidos o acuerdos de investigación fuera del núcleo abierto cuando no haya autorización suficiente. Revisar la base jurídica y las vías de rectificación de perfiles. Evitar datos personales extra, retratos y menores identificables sin evaluación específica. No declarar el conjunto CC0 por defecto.

### 10.2 Entrega mínima por versión

| Archivo propuesto | Contenido y comprobación |
|---|---|
| manifest.json | ID de versión, fecha de corte, esquema, colecciones, licencia por componente, tamaño, filas y SHA-256 |
| README.es.md y README.en.md | Alcance, exclusiones, cómo citar, ejemplos de consulta y contacto autorizado |
| data_dictionary.csv | Nombre, tipo, unidad, códigos, semántica de nulos, disponibilidad, método y ejemplo sintético |
| attempts.csv y tablas de apoyo | UTF-8, claves estables, IDs de relación, resultado, evidencia permitida y cobertura. Una fila por ejecución publicable |
| coverage.csv | Partidos esperados, revisados, negativos, desconocidos, intentos y cobertura por campo |
| credits y licencias | Autor, enlace, versión, texto o referencia exigida, cambios y límites de reutilización |
| changes.md | Incorporaciones, bajas, correcciones, impacto sobre resultados y migración de columnas |
| checksums y validación | Huellas, consultas de control y resultados de pruebas de la versión |

Mantener un campo para motivo de ausencia. Escapar texto no confiable al mostrarlo, validar enlaces y ofrecer una exportación segura para hojas de cálculo que trate entradas interpretables como fórmulas. Documentar cualquier transformación. No cambiar el archivo canónico silenciosamente. La descarga filtrada incluye la versión, filtros y atribución aplicables. Comparar sus IDs exactos con la UI.

### 10.3 Publicación con presupuesto cero

Primera entrega en carpeta estática y ZIP reproducible. Para instalar en Internet, evaluar alojamiento estático sin facturación, autenticación disponible, límites de archivos y tráfico, políticas de uso, procedimiento de reversión y URL gratuita. Volver a verificar condiciones oficiales en ese momento. No depender de una marca ni registrar dominio de pago. Si no hay servicio gratuito autorizado, conservar una versión servible localmente sin afirmar que está en Internet. No desplegar ni enviar datos a terceros por iniciativa del agente.

Publicar una versión candidata en un entorno autorizado, comprobar rutas profundas, móvil, errores 404, manifiesto, diccionario, licencias y descarga. Promover el índice al final. Ante incidente restaurar el índice previo y retirar archivos afectados cuando corresponda. Documentar qué copias de terceros no se pueden revocar. La web, el CSV y futuras APIs deben utilizar exactamente la misma selección publicable.

## 11. E6 · Crecer en cobertura y mantener la actualidad

### 11.1 Incorporar una competición o temporada

1. Crear expediente de fuente y coste. Fijar edición, modalidad, fase regular, promociones, partidos cancelados y fecha de corte. Definir qué se cuenta. Revisar una muestra antes de invertir en un conector.
2. Obtener calendario autorizado con IDs y dos equipos por partido. Registrar aplazado, disputado, suspendido, resuelto administrativamente y desconocido. La regla de 20 clubes a doble vuelta de este corte español no vale para todos los formatos.
3. Preparar equivalencias de clubes, topónimos, abreviaturas, nombres históricos, fusiones y categorías. Resolver orden local/visitante y zona horaria del partido. Incluir pruebas con islas, medianoche y sedes neutrales si afectan al corte.
4. Muestrear partidos con goles, paradas, fuera, repeticiones, cambios de portero y sin incidencias. Capturar esquema, nulos, unidades, perspectiva, claves de estabilidad y correcciones del proveedor.
5. Crear adaptador aislado con fixtures mínimas. No usar la lógica de un proveedor como regla universal. Validar catálogos, enlazar partidos, extraer candidatos y reconciliar fuentes sin utilizar el resultado para forzar una coincidencia.
6. Ejecutar doble importación y comparación. Si hay variaciones, explicar adiciones, bajas y correcciones antes de promover. Generar revisión de huérfanos y muestras de no coincidencias.
7. Actualizar cobertura y créditos, crear perfil de edición, probar búsqueda, mapas y exportación. Publicar solo el subconjunto permitido, con retraso medido.
8. Registrar coste humano, cobertura y profundidad añadida por persona. Decidir si se amplía esa liga o conviene resolver primero campos ausentes.

### 11.2 Prioridad geográfica

- España: cerrar las ediciones recientes y sostener cuatro jornadas consecutivas con actualización repetible. Iniciar una prueba de Liga F con el mismo rigor de permisos y calidad, sin asignar a esa competición información de otra categoría.
- Mundial y selecciones: utilizar el piloto de tandas, y tratar las listas de goleadores exclusivamente como índices positivos. Nunca estimar acierto de una persona desde un fichero que omite fallos.
- Clubes europeos: ampliar una segunda liga con varias campañas. El estudio anterior encontró 17.171 incidencias candidatas en 12 ligas. Esa cifra incluye la parte española y solapa 2017/18. Recontar, deduplicar y auditar, sin convertirla en cuota a alcanzar.
- Más regiones: elegir por derechos, posibilidad de observar también fallos, continuidad de varias campañas, presencia de colaboradores y capacidad de mantener la colección. Medir la representación geográfica para evitar que «mundial» signifique solo Europa.

### 11.3 Operación recurrente

En cada ejecución comprobar disponibilidad, hashes, licencias y cambios de esquema. Separar nuevas versiones de originales congelados. Revisar partidos nuevos y corregidos, reconstruir dependencias y validar el conjunto completo antes de sustituirlo. Comenzar con tareas manuales repetibles o programación local solo si el usuario la autoriza. Un ordenador apagado no garantiza tiempo real. Mostrar fecha de la última revisión exitosa por competición.

Alerta local si falta una edición esperada, aumenta el número de partidos sin incidencias, se detecta un club desconocido, desaparecen fallos, caen campos clave, entran duplicados, cambia la licencia o se agota el espacio. Comparar por fuente y fase. Un aviso estadístico no autoriza a inventar filas ni borrar outliers. Mantener al menos una restauración ensayada del último corte bueno.

## 12. E7 · Evidencia visual y movimiento del guardameta

### 12.1 Ensayo humano antes de visión artificial

Empezar con las dos referencias de Francia–Alemania de 16/10/2018 en [VIDEOS.md](../VIDEOS.md). Kroos en el 14 y Griezmann en el 80 son candidatos para comprobar encuadre y flujo. El otro gol de Griezmann no debe incorporarse como penalti. Este encuentro es una prueba de método separada del censo español. Los enlaces y metadatos de la fase anterior no garantizan calidad, disponibilidad actual ni permisos suficientes.

- Auditar autorización separada para consultar, conservar, procesar, extraer anotaciones, entrenar, mostrar vídeo, mostrar capturas y redistribuir. Si solo se puede enlazar, conservar la referencia permitida. No descargar una retransmisión por estar accesible.
- Confirmar que el archivo es original, qué derechos controla quien lo aporta, si contiene audio de terceros, personas no participantes y restricciones del recinto. No depender de reconocimiento facial. Identidades por alineación, contexto y revisión.
- Guardar un identificador de medio independiente del evento. Varias cámaras y repeticiones pueden corresponder a una ejecución. Registrar intervalo útil, orientación de cámara y evidencia de inversión. No exponer rutas privadas en el sitio.
- Crear un manual versionado. Distinguir instante de golpeo, primer desplazamiento, movimiento principal del tronco, técnica, lado final, contacto, cruce del balón y decisión arbitral. Registrar visible, parcial, ocluido, cámara insuficiente, disputa o ausente.
- Definir dos pasadas independientes cuando haya dos personas disponibles. El revisor B no ve la etiqueta de A. La adjudicación conserva las dos. Si falta otro revisor, el registro sigue como observación única. Medir tiempo y motivos de abstención.

### 12.2 Interfaz de anotación local

Columna izquierda con referencia autorizada, tiempo, reproducción, avance de fotograma solo sobre materiales aptos y selección de momento de golpeo. Columna derecha con tarjeta de partido, comprobación de orientación, portería, lado del tiro, altura, técnica y acción principal del portero. Acciones de guardar borrador, marcar insuficiente, enviar a revisión y deshacer. Atajos documentados y accesibles. Incluir indicador de perspectiva permanente y un control para invertir la vista sin cambiar los valores almacenados.

Guardar por separado la anotación original, su conversión a la referencia canónica, el manual y la versión de cámara. Evitar valores por defecto que el usuario pueda aceptar sin observar. Si el portero sale de cuadro, no elegir centro. Si un clip solo muestra la celebración, no inferir que el balón fue a una esquina concreta.

### 12.3 Validación y ampliación

Primero calibrar el manual con 10–20 casos diversos, congelar las reglas y medir después en al menos 100 casos nuevos si están disponibles. Incluir goles, paradas, postes, fuera, varias perspectivas, competición femenina y masculina y cámaras oblicuas. No extrapolar a subgrupos sin ejemplos.

Publicar acuerdo bruto, kappa de Cohen cuando esté definida, matriz por clase y tasas de no visibilidad sobre todos los elegibles. Criterios iniciales propuestos para lado del tiro y acción principal: acuerdo ≥90 % y kappa ≥0,80 en pares observables. Si una clase falta, informar la limitación. Si una categoría es inestable, simplificar el manual, versionarlo y revalidar. Informar cobertura de la muestra respecto al censo para detectar selección de goles destacados.

## 13. E8 · Automatización y servicios opcionales

### 13.1 Vídeo asistido

1. Preparar un conjunto de evaluación autorizado con identificación por partido, ejecución y cámara. Separar por partido y retransmisión antes de extraer fotogramas. Mantener repeticiones y duplicados perceptuales juntos. Medir un procedimiento exclusivamente humano como base.
2. Empezar por clips conocidos. Localizar el golpeo, portería, postes, larguero y guardameta. Evaluar por separado si la geometría es utilizable. Si falta calibración o el balón se oculta, abstenerse de una posición exacta.
3. Seguir balón y tronco, registrar incertidumbre y proponer clases discretas. No asumir que una transformación del plano de la portería resuelve la profundidad de un balón que todavía va por delante. Validar sobre casos de parada, rebote y cámara invertida.
4. Ofrecer al revisor una sugerencia editable con marca de tiempo, evidencia, confianza calibrada y versión del modelo. Guardar qué aceptó, rechazó o cambió. Evaluar el efecto de mostrar primero la predicción sobre el sesgo humano.
5. Solo después estudiar partidos completos. Distinguir penalti señalado, revocado, ejecución, repetición televisiva, tanda, rechace y celebración. Agrupar ángulos por ejecución. Contrastar con acta antes de fijar validez.
6. Evaluar precisión y exhaustividad por evento, falsas detecciones por 90 minutos, duplicados por repetición, error temporal, F1 por clase, cobertura según umbral y minutos de revisión. Probar en ligas y cámaras ausentes del entrenamiento.
7. Usar hardware local existente y pesos, código y datos con condiciones suficientes. No comprar GPU ni consumir APIs. Adoptar solo si se logra una reducción propuesta ≥30 % del tiempo total sin empeoramiento relevante en calidad, evaluado sobre el mismo conjunto. Si no, conservar el flujo manual.

### 13.2 API, descarga analítica y escala

Entregar primero archivos estáticos versionados. Para datos tabulares extensos, proponer Parquet con esquema explícito y comparativa de número de filas, nulos, tipos y claves frente al CSV. Si hace falta instalar una biblioteca, documentar versión, licencia y coste, mantener funcional la exportación CSV básica.

Si la demanda exige consultas dinámicas, definir un contrato de lectura versionado para ediciones, partidos, personas, ejecuciones, coberturas y versiones. Documentar tipos, orden estable, paginación por cursor, filtros, límites, compresión, errores, ETag y petición de una versión concreta. Ejemplo futuro: GET /v1/attempts?edition=es-2017-18&role=taker&person=OP00129. No presentar esa URL como operativa hoy.

Una API pública no debe consultar la base privada. Generar una réplica de publicación. Contrastar que al recorrer todas las páginas no falten ni se dupliquen IDs y que coincidan con el CSV de igual versión. Si no se puede mantener a coste cero, ofrecer índice y particiones estáticas. Evaluar PostgreSQL local solo si hay escrituras concurrentes, bloqueo o requisitos de roles que justifiquen el coste de migración. Medir antes y después.

### 13.3 Seguridad y operación

Validar formatos y tamaños de entradas, evitar consultas concatenadas, limitar privilegios y escapar textos externos. Aislar materiales audiovisuales y no aceptar cargas públicas hasta disponer de capacidad real para moderar, gestionar permisos, proteger datos personales y retirar archivos. Los envíos, contactos y notas internas no deben viajar en respuestas públicas, índices de búsqueda, mapas de código o telemetría.

Mantener un procedimiento de incidente con identificación de versión afectada, retirada o restauración, reproducción local, corrección, prueba de regresión y publicación de cambios pertinentes. No exponer credenciales ni datos de colaboradores en los ejemplos.

## 14. Esfuerzo, riesgos y decisiones

Las cifras son bandas de planificación para una persona técnica familiarizada con el proyecto. Son jornadas de trabajo, sin equivalencia en dinero ni promesa de calendario. No incluyen esperas de terceros, búsqueda exhaustiva ni etiquetado masivo. Volver a estimar tras la primera muestra.

| Entrega | Estimación inicial | Qué medir antes de ampliar |
|---|---:|---|
| E0 | 2–4 jornadas | Duración de carga y restauración, errores de cobertura |
| E1 control y muestra | 5–10 | Minutos por partido, permisos y casos evaluables |
| E2 migración mínima | 6–12 | Diferencias de filas y coste de decisiones pendientes |
| E3 explorador y gráficos | 8–15 | Rendimiento, comprensión de perspectiva y trazabilidad |
| E4 tandas y correcciones | 4–9 | Conflictos de orden y tiempo de revisión |
| E5 distribución | 3–7 | Derechos, reproducibilidad y reversión |
| E6 nueva edición | Medir tras dos importaciones | Coste fijo del adaptador más coste variable de revisión |
| E7 herramienta y piloto | 5–12 más anotación | Calidad de fuentes, acuerdo y tiempo por ejemplo |
| E8 | No comprometer fecha antes de E7 | Beneficio medido, hardware y licencia |

**Dimensionar el trabajo manual.** Para porteros, agrupar por partido en lugar de revisar cada penalti desde cero. Hay 1.948 partidos españoles con incidencias fuera de la temporada piloto, sujetos a revisión. Si cada uno costara cinco minutos serían unas 162 horas antes de adjudicación. Para vídeo separar búsqueda, visionado y segunda revisión. Dos anotaciones de tres minutos por 1.000 clips suman 100 horas sin contar búsqueda. No asumir que ese tiempo está disponible gratuitamente.

| Riesgo | Señal que lo revela | Respuesta |
|---|---|---|
| Dependencia de una fuente no reutilizable | No hay licencia por archivo o hay NC | Aislar la colección, buscar aportaciones propias, seguir con otra muestra |
| Confundir ausencia con fallo | Desaparecen los fallos en una campaña | Mostrar cobertura, suspender comparativas y auditar negativos |
| Uniones falsas de personas | Club, año o ID incompatible | Bloquear la regla, usar decisión puntual y probar homónimos |
| Inversión izquierda/derecha | Desacuerdo por orientación | Retirar la etiqueta canónica afectada, conservar original y recalcular |
| Dos observaciones cuentan dos veces | Cambia el total al unir fuentes | Agregar por ID de ejecución y filtrar una decisión por variable |
| Cambios rompen la reconstrucción | SHA distinto, columnas ausentes | Mantener última instantánea y abrir nueva versión del adaptador |
| El agente modifica demasiado | Muchas superficies sin un caso demostrable | Volver a la unidad de trabajo actual y dividir cambios |
| Agotamiento de recursos | Tiempo, almacenamiento o tráfico excesivo | Archivos más pequeños, caché, muestreo y ejecución local |
| Sobrepromesa al usuario | Perfil de carrera con cuatro tiros observados | Mostrar periodo, número de casos, lagunas y fuentes |
| Pérdida de anotaciones | Reconstrucción borra cambios manuales | Registro de decisiones externo, copia y ensayo de restauración |

## 15. Qué significa terminado

Una tarea se cierra con su prueba, documentación actualizada, evidencia de costo cero, lista de archivos cambiados, impacto sobre filas y riesgos residuales. Una entrega exige una demostración que la persona usuaria pueda reproducir. Una versión pública requiere además derechos claros, regeneración del subconjunto público, accesibilidad, corrección, descarga, atribución y reversión. Un caso sin resolver bien documentado puede cerrar una tarea de investigación. Nunca equivale a un campo verificado.

La siguiente sesión debe empezar por E0 y la prueba de porteros de 2017/18. La primera demostración histórica de valor es el Girona–Real Madrid de 2018. La visión final es poder pasar de cualquier gráfico a sus tiros, comprobar quién y cómo observó cada dato y reutilizar el conjunto permitido.
