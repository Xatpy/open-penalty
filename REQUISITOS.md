# Open Penalty · Requisitos de producto y datos

Borrador 0.1 · 15/12/2026 · P0 imprescindible para la primera publicación, P1 siguiente incremento, P2 investigación. Los umbrales son hipótesis de producto que se validarán en el piloto.

## Qué debe poder hacer una persona

**Afición.** «¿Por dónde entraron los goles en esta tanda?» Abrir un partido sin cuenta, recorrer los intentos en orden y ver la portería desde el punto de penalti. Tocar un tiro muestra quién, contra quién, cuándo, resultado y evidencia. El mismo enlace reproduce los filtros.

**Preparación deportiva.** «En los últimos tiros observados, ¿a qué lado fue el balón y a cuál se lanzó la portera?» Comparar dos distribuciones con sus respectivas muestras. Mostrar aparte enfrentamientos reales. Si nunca coincidieron, decirlo. Ninguna recomendación predictiva en la primera versión.

**Investigación.** «¿Se está calculando sobre todos los intentos o solo los goles?» Poder ver la definición, cambiar el filtro, descargar los registros permitidos y reproducir el resultado sin cuenta ni clave de API.

### Ejemplo de ficha, con cifras inventadas

> 12 intentos válidos en las competiciones cubiertas · 9 goles  
> Balón desde el lanzador · 6 izquierda · 3 centro · 1 derecha · 2 desconocidos  
> El 60 % fue a la izquierda entre los 10 tiros con lado conocido.  
> Portero · 3 izquierda · 1 sin desplazamiento lateral · 4 derecha · 4 desconocidos

Al cambiar a perspectiva del portero se intercambian izquierda y derecha en **ambas** series. Se conserva el centro. Los dos totales marginales no permiten saber cuántas veces coincidieron. Para eso hacen falta las dos observaciones del mismo tiro.

## Requisitos verificables

| ID | Prioridad | Comportamiento y prueba de aceptación |
|---|---|---|
| F01 | P0 | Explorar competición, edición, equipo, partido y tanda. Filtrar por fecha, fase, contexto y desenlace. La URL conserva filtros, perspectiva y versión. Distinguir cero resultados de datos ausentes. |
| F02 | P0 | Buscar por nombre, alias y variantes sin tildes. Desambiguar homónimos mediante equipo y época. Una persona puede tener ficha en ambos roles. Mostrar cobertura temporal antes que porcentajes. |
| F03 | P0 | Portería 3×3 para zonas compatibles, franja exterior y marco separados. Si solo hay lado, mostrar tres columnas. Nunca dibujar un punto exacto a partir de una categoría. Cada celda abre sus registros. |
| F04 | P0 | Cronología de partido y tanda con orden, turno, resultado oficial y repeticiones. Separar goles del partido y conversiones de la tanda. Permitir inspeccionar intentos excluidos y su motivo. |
| F05 | P0 | Ficha del portero con tiros afrontados y paradas acreditadas. Mostrar movimiento solo con evidencia propia del portero. Si falta, indicar cuántos están pendientes. La dirección del tiro recibido nunca sustituye a la estirada. |
| F06 | P0 | Publicar catálogo de cobertura, método, fecha de corte y licencia por colección. CSV UTF-8 versionado, identificadores, diccionario, créditos, cambios y suma de comprobación. La suma de filas filtradas debe coincidir con la vista pública de esa versión. |
| F07 | P0 | Desde un intento, proponer corrección con referencia. Moderador revisa, registra decisión y conserva historial. Una corrección aprobada actualiza agregados y deja constancia en la siguiente versión. |
| F08 | P1 | Comparar personas y filtrar por pie empleado, marcador previo, orden y posibilidad de decidir la tanda. Mostrar desconocidos. Ofrecer Parquet y API paginada con versión y límites publicados. |
| F09 | P1 | Cola de anotación con doble revisión independiente, conflictos, adjudicación y retirada de permisos. En el piloto puede gestionarse manualmente. |
| F10 | P2 | Sugerencias de vídeo con instante, confianza y opción de abstenerse. Ninguna sugerencia se convierte automáticamente en dato verificado. |

