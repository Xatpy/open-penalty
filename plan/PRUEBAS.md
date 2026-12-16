# Open Penalty · Pruebas de aceptación propuestas

El corte inicial pasa las 14 pruebas Python existentes. Esta matriz especifica pruebas adicionales y demostraciones que el siguiente equipo debe implementar o realizar. Una fila puede requerir varias pruebas. No contabilizar una prueba saltada o una revisión humana pendiente como aprobada.

Para cada ejecución guardar ID de tarea, versión de entradas, comando o protocolo, resultado esperado y obtenido, evidencias, incidencias y decisión. Etiquetas sugeridas: unitaria, integración real, extremo a extremo, revisión humana y auditoría de permisos. Los nombres de las tablas nuevas del plan son orientativos.

## I · Integridad y reconstrucción

| ID | Preparación y acción | Resultado esperado |
|---|---|---|
| I01 | Inventariar árbol, Python, SQLite, configuración, entrada histórica, caché y pruebas | Diferenciar entorno intacto, paquete sin caché y fuentes faltantes. No borrar archivos ni atribuirse un repositorio remoto |
| I02 | Copiar el corte a un destino temporal. Restaurar en otro. Abrir en solo lectura | Comparar claves, hashes y decisiones. Integridad correcta y ninguna clave externa rota |
| I03 | Ejecutar fixtures sintéticas sin caché y luego integración real | Las primeras no necesitan Internet. La segunda informa cuántas pruebas requieren archivos, cuáles corrieron y cuáles se omitieron |
| I04 | Intercambiar el ejecutor de dos eventos conservando totales | El comparador informa IDs y columnas de ambas filas. Una segunda construcción sin cambios da cero diferencias lógicas |
| I05 | Corromper una copia del ZIP, alterar un total esperado y simular fallo de exportación en carpeta temporal | La versión válida permanece consultable. No se promueven informes a medias. Diagnóstico identifica la causa |
| I06 | Cargar cinco ligas e histórico juntos, volver a cargar, recorrer vistas y archivos | En el corte original 541, 2.392, 113 compartidos y 2.820 claves únicas. Los campos históricos y IDs no cambian silenciosamente |

## K · Guardametas

| ID | Preparación y acción | Resultado esperado |
|---|---|---|
| K01 | Probar una fuente que solo indica minutos totales, otra con titular y cambios, otra con restricciones | La primera no determina el instante. La segunda puede generar candidatos. La tercera no sale del ámbito autorizado |
| K02 | Ordenar 45+3, descanso, 46, 90+4, inicio de prórroga y tanda | Primero periodo y orden deportivo, después reloj. Conservar el reloj original. No convertir 45+3 en 48 del segundo tiempo |
| K03 | Portero A titular, B lo sustituye en 63. Tiros en 50 y 71. Variante con roja al suplente en banquillo | A en 50, B en 71. Sancionar al suplente sin entrar no retira a A. Probar también una roja al activo antes del tiro |
| K04 | Cambio y penalti en 63 sin segundos, luego añadir evidencia de que el cambio fue posterior | Primero A/B y abstención. Después A. Una sustitución simultánea sin relación con el guardameta no crea una duda ficticia |
| K05 | Strasbourg–Lille, evento 178487325. Repetir sin la evidencia de emergencia | Con evidencia aparece Ibrahim Amadou, ID 28232. Sin evidencia la condición de jugador de campo exige revisión. No reasignar al expulsado |
| K06 | Tiro con gol y evento defensivo inmediato. Variantes con otro equipo, periodo, partido o desfase superior a 5 s | No conceder una parada por el mero enlace. Rechazar eventos incompatibles. Registrar cómo se obtuvo la persona |
| K07 | Ocultar keeper_id y el resultado del enlace previo. Reconstruir desde los ficheros. Comparar después | Explicar 106 enlaces y 7 casos de alineación en España. Revisar wy:247586643 y wy:247586769, con Pacheco 3299. No proclamar precisión independiente |
| K08 | Repetir la selección de 20 partidos con el mismo orden y datos. Incluir los dos tiros del Girona–Madrid | Mismos partidos y motivos, sin duplicados. 2018/19 tiene 130 registros en 112 partidos. Si se usa 2024/25, 130 en 113 |
| K09 | Resolver es:2018/19:362:2 y es:2018/19:362:3. Después retirar la fuente que prueba sustituciones | Cada tiro tiene su propia decisión. Si se pierde la prueba de continuidad, rebajar o retirar la atribución que dependa de ella |
| K10 | Evaluar un lote con asignaciones correctas, incorrectas, no evaluables y abstenciones | Separar cobertura y acierto. Los no evaluables no se contabilizan como éxitos. Reportar errores por tipo y fuente |

## D · Datos, decisiones e identidad

