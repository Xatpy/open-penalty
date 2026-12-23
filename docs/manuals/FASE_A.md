# Fase A · Operación del corte reproducible

## Qué debe cumplirse

1. El inventario requiere 122 entradas fijadas por SHA-256: las de v1, las temporadas de las cinco ligas y sus CSV de goles. Las huellas se validan también sin red. La primera descarga se realiza en temporal antes de aceptar cada archivo.
2. El informe local identifica los 25 CSV históricos, 10.784 filas de configuración en este corte, sus dominios de evidencia, su hash y la fuente asignada. Comprueba estructura, unicidad y referencias con URL. En las 14 temporadas recientes se cotejan las claves de cada penalti, partido, fecha y lado defensor con la fuente de incidencias. No se consultan automáticamente las páginas citadas.
3. La construcción prepara SQLite en un directorio temporal, comprueba integridad y claves externas, materializa v2 y exige paridad con v1, 713 adiciones inglesas de 2018/19 a 2024/25, 7.067 del resto de ligas y 40.989 partidos. Solo entonces escribe el archivo de destino. Si ya existe, exige `--replace`.
4. La exportación de liga usa una lista cerrada de campos en [public.py](../../pipeline/public.py). Se conserva la clave de identidad OP, se usa nombre deportivo corto y el reloj del evento. Las etiquetas del proveedor pueden diferir del alias histórico y del minuto consignado en un acta. El catálogo de jugadores completo sigue bloqueado. La proyección deportiva solo permite ID, nombre corto y rol derivado. Una denegación explícita de la fuente anula esa excepción.
5. Cada tanda se comprueba por secuencia y ganador. Los 39 turnos de 2018 incluyen su identificador de tanda individual. Las colecciones requieren los insumos de eventos, partidos, jugadores y zonas o la ficha de hechos curados correspondiente.
6. La puerta de publicación contrasta los ficheros declarados, hashes, política vigente, campos, conteos por competición, particiones, CSV y secuencias. Una edición parcial bloquea el corte completo. La construcción genera el ZIP después de validar la candidata y lo comprueba antes del reemplazo. Se revierte el cambio de directorio si falla la sustitución del ZIP. Ejecutar un solo escritor por destino. Ante corte eléctrico entre renombrados, volver a verificar sitio y ZIP.

## Porteros

Las 905 asignaciones españolas y 713 inglesas de 2018/19 a 2024/25 son cobertura documental. El informe indica cero referencias independientes evaluables y precisión nula en JSON. La comparación de 113 lanzamientos de 2017/18 es una regresión sobre la misma fuente.

Para medir precisión, congelar las predicciones por `event_key`, `keeper_id`, `status` e `input_sources`. Un revisor separado prepara referencias con `event_key`, `keeper_id` y `source`. La función `evaluate_holdout` cruza ambos conjuntos después de predecir y rechaza duplicados, fuentes declaradas coincidentes y referencias ajenas. Comprobar manualmente que dos identificadores distintos no son copias de una misma fuente. Una discrepancia debe contarse como error, una referencia ausente queda sin evaluar.

## Retirar y restaurar

- Guardar el SHA-256 de la versión aprobada por separado. El ensayo `python3 -m pipeline.release --drill-revocation` usa directorios temporales para retirar, denegar y probar una restauración bloqueada. Después genera el corte normal.
- Ante una retirada real, actualizar primero las operaciones del registro. Ejecutar `python3 -m pipeline.release --quarantine` para mover sitio, ZIP y datos sueltos estándar fuera de dist. Conservar la ruta devuelta. Revisar también copias creadas con rutas personalizadas.
- Retirar por separado cualquier despliegue remoto y revisar historial Git y archivos previamente entregados. La herramienta solo mueve archivos locales. El filtrado de la distribución no borra los CSV ya versionados ni copias de terceros.
- Para recuperar una versión todavía autorizada, ejecutar `python3 -m pipeline.release --restore RUTA_AL_ZIP --sha256 HASH_DE_CONFIANZA`. El proceso contrasta el hash de confianza, el contenido y el registro actual. Un cambio de política obliga a regenerar el corte. Los datos sueltos opcionales se regeneran por separado.
- Si falta una fuente o cambia una huella, conservar la copia conflictiva para revisión. Volver a descargar en una copia limpia con los identificadores fijados. Cualquier cambio de versión exige actualizar pruebas, documentación, créditos y cobertura.

## Límites operativos

El workflow no hace despliegues. La prueba de Chrome verifica rutas, texto esperado y errores HTTP locales en tamaños alternos de móvil y escritorio. Quedan fuera las pruebas visuales exhaustivas, el análisis individual de cada acta y la concesión de licencias por el titular. Las cifras de aceptación son las del corte actual y deben modificarse deliberadamente al ampliar colecciones.