**Calidad de uso P0.** Español, móvil a partir de 360 px, teclado, texto alternativo tabular y símbolos además de colores. Probar con cinco aficionados y tres analistas. Objetivo de siete de ocho capaces de identificar lado, perspectiva y denominador sin ayuda en menos de un minuto. Medir carga de la ficha en móvil, objetivo p75 inferior a 2,5 s en condiciones documentadas. No exigir registro para leer ni descargar.

## Contrato de datos propuesto

| Entidad | Campos y reglas |
|---|---|
| Competición y edición | ID estable, categoría, modalidad, organizador, fechas y alcance. Separar selecciones y clubes, competiciones femeninas y masculinas. |
| Partido | ID, edición, fase, fecha con precisión y zona horaria si constan, equipos, marcador por periodo, estado de revisión. No inventar hora para fechas históricas. |
| Persona y participación | ID interno, alias e identificadores por fuente, equipo y rol con intervalo de vigencia. Conservar evidencia de cambios de portero. No fusionar por nombre. |
| Ocasión | ID, partido, equipo ejecutor, periodo, reloj original, añadido, marcador anterior, contexto juego/prórroga/tanda, estado concedida/revocada/ejecutada. En tanda añadir orden global, turno del equipo, marcador propio y muerte súbita. |
| Intento físico | ID, ocasión, ordinal de repetición, lanzador, guardameta, pie usado, validez, motivo de exclusión y desenlace oficial. Permitir identidades pendientes. Una ocasión tiene cero o más ejecuciones y como máximo una que cuenta. |
| Balón | Lado, altura, zona original, dentro/marco/fuera/desconocido, contacto con portero y madera por separado. Posición opcional con unidad, referencia, instante y método. Distinguir cruce real, intercepción, proyección y zona declarada por fuente. |
| Portero | Posición inicial, primer paso, dirección de la acción principal, técnica, instante relativo al golpeo y contacto. Cada rasgo independiente y opcional. |
| Evidencia | Una observación por campo y fuente, valor original, perspectiva, valor normalizado, referencia, versión, método, revisor, fecha, motivo de ausencia y estado. Mantener alternativas en conflicto y resolución razonada. |
| Fuente y publicación | URL, titular, licencia y fecha de revisión, usos permitidos, crédito, versión, hash, transformaciones y dependencia entre campos. Cada entrega identifica las observaciones autorizadas que la sustentan. |

**Identidad y duplicados.** Emparejar primero partido por edición, fecha, equipos y fase, considerando sedes neutrales y fechas locales. Después por periodo, equipo, persona y reloj aproximado, o turno de tanda. Conservar IDs originales. Diferencias de minuto generan candidatos. Dos acciones consecutivas del mismo jugador pueden ser repeticiones. Resolver ambigüedades antes de sumar. Reprocesar la misma versión dos veces debe dejar intactos IDs, recuentos y decisiones humanas.

**Ausencias.** Distinguir no recogido, no visible, no aplicable, disputado y restringido. No usar cero, centro o fallo como sustitutos. Una deducción por alineación es inferida incluso si parece obvia. Si el derecho de una fuente caduca, recalcular desde las evidencias restantes y bloquear la siguiente publicación si falta trazabilidad.

## Manual mínimo de anotación