| ID | Preparación y acción | Resultado esperado |
|---|---|---|
| D01 | Reordenar filas de una copia de proveedor, modificar la grafía y enlazar con el manifiesto anterior | El evento mantiene ID público tras revisión. Si la identidad es ambigua, no hereda correcciones de otra fila |
| D02 | Cargar una liga ficticia de 18 equipos y una fase con eliminatorias. Probar el Espanyol–Osasuna de 07/10/2001 | No exigir 380 partidos universalmente. El caso real conserva localía corregida y prueba. Separar promociones |
| D03 | Buscar dos Luis Suárez, dos Mata y las tres grafías de Xabi Prieto. Añadir rol de portero a una persona existente | Mantener distintos los homónimos. Un solo historial para Prieto. El rol no duplica la persona. Bloquear dos reglas incompatibles |
| D04 | Dos observaciones de lado opuesto, primero con cámaras contrarias y después con la misma orientación | Normalizar si son equivalentes. Si persiste discrepancia, conflicto visible y un solo intento. Las dos evidencias se mantienen |
| D05 | VAR revocado, disparo anulado y repetido, parada y rechace, poste y gol en la misma trayectoria | Respectivamente 0 tiros, 2 físicos y 1 válido, parada más gol separado, y 1 gol. Validar la decisión oficial histórica |
| D06 | Crear dos avisos para un mismo tiro y relanzar el proceso | Dos causas, un evento. No duplicar tickets. Al cambiar una evidencia, reabrir solo las decisiones dependientes |
| D07 | Revisar es:2000/01:118:4 y un caso con decisión de identidad pero resultado desconocido | La disputa no suma a perfiles. Una corrección de nombre no modifica automáticamente desenlace o minuto |
| D08 | Temporada sin fallos, partido con incidencias vacías y partido futuro | Marcar cobertura dudosa, no revisado o futuro según corresponda. Ninguno demuestra 100 % de acierto |

## M · Métricas

| ID | Preparación y acción | Resultado esperado |
|---|---|---|
| M01 | Usar los 14 registros ficticios del apartado 8.2 del plan | 12 directos válidos, 9/12 convertidos, 2/12 parados, 2/11 parados entre goles y paradas. No incluir pase ni repetición anulada |
| M02 | Combinar dos equipos, una temporada, desenlaces y nulos en Python y navegador. Abrir la URL de nuevo | Igual conjunto ordenado de IDs y denominadores. Cero elegibles produce estado vacío legible, nunca NaN |
| M03 | Reflejar dos veces una muestra asimétrica, centro, marco, fuera, incógnitas y fronteras | Vuelve al mismo estado. Se invierten las dos variables laterales. El gráfico no afirma una perspectiva no validada |
| M04 | 10 lados conocidos, 6 izquierdos, 2 alturas conocidas, 1 tiro al palo | Distinguir 6/10 y cobertura. Los datos sin altura no se distribuyen en celdas. La madera conserva clase propia |
| M05 | Abrir OP00129, incluyendo es:2015/16:141:13 y una campaña con menos de diez observaciones | Separar el pase de Messi y los presentes en la muestra. No anunciar preferencias con evidencia insuficiente |
| M06 | Mostrar 50 tiros recibidos con dirección del balón y ningún movimiento de portero | 0/50 observables. No dibujar estiradas. Mostrar por separado cómo se identificó al guardameta |
| M07 | Dos personas sin duelo registrado. Después añadir cuatro tiros con observaciones parciales | La comparación marginal no inventa intersecciones. Coincidencias solo sobre pares elegibles |
| M08 | Introducir una variable posterior al tiro y duplicar una repetición entre particiones | Detectar y excluir ambas fugas. Informar rendimiento fuera de muestra y subgrupos sin datos |

## U · Producto y accesibilidad

| ID | Preparación y acción | Resultado esperado |
|---|---|---|
| U01 | Buscar sin tilde, con guion y variantes. Buscar «Dealbert» como supuesto alias de Tino Costa | Ofrecer desambiguación por club y años. Nunca convertir el error puntual en alias general |
| U02 | Filtrar, cambiar página, abrir ficha, retroceder y refrescar. Probar edición inválida | Se conserva selección y versión. El filtro inválido se comunica y ofrece recuperación |
| U03 | Abrir el tiro 224291816 y una decisión con fuente privada | Explicar la corrección Bailey/Wendell en el ámbito permitido. No revelar texto o enlaces internos restringidos |
| U04 | Contrastar equipo a favor y en contra en un partido con dos tiros y en otro sin revisar | Dos eventos únicos, sin doble conteo. Diferenciar 0 observados de no revisado |
| U05 | Probar anchos, teclado, lector de pantalla, zoom, contraste, carga lenta, enlace roto y reducción de movimiento | Sin pérdida de información, foco visible y tabla equivalente. Validar con cinco aficionados y tres analistas si se dispone de ellos. Objetivo de siete de ocho en menos de un minuto. No simular usuarios |

## T y R · Tandas y correcciones

| ID | Preparación y acción | Resultado esperado |
|---|---|---|
| T01 | Ingerir una tanda agrupada por equipo con orden global desconocido | El orden de archivo no determina el primer turno. Se conserva el estado desconocido hasta encontrar evidencia |
| T02 | Comparar las cuatro tandas de 2018 y después la muestra femenina separada | Control de 9, 10, 10, 10 y 26 goles. Validar que Eriksen precede a Badelj. No contar dos veces al unir fuentes |
| T03 | Modelar final anticipado, turno perdido, repetición y muerte súbita | No crear golpes ficticios ni cerrar una pareja incompleta cuando el reglamento exige respuesta |
| R01 | Proponer corrección con referencia, repetirla y probar contenido no confiable | Se genera una propuesta por ID y versión, sin envío automático. Se identifica duplicado y se escapa el contenido |
| R02 | Aceptar una corrección, reconstruir, volver a versión previa y cambiar después la evidencia | Conservar atribuciones por versión, diferencias en estadísticas y posibilidad de reabrir |

## P y O · Apertura y operación

| ID | Preparación y acción | Resultado esperado |
|---|---|---|
| P01 | Mezclar una fuente abierta, otra solo privada y otra pendiente | La proyección pública utiliza solo las evidencias autorizadas. Sin permiso para una columna, no exponerla |
| P02 | Insertar una cadena de prueba solo en datos restringidos. Buscarla en todo el paquete estático | No aparece en JSON, mapas de código, cachés, páginas, enlaces ni CSV. Comprobar también totales |
| P03 | Descargar un filtro con varias páginas, tildes, comillas, nulos y un valor interpretable como fórmula | IDs de descarga iguales a los visibles. Verificar codificación y alternativa segura para hojas de cálculo |
| P04 | Extraer el paquete en directorio limpio y reconstruir métricas sin credenciales | Todas las huellas son válidas. Hay diccionario, créditos y licencia por archivo. Las sumas reproducen la versión |
| P05 | Persona ajena intenta encontrar fecha de corte, método, cobertura y corrección | Los cuatro son localizables y comprensibles. No hay promesa de actualización inexistente |
| P06 | Ejecutar matriz P0 con bloqueos simulados | La publicación se detiene si falla la cobertura mínima del alcance declarado, un permiso, la integridad o un requisito P0 |
| P07 | Revocar una fuente de ensayo y cambiar el índice público | Desaparecen las dependencias afectadas. No restaurar una versión que vuelva a exponer contenido retirado |
| P08 | Simular ausencia de alojamiento gratuito | El ZIP local funciona. No hay compra, publicación externa ni URL ficticia |
| O01 | Reproducir cuatro jornadas con una corrección posterior y una descarga fallida | Sin duplicados. Se muestra la última revisión real y la versión sana sigue disponible |
| O02 | Ingerir una liga con distinta estructura y solapamiento parcial | El adaptador informa ganancia neta, eventos pendientes, errores y diferencias de licencia |
| O03 | Paginar toda una versión con cambios concurrentes en otra | Ningún ID repetido o perdido. Una respuesta no mezcla versiones. Se mantiene la descarga sin API |
| O04 | Comparar cargas y lecturas concurrentes con el flujo actual | Medir tiempos, tamaño, bloqueos y restauración. No introducir infraestructura sin beneficio demostrado |

## V · Vídeo

| ID | Preparación y acción | Resultado esperado |
|---|---|---|
| V01 | Un clip solo enlazable y otro con permiso de análisis pero sin redistribución | Ni descarga no autorizada ni fotogramas públicos. Permiso documentado por operación |
| V02 | Cámara frontal, cámara tras la red, imagen invertida, amago y oclusión | Identificar orientación o abstenerse. Separar primer paso y movimiento principal |
| V03 | Dos anotadores del mismo caso guardan borradores | No se ven entre sí antes del cierre. Una sola revisión no se etiqueta como doble |
| V04 | Muestra con alta frecuencia de una clase y varias abstenciones | Acuerdo, matriz, tamaño, cobertura y kappa si procede. No ocultar observaciones no visibles |
| V05 | Dos cámaras de un partido repartidas entre entrenamiento y prueba | La validación rechaza la partición. Agrupar partido y fuentes duplicadas |
| V06 | Comparar trabajo manual y asistido en el mismo lote con tiempo de corrección incluido | Publicar tiempo total, error, abstenciones y repeticiones. No adoptar si empeora la calidad o no aporta ahorro |