1. Perspectiva canónica del lanzador mirando a portería. Izquierda significa su izquierda. Guardar la perspectiva original. Para imágenes invertidas o cámara tras la red comprobar señales del campo y orientación antes de convertir. Si hay duda, dejar lado pendiente.
2. En un cruce observable, usar centro del balón sobre el plano de gol. Normalizar horizontal de poste izquierdo 0 a derecho 1 y vertical de suelo 0 a larguero 1. Cortes en tercios, con el límite asignado al tercio superior en valor. Conservar valores exteriores. Si la incertidumbre abarca dos zonas guardar menor precisión. No estimar altura desde una toma oblicua sin calibración adecuada.
3. En parada antes de la línea registrar intercepción. Una proyección hipotética irá aparte. Conservar la clase del proveedor sin atribuirle precisión geométrica. Un disparo fuera puede tener lado conocido. Separar mapas de cruces y de zonas reportadas.
4. Anotar la acción principal del portero como izquierda, derecha, sin desplazamiento lateral claro o indeterminada, siguiendo el desplazamiento del tronco en la intervención hasta contacto o paso del balón. Registrar aparte salto lateral, paso, bloqueo de pie o permanencia. Un amago inicial contrario no cambia la acción principal. Una cámara que pierde al portero produce indeterminada.
5. Dos observadores trabajan sin ver la etiqueta ajena. Un tercero resuelve discrepancias o conserva desconocido. Registrar versión del manual. Medir acuerdo por campo antes de arbitrar, publicar matriz de confusión, porcentaje no visible y kappa de Cohen junto al acuerdo bruto.

### Casos que deben pasar antes de publicar

Seguir la edición aplicable de las reglas [IFAB 10](https://www.theifab.com/laws/latest/determining-the-outcome-of-a-match/) y [14](https://www.theifab.com/laws/latest/the-penalty-kick/). Preservar el fallo oficial histórico. No reinterpretar toda la historia con las reglas actuales.

| Caso | Registro esperado |
|---|---|
| VAR revoca antes del tiro | Una ocasión revocada, cero intentos. |
| Parada anulada y gol en repetición | Dos ejecuciones, un intento válido, un gol y cero paradas computables. |
| Parada y gol de rechace en juego | Penalti parado, gol posterior separado. |
| Poste, espalda del portero y gol válido en la misma trayectoria | Un gol, contactos conservados, ninguna parada acreditada. |
| Portero sustituido antes de tanda o jugador de campo bajo palos | Atribuir al participante efectivo en ese turno. |
| Lanzamiento pasado a un compañero | Conservar ejecución especial y desenlace oficial. Excluir del mapa de tiros directos. |
| Tanda ya decidida con turnos vacíos o turno perdido sin golpeo | Ningún tiro físico inventado. Separar resultado administrativo. |
| El mismo tiro llega de dos fuentes con lados opuestos | Normalizar perspectivas. Si persiste conflicto, contar el tiro una vez y omitir lado hasta resolver. |

## Definiciones estadísticas

- **Conversión** = goles directos válidos / ejecuciones válidas con desenlace conocido. Mostrar aparte los desconocidos y ejecuciones especiales. Por defecto separar juego, prórroga y tanda.
- **Paradas por intento** = paradas acreditadas / tiros directos válidos con portero y resultado clasificable, incluidos fuera y madera. **Paradas entre goles y paradas** = paradas / (goles + paradas). Etiquetar ambas. No calcular paradas como uno menos conversión.
- **Distribución por lado** = casos del lado / casos con lado conocido para esa variable. Desglose de portero por acción principal y filtro específico de estiradas. Mostrar la fracción de cobertura sobre todos los elegibles.
- **Coincidencia lateral** = acciones al mismo lado / pares donde ambos fueron laterales y conocidos. Mostrar también matriz completa 3×3 con centro. Ir al mismo lado no implica parar.
- **Muestras pequeñas.** Siempre enseñar n y periodo. Con menos de diez observaciones mostrar recuentos sin destacar preferencias. Para proporciones mostrar intervalo de Wilson al 95 % como orientación. Incluso 7/10 tiene un intervalo aproximado de 40–89 %. El intervalo no corrige selección ni dependencia entre tiros. Evitar clasificaciones de eficacia hasta validar mínimos por contexto.
- **Sesgo.** Comparar cobertura de dirección entre goles, paradas y fallos, por temporada, fuente y competición. Si solo se encuentran vídeos de goles, la ficha debe advertirlo. No atribuir intención, causalidad o predicción a una frecuencia histórica.
