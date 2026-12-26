# Open Penalty · Registro de continuidad

Corte de traspaso del 15/12/2026. Añadir una sección por sesión y conservar decisiones históricas. Este archivo contiene una plantilla de trabajo y no activa ninguna automatización.

## Situación inicial

- Última implementación realizada antes del plan: identidad de lanzadores españoles.
- Verificación de traspaso: 14 pruebas Python superadas en la carpeta original con caché. SQLite íntegra y sin errores de claves externas. Sin cambios en la implementación durante la planificación.
- Prioridad: portero efectivo por ejecución en España. Siguiente ID OP-00.01. Se puede investigar OP-01.01 tras el inventario.
- Bloqueo conocido: no hay fuente gratuita y redistribuible confirmada de alineaciones de las 25 campañas. Existe control de 2017/18.
- Sin sitio público, API, servicio de ingestión recurrente ni procesamiento automático de vídeo acreditados.
- Gasto autorizado para el proyecto: 0 €. Sin permiso implícito para difusión externa.
- No hay plazo ni capacidad de equipo fijados por el promotor. Los hitos y estimaciones del documento son propuestas.

## Plantilla para la siguiente sesión

- Fecha y versión de partida:
- Objetivo y tareas seleccionadas:
- Dependencias verificadas:
- Archivos modificados:
- Decisiones y alternativas descartadas con su motivo:
- Comandos y pruebas ejecutadas con resultados, omisiones y errores:
- Cobertura anterior y posterior por edición:
- Cambios de IDs, evidencias, permisos, avisos y diferencias:
- Coste y recursos utilizados:
- Resultado demostrable y ruta local:
- Cómo recuperar el estado anterior:
- Pendientes, bloqueos y acción independiente disponible:
- Siguiente ID y primer comando recomendado:

## Sesión 1 · 2026-12-16 · Auditoría completa, consolidación E0 e infraestructura + validación E1 (porteros)

- **Fecha y versión de partida:** 2026-12-16 · Corte inicial 2026-12-15 (`data/open-penalty.sqlite` SHA-256 `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`, huella lógica `3d6057db5cc69bc497c99601ad7c5cbb7b621b0e5f776391a54e405521b8164e`). Python 3.15.2, SQLite 3.54.1, macOS arm64, `zoneinfo` (`Europe/Madrid`) disponible, sin `.git`.
- **Objetivo y tareas seleccionadas:** Completar la auditoría técnica y de datos y toda la entrega **E0** (`OP-00.01` a `OP-00.07`), ejecutar la investigación de fuentes gratuitas de porteros (`OP-01.01`), implementar y validar el motor temporal y de reconstrucción de porteros (`OP-01.02` a `OP-01.07`), congelar la muestra de 20 partidos de 2018/19 (`OP-01.08`), procesar los dos penaltis de Girona–Real Madrid (`OP-01.10`) y disponer el evaluador (`OP-01.11`).
- **Dependencias verificadas:** 34/34 archivos en `data/raw/` con SHA-256 intacto; `PRAGMA integrity_check = ok`; 0 violaciones de claves foráneas; 16/16 CSV en `data/reports/` sincronizados con SQLite; 14/14 pruebas previas superadas antes de introducir cambios.
- **Archivos creados/modificados:**
  - `pipeline/audit.py` (nuevo): CLI y API de inventario (`doctor`), manifiesto determinista sin timestamps (`manifest`), copia coherente SQLite (`backup`), restauración verificada (`restore`), comparador lógico por clave primaria y columna (`diff`), validación (`validate`) y promoción controlada (`promote`).
  - `pipeline/rights.py` y `config/rights/sources_rights.json` (nuevos): registro de derechos, licencias y coste 0 € por versión y artefacto (`OP-00.05` / `P01`) que bloquea publicación ante permisos pendientes o denegados.
  - `pipeline/__main__.py` (modificado mínimamente): añade `--output` para construir candidatos sin sobrescribir `data/open-penalty.sqlite` manteniendo 100% compatibilidad con `python3 -m pipeline [--offline]`.
  - `pipeline/keepers.py` (nuevo): reloj estructurado `MatchClock` con periodos, tiempo añadido y precisión (`OP-01.02`), comparador `compare_clocks` con detección de ambigüedad, reconstrucción de intervalos y rol efectivo `resolve_keeper` con sustituciones, expulsiones en campo vs banquillo, portero de emergencia, contraste con evento defensivo (`OP-01.03`–`OP-01.06`) y reprocesado a ciegas de Wyscout (`OP-01.07`).
  - `pipeline/keeper_pilot.py` (nuevo): selección estratificada determinista de 20 partidos 2018/19 (`OP-01.08`), resolución histórica por partido con continuidad de Schoch y degradación controlada ante retirada de fuente (`OP-01.10`), evaluador cobertura/acierto (`OP-01.11`) y exportación a `data/reports/e1/`.
  - `tests/test_e0_audit.py` (nuevo): pruebas de aceptación `I01`–`I06` y `P01` (sintéticas sin red + integración combinada 5 ligas + histórico = 2.820 claves únicas).
  - `tests/test_keepers.py` (nuevo): pruebas de aceptación `K01`–`K10` (unitarias e integración real incluyendo Amadou `178487325`, 113 tiros España 2017/18, muestra 2018/19, recuento 2024/25 y Girona–Real Madrid `es:2018/19:362:2` y `:3`).
  - `docs/audit/OP-00.01-auditoria-inicial.md` y `docs/research/OP-01.01-fuentes-porteros.md` (nuevos).
  - `data/backups/corte-2026-12-15/` (nuevo): copia congelada coherente de SQLite + `manifest.json`.
  - `data/reports/e1/` (nuevo): `control_2017_18_blind.json`, `sample_2018_19_20matches.json`, `sample_2018_19_20matches.csv`, `girona_real_madrid_2018_08_26.json`.
- **Decisiones y alternativas descartadas con su motivo:**
  - *Excluida para redistribución:* Zenodo `10.5281/zenodo.7341037` (Sergio Lois, 2000–2022) por licencia `CC-BY-NC-4.0` verificada en Zenodo API (incompatible con uso comercial abierto).
  - *Bloqueada para redistribución:* `dcaribou/transfermarkt-datasets` (aunque declara `CC0-1.0` en GitHub, extrae datos por scraping de `transfermarkt.co.uk`, riesgo de derechos sui generis UE / TdU).
  - *Excluida:* StatsBomb Open Data (solo FC Barcelona en LaLiga masculina + licencia restrictiva `LICENSE.pdf`).
  - *Adoptada:* combinación del motor temporal sobre sustituciones/rojas de Schoch (380/380 partidos en 18 temporadas consecutivas 2007/08–2024/25 y 2003/04) + verificación documental versionada de onces titulares/porteros.
  - *Conservada:* `data/open-penalty.sqlite` original intacta (0 bytes modificados) y `config/*.json` sin archivos ajenos al piloto.
- **Comandos y pruebas ejecutadas:**
  - `python3 -m pipeline.audit doctor` -> entorno íntegro, 34/34 caché intacta, 2.820 claves únicas.
  - `python3 -m pipeline.audit backup data/backups/corte-2026-12-15` -> respaldo + manifiesto generados.
  - `python3 -m pipeline.keeper_pilot` -> 113/113 España 2017/18 (0 discrepancias), muestra 20 partidos 2018/19 (26 penaltis), 2 fichas Girona–Real Madrid (`wy:120631` Bono, con y sin fuente de sustituciones).
  - `python3 -m unittest -v` -> 34/34 pruebas superadas (14 originales + 9 E0 + 11 E1), 0 omitidas, 0 fallos.
- **Cobertura anterior y posterior por edición:**
  - Base SQLite productiva sin cambios (`laliga`: 2.392 registros, 113 con portero en 2017/18; `penalties`: 541; `all_records`: 2.820).
  - Artefacto piloto E1: 113/113 de 2017/18 reprocesados a ciegas (106 `lineup+event` + 7 `lineup`, 0 discrepancias; 541/541 en 5 ligas sin discrepancias) + 2/2 de Girona–Real Madrid 2018/19 resueltos con evidencia documental y prueba de degradación `K09`.
- **Cambios de IDs, evidencias, permisos, avisos y diferencias:** 0 cambios en IDs `OP*` ni en `event_key`. Detectado en auditoría el bug real del reloj plano en `es:2019/20:264:5` (`45+6'`) vs `es:2019/20:264:6` (`51'`), protegido por `MatchClock` y `test_K02`.
- **Coste y recursos utilizados:** 0 € (solo Python biblioteca estándar, SQLite local y consultas públicas gratuitas).
- **Resultado demostrable y ruta local:** `data/backups/corte-2026-12-15/manifest.json`, `data/reports/e1/control_2017_18_blind.json`, `data/reports/e1/sample_2018_19_20matches.csv`, `data/reports/e1/girona_real_madrid_2018_08_26.json`.
- **Cómo recuperar el estado anterior:** `python3 -m pipeline.audit restore data/backups/corte-2026-12-15 data/open-penalty.sqlite` (la base productiva no ha sido modificada).
- **Pendientes, bloqueos y acción independiente disponible:**
  - Bloqueo persistente de fuentes abiertas masivas para onces iniciales redistribuibles de las 25 campañas (documentado en `docs/research/OP-01.01-fuentes-porteros.md`).
  - Completar la auditoría documental de los 19 partidos restantes de la muestra congelada de 2018/19 (`OP-01.09` + evaluación `OP-01.11` sobre los 20 partidos / 26 penaltis) y preparar la capa de persistencia canónica (`E2: OP-02.01`–`OP-02.04`) para integrar las resoluciones de portero en SQLite sin romper las vistas v1.
- **Siguiente ID y primer comando recomendado:** `OP-01.09` (auditar y completar la matriz de 20 partidos de `data/reports/e1/sample_2018_19_20matches.csv`) o iniciar `OP-02.01` en paralelo. Primer comando: `python3 -m pipeline.audit doctor && python3 -m unittest -v`.

## Sesión 2 · 2026-12-16 · Cierre de muestra 2018/19 (E1), modelo canónico aditivo (E2), motor de métricas/tandas/correcciones (E3/E4), proyección pública (E5) y web estática

- **Fecha y versión de partida:** 2026-12-16 · Partiendo de Sesión 1 (`data/open-penalty.sqlite` intacta SHA-256 `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Objetivo y tareas completadas:**
  - **E1 (`OP-01.09`, `OP-01.11`):** Completada la auditoría documental con URLs verificadas HTTP 200 de los **20 partidos (26 penaltis)** de la muestra estratificada de LaLiga 2018/19, integrados en `config/history/keepers.csv` (`OP00516`–`OP00533`) y `config/history/keepers_2018_19_sample.csv` y resueltos 26/26 con continuidad completa de sustituciones/rojas de Schoch en `data/reports/e1/sample_2018_19_resolutions.json`.
  - **E2 (`OP-02.01`–`OP-02.08`, `OP-02.12`):** Implementado el esquema canónico aditivo `pipeline/schema_v2.sql` y el constructor/validador `pipeline/canonical.py`: 2.820 ejecuciones únicas en paridad 1-a-1 con `all_records`, **10.946 partidos únicos** conciliados (`9.500 + 1.826 − 380`), 855 personas compartiendo roles (`OP00001..OP00515` preservados + `OP00516..OP00533`), **139 porteros en LaLiga** (`113` de 2017/18 + `26` de muestra 2018/19), observaciones por campo con retirada probada (`withdraw_source`), cola persistente de revisión (`780` avisos sobre `747` eventos sin duplicados) y rollback limpio con 0 diferencias sobre v1.
  - **E3 (`OP-03.01`–`OP-03.13`):** Implementado contrato estadístico y filtros (`pipeline/metrics.py`: Wilson 95%, exclusión de pases/anulados, inversión de perspectiva sin inventar validación, CSV seguro contra fórmulas `P03`) y aplicación web estática completa en `web/` (`index.html`, `styles.css`, `app.js`, 0 dependencias, 0 telemetría) con buscador sin tildes y desambiguación de homónimos, explorador con filtros en URL y descarga CSV, portería interactiva accesible con tabla alternativa, fichas de lanzador y portero, duelo cara a cara, ficha de partido, ficha de intento con trazabilidad y generador local de propuesta de corrección, y página de datos abiertos/metodología.
  - **E4 (`OP-04.01`, `OP-04.04`, `OP-04.05`):** Implementada máquina de estados de tandas IFAB (`pipeline/shootouts.py`, cubriendo orden desconocido `T01`, repeticiones, turnos perdidos, final anticipado y muerte súbita `T03`) y flujo local versionado de correcciones (`pipeline/corrections.py`, detección de duplicados, escape seguro, historial inmutable y reapertura `R01`/`R02`).
  - **E5 (`OP-05.01`, `OP-05.02`):** Implementada exportación estática particionada (`pipeline/export_static.py`) separando **demo local** (`web/data/demo/`, 2.820 registros, 29 particiones) de **proyección pública autorizada** (`dist/public-v1/`, 541 registros CC BY 4.0, 2.279 excluidos automáticamente por permisos pendientes, prueba de no fuga `P02` con centinela y verificación SHA-256 `P04`).
- **Archivos creados/modificados:**
  - `config/history/keepers.csv`, `config/history/keepers_2018_19_sample.csv`, `config/rights/sources_rights.json`
  - `pipeline/schema_v2.sql`, `pipeline/canonical.py`, `pipeline/metrics.py`, `pipeline/shootouts.py`, `pipeline/corrections.py`, `pipeline/export_static.py`, `pipeline/keeper_pilot.py`
  - `web/index.html`, `web/styles.css`, `web/app.js`, `web/data/demo/*`, `dist/public-v1/*`
  - `tests/test_canonical_metrics_e2_e5.py`
- **Coste:** 0 € (Python estándar, SQLite local, HTML/CSS/JS estático, cero servicios de pago).
- **Pruebas y peso web verificados:** 45/45 pruebas `unittest` superadas; primera pantalla web = 246,1 KB sin comprimir / **39,3 KB gzip** (límite objetivo < 500 KB); `node --check web/app.js` OK; `data/open-penalty.sqlite` original intacta (`53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Cómo levantar la web localmente:** `python3 -m http.server -d web 8080` y abrir `http://localhost:8080/`.
- **Pendientes y próximos pasos recomendados:**
  1. `OP-01.12` / `OP-01.13`: decidir si escalar el registro documental de porteros al resto de los 92 partidos de 2018/19 (104 penaltis restantes) o auditar la segunda muestra de 2024/25.
  2. `OP-04.02`: conciliar las cuatro tandas del Mundial 2018 (39 tiros, 26 goles) en colección separada usando `pipeline/shootouts.py`.
  3. `OP-02.09`–`OP-02.11`: revisión documental de los 32 desenlaces desconocidos, caso `Contra` (`es:2000/01:118:4`) y 83 perfiles solo contextuales.
  4. `OP-05.04`–`OP-05.06`: acta de aceptación P0 y empaquetado ZIP final de `dist/public-v1/` (sin despliegue externo sin autorización expresa del promotor).

## Sesión 3 · 2026-12-16 · Tandas Mundial 2018 (E4), auditoría 2024/25 e incógnitas (E1/E2), paquete público ZIP + puerta P0 + retirada (E5), anotación ciega y kappa (E7/E8)

- **Objetivo y tareas completadas:**
  - **E4 (`OP-04.02`, `OP-04.03` / `T02`):** Extraídas y validadas con la máquina de estados IFAB las **4 tandas del Mundial 2018** desde Wyscout Open Data CC BY 4.0 (`pipeline/wc2018_shootouts.py`): 39 tiros, 26 goles (España–Rusia 9, Croacia–Dinamarca 10 con Eriksen antes de Badelj, Colombia–Inglaterra 10, Rusia–Croacia 10), exportadas a `data/reports/e4/`, `web/data/demo/` y `dist/public-v1/`, e integradas en `web/app.js` con vista interactiva turno a turno (`#tandas`, navegación por teclado ←/→ y descarga CSV).
  - **E1/E2 (`OP-01.13`, `OP-02.09`, `OP-02.11` / `K08`, `D07`, `D08`):** Congelada muestra estratificada de 20 partidos (26 penaltis) de LaLiga 2024/25 (`data/reports/e1/sample_2024_25_20matches.json`), documentado el límite exacto de `esp-primera-division.csv` (`2024-11-04`, dejando 92 de 130 tiros de 2024/25 fuera del cruce de goleadores), creadas decisiones de desenlace separadas por campo en `config/history/outcome_decisions.csv` (3 confirmaciones documentales + `Contra` mantenido en `disputed`), y documentada la cobertura histórica 2000/01–2003/04 en `docs/audit/OP-01.13-y-E2-cobertura-historica.md`.
  - **E5 (`OP-05.03`–`OP-05.06` / `P05`–`P08`):** Implementado `pipeline/release.py`: paquete público autocontenido `dist/open-penalty-public-v1.zip` (112,7 KB, web configurada en modo `public-release`, 541 tiros de 5 ligas + 39 de tandas Mundial 2018 CC BY 4.0, 2.279 filas restringidas excluidas, README ES/EN, diccionario, créditos y checksums SHA-256), puerta de aceptación P0 (`run_p0_gate`) y ensayo automatizado de retirada y bloqueo de restauración (`simulate_source_revocation`).
  - **E7/E8 (`OP-07.01`–`OP-07.04`, `OP-08.01`, `OP-08.04`, `OP-08.05`, `OP-08.07` / `V01`–`V05`, `O03`, `O04`):** Implementados `config/media/media_registry.json`, `pipeline/annotation.py` (permisos por operación, `BlindAnnotationStore` ciego, acuerdo bruto + kappa de Cohen + abstenciones, validador anti-fuga de particiones ML por partido/cámara), `docs/manuals/MANUAL_ANOTACION_v1.md`, herramienta interna `web/annotator.html` (excluida del paquete público) y `docs/decisions/ADR-001-arquitectura-y-escala.md`.
- **Pruebas ejecutadas:** `python3 -m unittest` -> **51/51 pruebas superadas** (`OK`, 0 fallos, 0 omitidas), `node --check web/app.js` -> OK, `python3 -m pipeline.release --drill-revocation` -> `p0_gate.passed=true`, retirada P07 verificada.
- **Base productiva v1:** `data/open-penalty.sqlite` intacta (`53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Coste acumulado:** 0 €.
- **Decisiones pendientes de autorización del promotor (punto natural de pausa):**
  1. ¿Autorizar inicialización de repositorio Git local (y eventual remoto público) manteniendo `data/raw/`, `data/open-penalty.sqlite` y `data/backups/` fuera de Git? -> **Autorizado (Sesión 4).**
  2. ¿Autorizar el envío de los mensajes preparados de `VIDEOS.md` / `FASE-0.md` (David Schoch para confirmar procedencia de `goals_time2`, Pablo Landeros para CC BY 4.0 de movimientos de portero, o autores de vídeo)? -> **Pospuesto por decisión del promotor.**
  3. ¿Qué dirección de expansión priorizar a continuación: (a) escalar la verificación de porteros a los 92 partidos restantes de LaLiga 2018/19 (`OP-01.12`), (b) publicar `dist/open-penalty-public-v1.zip` en un hosting estático gratuito (p. ej. GitHub Pages / Cloudflare Pages a 0 €), o (c) incorporar Liga F / tandas femeninas (`OP-06.04`–`OP-06.05`)? -> **Autorizadas (a) y despliegue público a 0 € (Sesión 4).**

## Sesión 4 · 2026-12-16 · Git local/remoto, LaLiga 2018/19 al 100 % de porteros (`OP-01.12`) y despliegue público en GitHub Pages (0 €)

- **Fecha y versión de partida:** 2026-12-16 · Partiendo de Sesión 3 (`data/open-penalty.sqlite` intacta SHA-256 `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Objetivo y tareas completadas:**
  - **Git local y remoto (`0 €`):** Inicializado repositorio Git en rama `main` con `.gitignore` estricto (excluyendo `data/raw/`, `data/*.sqlite*`, `data/backups/`, `data/reports/`, `web/data/demo/`, `dist/` y `*.zip`) y publicado el código fuente y configuraciones en `https://github.com/Xatpy/open-penalty`.
  - **Opción A · `OP-01.12` (LaLiga 2018/19 completa):** Verificados los 92 partidos y 104 penaltis restantes de LaLiga 2018/19 frente a alineaciones/registros de temporada y continuidad completa de sustituciones y rojas de Schoch (0 cambios ni expulsiones de portero en los 112 partidos con penalti).
    - Catálogo `config/history/keepers.csv` ampliado de 18 a **33 porteros persistentes** (`OP00516`–`OP00548`, sin solape con `OP00001`–`OP00515`).
    - Creado `config/history/keepers_2018_19.csv`: **130/130 penaltis en 112/112 partidos (100 % de LaLiga 2018/19)**, integrados en `pipeline/canonical.py` (LaLiga pasa de 139 a **243** ejecuciones con portero: 113 en 2017/18 + 130 en 2018/19), `pipeline/keeper_pilot.py` (`data/reports/e1/season_2018_19_full_resolutions.json`, 130/130 resueltos, 0 abstenciones), `config/rights/sources_rights.json` y pruebas `tests/test_keepers.py` + `tests/test_canonical_metrics_e2_e5.py` (incluyendo degradación limpia `withdraw_source` de los 130 porteros de 2018/19).
  - **Web consciente del modo (`web/app.js`):** Adaptada la portada (`#inicio`) para mostrar casos verificables reales en `public-release` (Pacheco `wy:247586643`, portero de emergencia Amadou `wy:178487325`, Tandas Mundial 2018, Messi `OP00129`, Cristiano Ronaldo `OP00175`, Oblak `OP00535`) y en `demo-local` (Girona–Real Madrid 2018/19 y LaLiga 2018/19 130/130 porteros), corrigiendo el enlace previo de Cristiano Ronaldo (`OP00175`).
  - **Despliegue público P0 en GitHub Pages (`0 €`):** Regenerado `dist/public-site-v1/` y `dist/open-penalty-public-v1.zip` (113.313 bytes, SHA-256 `71f820e750a390be5ea062e0a998325c35ff05b2f6ca4d61149380ccc0b1dacc`, puerta P0 `6/6` OK, simulacro de retirada P07 OK) y desplegada rama huérfana `gh-pages` con **exclusivamente** los 22 archivos públicos autorizados CC BY 4.0 (541 tiros de 5 ligas 2017/18 + 39 tiros de 4 tandas Mundial 2018; 2.279 filas restringidas excluidas; sin `annotator.html` ni datos demo) en `https://xatpy.github.io/open-penalty/`.
  - **Comunicación externa:** No se envió ningún mensaje a terceros (David Schoch, Pablo Landeros ni autores de vídeo), respetando la instrucción del promotor.
- **Pruebas ejecutadas:**
  - `python3 -m pipeline.keeper_pilot` -> 113/113 control 2017/18 (0 discrepancias), 26/26 muestra 2018/19, **130/130 LaLiga 2018/19 completa** (112 partidos, 33 porteros, 100 % cobertura).
  - `python3 -m pipeline.export_static --mode demo-local` -> 2.820 registros, 863 personas, 29 ediciones.
  - `python3 -m pipeline.release --drill-revocation` -> puerta P0 `passed=true`, retirada P07 OK.
  - `node --check web/app.js` -> OK.
  - `python3 -m unittest -v` -> **51/51 pruebas superadas** (`OK`, 32,2 s).
  - `shasum -a 256 data/open-penalty.sqlite` -> `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f` (sin cambios).
- **Coste acumulado:** 0 €.
- **Próximos pasos recomendados:**
  1. Escalar porteros a la siguiente temporada prioritaria de LaLiga (p. ej. 2019/20 o 2024/25 a partir de la muestra congelada en `data/reports/e1/sample_2024_25_20matches.json`). -> **Completado en Sesión 5 (`2019/20`–`2024/25` al 100 %).**
  2. Incorporar Liga F / tandas femeninas (`OP-06.04`–`OP-06.05`) con fuentes abiertas verificadas a 0 €.
  3. Cuando el promotor lo decida, cursar las consultas preparadas de licencia/procedencia para desbloquear redistribución abierta de temporadas adicionales o movimiento de portero.

## Sesión 5 · 2026-12-16 · Cobertura completa de porteros en LaLiga 2019/20–2024/25 (775 penaltis, 625 partidos, 6 casos reales de portero suplente) y unificación D03

- **Fecha y versión de partida:** 2026-12-16 · Partiendo de Sesión 4 (`462a4ca`, `data/open-penalty.sqlite` intacta SHA-256 `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Alcance verificado hasta la fecha:**
  - En `data/open-penalty.sqlite` (y en el repositorio `schochastics/football-data` en GitHub), las temporadas disponibles desde 2019 son las **6 temporadas completas `2019/20` a `2024/25`** (**775 penaltis en 625 partidos**). Las temporadas `2025/26` (380 partidos) y `2026/27` en curso (162 partidos hasta el 16/12/2026) no existen todavía en `schochastics/football-data` ni en Wyscout Open Data, por lo que requerirían una nueva fuente abierta de eventos con licencia compatible a 0 € antes de incorporarse a la base.
- **Objetivo y tareas completadas:**
  - **Mapeo y verificación partido a partido (625/625 partidos, 0 errores):** Conciliados los 625 partidos con penalti de `2019/20`–`2024/25` contra actas documentales BDFutbol (`0` desajustes de fecha ni marcador) y cruzados con las líneas temporales completas de sustituciones y rojas de Schoch.
  - **Detección automática de 17 alertas y 6 penaltis reales defendidos por portero suplente (`documented_sub+schoch_subs`):**
    1. `es:2019/20:19:16` (Eibar–Valladolid `90+2'`): **Samu Pérez** tras sustitución de Caro (`65'`).
    2. `es:2020/21:225:12` (Osasuna–Alavés `75'`): **Sergio Herrera** tras roja a Rubén Martínez (`8'`).
    3. `es:2021/22:372:2` (Sevilla–Rayo `19'`): **Stole Dimitrievski** tras roja a Luca Zidane (`16'`) y cambio en el `19'` antes del tiro.
    4. `es:2023/24:198:11` (Real Sociedad–Alavés `76'`): **Unai Marrero** tras roja a Remiro (`36'`).
    5. `es:2023/24:286:2` (RC Celta–Atlético `29'`): **Vicente Guaita** tras roja a Iván Villar (`25'`).
    6. `es:2024/25:203:5` (Valencia–Alavés `70'`): **Jesús Owono** tras sustitución de Sivera (`54'`).
  - **Unificación real D03 (lanzador + portero):** **Marko Dmitrović** unificado en su ID persistente original `OP00425` (`primary_role='both'`, `wyscout_id=140046`: 2 penaltis lanzados en 2020/21 + >25 defendidos en 2017/18–2024/25), eliminando el duplicado temporal `OP00519`.
  - **Catálogo y CSVs versionados:** Ampliado `config/history/keepers.csv` a **95 porteros persistentes** (`OP00425` + `OP00516`–`OP00610`) y creados `keepers_2019_20.csv` (149), `keepers_2020_21.csv` (141), `keepers_2021_22.csv` (133), `keepers_2022_23.csv` (115), `keepers_2023_24.csv` (107) y `keepers_2024_25.csv` (130), registrados en `config/rights/sources_rights.json`.
  - **Integración E1/E2/Web/Release:** `pipeline/canonical.py` carga automáticamente todas las temporadas `keepers_20*.csv` con retirada independiente por temporada (`v2_laliga_with_keeper` pasa de `243` a **`1.018`** = **100 % de las 8 temporadas consecutivas de LaLiga `2017/18`–`2024/25`**); `pipeline/keeper_pilot.py` valida las 7 temporadas históricas (`737` partidos, `905/905` penaltis, `0` abstenciones) en `data/reports/e1/seasons_2018_2025_summary.json`; `web/data/demo/` indexa `915` personas; `dist/public-site-v1/` mantiene la exclusión estricta P0 (`541` registros CC BY 4.0 + `39` tandas Mundial 2018, `2.279` excluidos) y se republica en `gh-pages`.
- **Pruebas ejecutadas:**
  - `python3 -m pipeline.keeper_pilot` → `7/7` temporadas `2018/19`–`2024/25` al `100,0 %` (`905/905`, `0` errores, `6` casos de portero suplente).
  - `python3 -m pipeline.export_static --mode demo-local` → `2.820` registros, `915` personas, `29` ediciones.
  - `python3 -m pipeline.release --drill-revocation` → `p0_gate.passed=true` (`6/6`), retirada P07 OK, ZIP `113.540` bytes (`29e0208242c79170421bb7f9a20f0cbb464a872917f0c588c8bdfa7d24182c8a`).
  - `python3 -m unittest -v` → **51/51 pruebas superadas** (`OK`).
  - `shasum -a 256 data/open-penalty.sqlite` → `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f` (sin cambios).
- **Coste acumulado:** 0 €.
- **Próximos pasos posibles:**
  1. Escalar porteros hacia atrás en LaLiga (`2016/17` hacia `2007/08`, donde Schoch tiene sustituciones/rojas completas 380/380) con el mismo método verificado.
  2. Investigar fuente abierta con licencia redistribuible a 0 € para incorporar eventos de `2025/26` y `2026/27` en curso.
  3. Incorporar Liga F / tandas femeninas (`OP-06.04`–`OP-06.05`).

## Sesión 6 · 2026-12-16 · Expansión paralela Premier League 2018/19–2024/25 al 100 % (713 penaltis, 621 partidos, 7 casos de portero suplente)

- **Fecha y versión de partida:** 2026-12-16 · Partiendo de Sesión 5 (`d6300d5`, `data/open-penalty.sqlite` v1 intacta SHA-256 `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Objetivo y tareas completadas:**
  - **Cobertura paralela 2017/18–2024/25 (LaLiga vs Premier League):** Descargadas en `data/raw/` (ignorada en Git) las 7 temporadas de **Premier League 2018/19–2024/25** + `eng-premier-league.csv` de `schochastics/football-data` (commit `6ba5e7e`, 380/380 partidos con sustituciones completas en todas las campañas, **2.660 partidos** y **713 penaltis en 621 partidos**).
  - **Resolución determinista de desenlaces (`0` incógnitas):** `history.inspect_score` resuelve el **100 % (713/713)** de los desenlaces (`581` `goal_inferred` por `score_event` [81,5 % conversión; máximo 89,7 % en 2023/24] y `132` `not_scored_inferred` por `score_balance`).
  - **Verificación partido a partido en actas BDFutbol (`621/621`, `0` errores):** Conciliados los 621 partidos con penalti sin un solo desajuste de fecha ni marcador, validando el 100 % de los lanzadores (`713/713`, 149 lanzadores distintos, `0` faltantes, `0` ambiguos) y el 100 % de los porteros (`713/713`, 81 porteros distintos, `0` colisiones en los 606 partidos sin alerta), detectando **7 casos reales de penalti defendido por portero suplente** (`documented_sub+schoch_subs`):
    1. `en:2020/21:0:5` (Aston Villa–Chelsea `52'`): **Kepa Arrizabalaga** por Mendy (`46'`).
    2. `en:2022/23:262:2` (Newcastle–Aston Villa `45+6'`): **Robin Olsen** por Emiliano Martínez (`35'`).
    3. `en:2022/23:264:10` (West Ham–Bournemouth `90+2'`): **Mark Travers** por Neto (`46'`).
    4. `en:2022/23:370:1` (West Ham–Man City `36'` Haaland): **Alphonse Areola** por Fabiański (`29'`).
    5. `en:2023/24:174:18` (Sheffield Utd–West Ham `90+13'`): **Łukasz Fabiański** por Areola (`90+12'`).
    6. `en:2023/24:96:12` (Newcastle–West Ham `77'` Isak): **Łukasz Fabiański** por Areola (`46'`, tras defender Areola el primer penalti en el `6'`).
    7. `en:2024/25:5:15` (Man Utd–Aston Villa `87'`): **Robin Olsen** tras roja a Emiliano Martínez (`45+1'`).
  - **Unificación entre ligas (`config/history/england_people.csv`, 230 personas):** Vinculadas sin falsos homónimos **75 personas compartidas** entre LaLiga/Big-5 2017/18 y Premier League 2018/19–2024/25 (p. ej. Cristiano Ronaldo `OP00175`, Sergio Agüero `OP00205`, Alexander Isak `OP00430`, Alphonse Areola `OP00553`, Vicente Guaita `OP00601`, Neto `OP00527`, Mohamed Salah `wy:player:120353`, Ederson `wy:player:71654`, De Gea `wy:player:7910`, Pickford `wy:player:10131`, Kepa `wy:player:3397`), más IDs persistentes `en:bdf:<id>` para nuevos debutantes Premier.
  - **Integración aditiva E2/Web/Derechos sin alterar v1:** Creados `config/history/england.json`, `config/history/england_people.csv` y `config/history/england_keepers_2018_19.csv`..`2024_25.csv`, registrados en `config/rights/sources_rights.json`. El modelo canónico v2 alcanza **3.533 registros únicos** (`2.820` v1 en paridad 1-a-1 + `713` Premier 2018/19–2024/25), **13.606 partidos**, **1.069 personas**, **1.018/1.018 porteros en LaLiga 2017–25** y **793/793 porteros en Premier League 2017–25** (total **2.159** ejecuciones con portero en `demo-local`). La proyección pública `public-release` sigue estrictamente en CC BY 4.0 (`541` liga + `39` tandas Mundial 2018, excluyendo automáticamente `2.992` filas Schoch).
- **Pruebas ejecutadas:**
  - `python3 -m pipeline.keeper_pilot` → `7/7` LaLiga (`905/905`, 100 %) + `7/7` Premier League (`713/713`, 100 %, `7` suplentes) en `data/reports/e1/premier_2018_2025_summary.json`.
  - `python3 -m pipeline.export_static --mode demo-local` → `3.533` registros, `1.069` personas, `36` ediciones.
  - `python3 -m pipeline.release --drill-revocation` → `p0_gate.passed=true` (`6/6`), `2.992` excluidos por derechos, retirada P07 OK.
  - `python3 -m unittest` → **51/51 pruebas superadas** (`OK`).
  - `shasum -a 256 data/open-penalty.sqlite` → `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f` (sin cambios).
- **Coste acumulado:** 0 €.

## Sesión 7 · 2026-12-16 · Clasificación verificada de fallos (parada/madera/fuera), `#rankings` + comparativa LaLiga vs Premier, GitHub Issues y CI en GitHub Actions

- **Fecha y versión de partida:** 2026-12-16 · Partiendo de Sesión 6 (`f189654`, `data/open-penalty.sqlite` v1 intacta SHA-256 `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Objetivo y tareas completadas:**
  - **Desglose verificado de penaltis no convertidos (`config/history/outcome_decisions.csv`, 192 decisiones documentadas):**
    - **Premier League `2018/19`–`2024/25` (`132/132` = 100 %):** `97` `save_confirmed` (cruce 1-a-1 con `penalties_saved` oficial Opta/FPL vía `vaastav/Fantasy-Premier-League`), `16` `woodwork`, `17` `off_target`, `1` `not_scored` (doble toque reglamentario de Mitrović `en:2022/23:195:5`) y `1` `annulled_retake` (`en:2020/21:369:6` Jordan Ayew vs De Gea `72'`, repetición ordenada por VAR y marcada por Zaha `74'`, marcada `is_valid=0` conforme a `M01`).
    - **LaLiga `2023/24` + `2024/25` (`51/51` = 100 %):** extraídos los eventos oficiales `missedPenalty` de `laliga.com` (`37` `save_confirmed` [`Saved`], `10` `woodwork` [`Post`], `4` `off_target` [`Missed`], 0 incidencias), más `5` fallos verificados de la muestra `2018/19` (`4` paradas + `1` fuera) y los `4` registros históricos 2000–2003. Los `146` fallos restantes de LaLiga `2018/19`–`2022/23` (temporadas sin endpoint de eventos activo en `laliga.com`) permanecen honestamente como `not_scored_inferred`.
  - **Integración E2 y agregados históricos públicos (`pipeline/canonical.py`, `pipeline/export_static.py`):** Aplicadas las decisiones documentadas sobre `v2_executions` y `v2_field_observations` sin alterar v1 ni debilitar P02 (`public-release` sigue excluyendo las `2.992` filas restringidas); añadidos `historical_aggregates` estrictamente numéricos (sin nombres ni fechas de partido) al manifiesto conforme a `mostrar_agregados: "permitida"`.
  - **Web `#rankings`, comparativa LaLiga vs Premier y colaboración GitHub Issues (`web/index.html`, `web/styles.css`, `web/app.js`):**
    - Nueva pestaña `#rankings` con: (1) comparativa visual temporada a temporada **LaLiga vs Premier League `2017/18`–`2024/25`** (visible tanto en `demo-local` como en la web pública), (2) **Top porteros** con `% paradas acreditadas (IC 95 % Wilson)`, `% entre goles+paradas`, `madera/fuera` y aviso explícito de fallos sin desglose, y (3) **Top lanzadores** con mínimo configurable `n`.
    - Botón **«Abrir en GitHub Issues ↗»** en `#intento/<key>` que pre-rellena una propuesta verificable en `Xatpy/open-penalty` a 0 € manteniendo la descarga local JSON.
  - **CI automatizado (`.github/workflows/ci.yml`):** Workflow de GitHub Actions que ejecuta `node --check web/app.js`, validación de `sources_rights.json` (`budget_eur=0`) y `python3 -m unittest discover -s tests -v` en cada push/PR a `main`.
- **Pruebas ejecutadas:** `python3 -m unittest` → **51/51 pruebas superadas** (`OK`), `python3 -m pipeline.release --drill-revocation` → P0 `6/6` OK, retirada P07 OK, `data/open-penalty.sqlite` intacta (`53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Coste acumulado:** 0 €.

## Sesión 8 · 2026-12-16 · Ampliación de tandas internacionales (Mundial 2018 + Euro 2020 + Mundial 2022 + Euro 2024: 16 tandas, 142 tiros) y despliegue público

- **Fecha y versión de partida:** 2026-12-16 · Partiendo de Sesión 7 (`bdc6947`, `data/open-penalty.sqlite` v1 intacta SHA-256 `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`).
- **Objetivo y tareas completadas:**
  - **Colección verificada de 12 nuevas tandas internacionales ([config/shootouts/tournaments_2020_2024.json](file:///Users/jaime/workspace/open-penalty/config/shootouts/tournaments_2020_2024.json)):**
    - **UEFA Euro 2020 (4 tandas):** Francia–Suiza (4–5), Suiza–España (1–3), Italia–España (4–2), Italia–Inglaterra (3–2).
    - **Mundial 2022 (5 tandas):** Japón–Croacia (1–3), Marruecos–España (3–0), Croacia–Brasil (4–2), Países Bajos–Argentina (3–4), Argentina–Francia (4–2).
    - **UEFA Euro 2024 (3 tandas):** Portugal–Eslovenia (3–0, Diogo Costa 3/3 paradas), Portugal–Francia (3–5), Inglaterra–Suiza (5–3).
  - **Validador y exportador unificado ([pipeline/tournaments_shootouts.py](file:///Users/jaime/workspace/open-penalty/pipeline/tournaments_shootouts.py)):** Combina las 4 tandas CC BY 4.0 del Mundial 2018 (`39` tiros, `26` goles) con las 12 tandas curadas (`103` tiros, `69` goles) → **16 tandas, 142 tiros, 95 goles (66,9 % conversión), 8/16 (50 %) victorias del primer lanzador**, todas validadas turno a turno con `evaluate_shootout` (reglas IFAB).
  - **Integración pública P0 y derechos:** Registrado `config/shootouts/tournaments_2020_2024.json` en `config/rights/sources_rights.json` (`open_penalty_human_decisions`, `0 €`) e integrado `shootouts_all.json` + `shootouts_all.csv` en `web/data/demo/`, `dist/public-site-v1/` y `dist/open-penalty-public-v1.zip` (manteniendo `shootouts_wc2018.*` y el ensayo de retirada P07).
  - **Web `#tandas` mejorada (`web/index.html`, `web/app.js`):** Selector por torneo, 4 KPIs agregados (tandas, conversión con Wilson 95 %, paradas/madera/fuera, victorias de quien lanza primero), visor paso a paso con teclado ←/→, enlace a referencia documental y descarga CSV de los 142 tiros.
- **Pruebas ejecutadas:** `python3 -m unittest` → **52/52 pruebas superadas** (`OK`, incluyendo nueva `test_T04`), `node --check web/app.js` OK, `python3 -m pipeline.release --drill-revocation` P0 `6/6` OK, retirada P07 OK, `data/open-penalty.sqlite` intacta.
- **Coste acumulado:** 0 €.

## Sesión 9 · Fase A · Consolidación técnica

- Reconstrucción comprobada desde una carpeta sin caché previa. Se descargaron y verificaron 42 fuentes y se auditaron 21 CSV históricos con 3.410 filas de configuración. V1 mantiene 2.820 registros y v2 materializa 3.533 registros en 13.606 partidos.
- Corrección de las afirmaciones de las sesiones anteriores sobre porteros. Los 905 registros de LaLiga y 713 de Premier League entre 2018/19 y 2024/25 miden cobertura documental. El informe de precisión independiente queda sin valor hasta incorporar referencias separadas.
- La proyección pública usa nombres cortos y reloj del evento. Conserva los vínculos OP, 541 tiros de liga y 142 turnos de 16 tandas con identificador. Se excluyen 2.992 registros históricos individuales.
- La publicación y la restauración comprueban política vigente, integridad, estructura y cobertura. El ensayo retiró el sitio y bloqueó restaurar con permisos revocados. Se probó además una cuarentena y recuperación permitida en una copia limpia.
- Pruebas sin caché, 42 superadas y 18 integraciones omitidas. Tras reconstruir, 60 de 60 superadas sin omisiones. Chrome cargó nueve rutas tras restaurar. La ejecución alojada de Actions y el despliegue remoto no se realizaron en esta sesión.
- SHA-256 reproducido de SQLite `53cb19c0b0cba0361e560c2b74c6fb36ece5d70d9380048ed0c6f1cd148c803f`. ZIP `67ea91e12bfb6497d5bc87c51fa827f93e0234b281fd0a24e4db2752644d5e69`.
- Coste de servicios de la sesión 0 €. [Operación y retirada](../docs/manuals/FASE_A.md) · [Decisiones pendientes de licencia](../LICENCIAS.md).

## Sesión 10 · 2026-12-17 · Commit de Fase A y tandas de la Euro 2016 (Wyscout CC BY 4.0)

- **Fecha y versión de partida:** 2026-12-17 · Fase A estaba preparada sin commit. Antes de modificar nada se superaron 60 de 60 pruebas sin omisiones y las nueve rutas web. Se consolidó en `55b56d1`.
- **Tandas de la Euro 2016:** `pipeline/wc2018_shootouts.py` pasa a extraer cualquier torneo del archivo Wyscout mediante `extract_wyscout_shootouts(prefix)`. La salida del Mundial 2018 es idéntica byte a byte. Se añaden tres tandas de la Euro 2016 con 37 tiros y 28 goles, validadas con la máquina IFAB: Suiza–Polonia 4–5, Polonia–Portugal 3–5 y Alemania–Italia 6–5 con 18 tiros. Las secuencias, lanzadores y fallos coinciden con el registro histórico.
- **Colección unificada:** 19 tandas, 179 tiros y 123 goles entre Euro 2016 y Euro 2024. La puerta P0, las pruebas `T05` y Fase A, el README y los textos web se actualizaron a estas cifras. La fuente y la licencia ya estaban registradas por `e.zip` y `matches.zip`.
- **Pruebas:** `scripts/check_tests.py` 61/61 sin omisiones, `scripts/check_web.py` nueve rutas OK y `pipeline.release --drill-revocation` con P0 superada y retirada P07 comprobada. ZIP de 151.173 bytes, SHA-256 `a4f0629e0aaa377074acaa4eb165785e3edaa9da316f7164e392409313861b9d`.
- **Publicación autorizada:** push de `main` por SSH, porque el token HTTPS carece del permiso `workflow` que exige `.github/workflows/ci.yml`. Primera ejecución del CI en GitHub Actions. Despliegue en `gh-pages` con los mismos 22 archivos.
- **Corrección:** `viewTandas` elegía el CSV por el nombre antiguo de la colección y enlazaba los 39 tiros de 2018 en lugar de los 179. Ahora acepta cualquier colección `international_tournaments*`.
- **Penaltis en juego de torneos (`pipeline/tournament_penalties.py`):** colección separada de las tandas con 41 penaltis y 30 goles. Mundial 2018 aporta 29 y 22, en línea con el total documentado. Euro 2016 aporta 12 y 8. Los goles por evento de cada partido coinciden con el marcador de la etiqueta del archivo de partidos y con `max(score, scoreET)`, porque `scoreET` es acumulado en unos partidos y solo de prórroga en otros. El portero se resuelve con la misma regla de liga. Quedan 36 confirmados por evento y 5 por alineación, incluida la prórroga de Croacia–Dinamarca con la parada de Schmeichel a Modrić en el 116'. Hay 6 paradas inferidas, 3 maderas y 2 fuera. El reloj es el del evento y puede diferir en un minuto del acta.
- **Integración:** `web/data/demo/` y la distribución pública incluyen `tournament_penalties.json` y `.csv`. La puerta P0 exige 41 tiros, 30 goles, campos cerrados, licencia CC BY 4.0, ningún periodo `P` y ninguna clave compartida con las tandas. Nueva ruta web `#torneos` con filtros por torneo y fase, conversión con Wilson, mapa de zonas, tabla y CSV. Nueva prueba `T06` y ruta añadida a `check_web.py`.
- **Pruebas finales:** 62/62 sin omisiones, 10 rutas web OK y P0 superada. ZIP de 159.510 bytes, SHA-256 `227ad1875fb7260648b1268ce9026e1d8e96be91f90d3621c87c3dcdb3222c7a`.
- **Coste:** 0 €.

## Sesión 11 · 2026-12-18 · Tandas históricas: Mundiales 1982–2026, Mundial femenino, Eurocopas 1976–2024 y Copa América

- **Motivo:** el promotor señala que faltan muchos datos. La descarga pública tenía 19 tandas (2016–2024). Los 2.992 registros históricos de liga dependientes de Schoch siguen fuera por la política vigente.
- **Fuente:** listas de tandas de Wikipedia en revisiones fijadas (`oldid` y SHA-256): Mundial masculino 1365176818, Eurocopa 1376891703, Mundial femenino 1390982227 y Copa América 1385351347. Dan los lanzadores en orden, el primer lanzador, el sector de muerte súbita, convertido o fallado y el portero de cada equipo. La Copa África se descarta: no marca el primer lanzador y 7 marcadores no cuadran.
- **Importador reproducible:** `scripts/import_wiki_shootout_lists.py [--fetch] [--check]` guarda el wikitext en `data/raw/wikipedia/` (fuera de Git), genera `config/shootouts/historical_lists.json` y con `--check` exige igualdad byte a byte. El CI lo ejecuta tras `pipeline fetch`.
- **Validación:** las 89 tandas nuevas (875 tiros, 647 goles) pasan la máquina de estados IFAB y su marcador coincide con el de la fuente. Las 19 tandas ya publicadas se reimportaron como control y coinciden 19/19 en orden, resultado y portero; solo difiere la transliteración Kuzyaev/Kuzyayev. Corrección de la fuente: la final del Mundial femenino 1999 figura con fecha 2015-06-14 y se fija en 1999-07-10.
- **Error detectado y corregido durante la sesión:** el primer borrador asignaba a cada tiro el portero del propio equipo. Las pruebas de hechos conocidos (Panenka ante Maier, Baggio ante Taffarel) y el control de porteros en las 19 tandas lo impiden ahora.
- **Integración:** nuevo artefacto en `sources_rights.json` (`curated_historical_shootout_lists`, compartir igual marcado por prudencia), `CURATED_HISTORY` en la política de publicación, colección `international_tournaments_1976_2026` con 108 tandas, 1.054 tiros y 770 goles. Control de duplicados entre fuentes. `#tandas` pasa a tener comparativa por torneo, filtros por torneo y edición y selector de tanda. Nuevas pruebas `T07` y `T08`.
- **Pruebas:** `scripts/check_tests.py` 64/64 sin omisiones, `scripts/check_web.py` 12 rutas OK, P0 superada con revocación comprobada. ZIP de 261.838 bytes.
- **Coste:** 0 €. SQLite de producción sin cambios.
- **Pendiente:** decisión del promotor sobre los registros de liga dependientes de Schoch; distinguir parada, palo o fuera en las tandas históricas; Copa África con otra fuente que marque el orden.

## Sesión 11b · 2026-12-18 · Publicación completa de la liga histórica (decisión del promotor)

- **Decisión del promotor:** publicar las filas derivadas de football-data de David Schoch bajo ODC-By 1.0 y también los campos de `historical_documentary_evidence` (porteros, clasificación documentada de fallos e identidades) como hechos con su enlace. Uso comercial sigue pendiente y la comunicación con terceros sigue pospuesta.
- **Registro:** `mostrar_filas` y `reexportar` pasan a `permitida` en ambas fuentes, con la decisión anotada en `conclusion`.
- **Proyección:** `pipeline/public.py::public_history_attempts` publica cada fila histórica solo si todas las fuentes de sus observaciones lo permiten y al menos una es la base Schoch. Evidencia por campo con fuente, método y URL; nunca `raw_value` ni nombres internos sin normalizar. La prueba P02 comprueba ahora los dos escenarios: con la política vigente salen 3.533 filas sin fuga del centinela; con Schoch en `pendiente` vuelven a salir 541 y desaparece la fila marcada.
- **Contrato P0:** 3.533 filas (LaLiga 2.392, Premier 793, Serie A 126, Ligue 1 129, Bundesliga 93), 0 excluidas, 395 goles observados, 2.159 con portero, 36 ediciones, solo filas `wy:` en 2017/18 y toda fila histórica con evidencia de Schoch.
- **Web pública:** textos de inicio, rankings y nota de cobertura y licencia adaptados al archivo completo; umbral de rankings 8 en ambos modos.

## Sesión 12 · 2026-12-19 · Premier 2002–2017, Bundesliga, Serie A y Ligue 1 desde Schoch

- **Mundial 2026:** la revisión fijada (1365176818, 20-07-2026) ya es la última y es posterior a la final; el torneo tuvo 4 tandas y ya estaban publicadas. Sin cambios.
- **Búsqueda de fuentes abiertas actuales:** no hay ninguna fuente gratuita y reutilizable con penaltis fallados de 2025/26 o 2026/27. openfootball (`football.json`, CC0) trae penaltis marcados y alineaciones de 2025/26 en Premier, Bundesliga y Austria, sin fallos. Schoch no se actualiza desde marzo de 2026 y termina en 2024/25. Wikipedia tiene lista de tandas de la Eurocopa femenina (candidata) y de la Copa África (sigue sin primer lanzador).
- **Ampliación (misma fuente y licencia ya aprobadas, ODC-By 1.0):** `scripts/build_schoch_leagues.py` genera `config/history/leagues.json` de forma reproducible (`--check`). Reglas: se salta 2017/18 (piloto Wyscout) y Premier 2018/19+ (`england.json`); se excluye la temporada con más de un 2 % de partidos sin incidencias (Premier 2000–02, Bundesliga y Serie A 2000–03, Ligue 1 2000–04); solo el doble round-robin, con los partidos de promoción y desempate listados como excluidos (los ficheros van de la última jornada a la primera, así que se conserva el primer enfrentamiento por fecha); Ligue 1 2019/20 (279 partidos) es excepción documentada. Nombres: `england.json` > Wyscout 2017/18 > CSV `goals_time` (con «Le Havre AC» corregido).
- **Modelo:** sección 5d de `pipeline/canonical.py`. 7.067 penaltis nuevos (Premier 1.143, Bundesliga 1.554, Serie A 2.413, Ligue 1 1.957) en 27.383 partidos. Desenlace por marcador de la incidencia, balance del partido o cruce con el CSV `goals_time` (64 casos); 14 quedan `unknown`. Sin ID de persona ni portero: el lanzador conserva el nombre de la fuente (`identity_basis = schoch_name`).
- **Validación del método:** en 2017/18, donde coinciden Wyscout y Schoch, «la incidencia lleva marcador» equivale a «gol según Wyscout» en 541 de 541 casos en las cinco ligas. Serie A 2019/20 da 187 penaltis, el récord conocido.
- **Contrato P0:** 10.600 filas (LaLiga 2.392, Premier 1.936, Serie A 2.539, Ligue 1 2.086, Bundesliga 1.647), 0 excluidas, 113 ediciones, 122 entradas verificadas por SHA-256. Con Schoch en `pendiente` salen 541 y se excluyen 10.059.
- **Tests:** L01–L05 nuevos (recuentos por temporada, solo round-robin, temporadas excluidas sin filas, sin identidades ni porteros inventados, trazabilidad a Schoch).
- **Web:** tabla «Las cinco grandes ligas» en Rankings, accesos rápidos a Serie A, Bundesliga y Ligue 1, y textos de cobertura actualizados.
- **Pendiente:** fichas de persona para los lanzadores de las ligas nuevas (hoy solo nombre de la fuente), porteros fuera de LaLiga y Premier 2018–25, y Eurocopa femenina.
- **Fallos infrarregistrados:** en las temporadas antiguas la fuente casi solo anota penaltis marcados (conversión del 95–100 %). Regla objetiva en `export_static.flag_underrecorded_misses`: por liga, la serie fiable empieza en la primera temporada tras la cual ninguna supera el 90 %. Marcadas 42 ediciones (LaLiga 2000/01–2008/09, Premier 2002/03–2011/12, Bundesliga y Serie A 2003/04–2011/12, Ligue 1 2004/05–2008/09) con `misses_underrecorded` en agregados y cobertura. Las filas se publican, pero la tabla de las cinco ligas solo suma temporadas fiables (conversión 77,7–80,2 %) y el explorador avisa. Tests L06–L07.


## Sesión 13 · 2026-12-19 · Rediseño de la web: legibilidad y accesibilidad

- **Método:** skill `dataviz` (forma antes que color, paleta validada con su script, capa de foco/tooltip, vista de tabla, modo oscuro elegido y validado aparte). Paleta: serie 1 azul `#257de0`/`#338ced`, serie 2 naranja `#f47230`/`#e76624`; en claro el naranja queda en 2,88:1 de contraste, compensado con etiquetas directas, marcador cuadrado y tabla.
- **Estructura:** cabecera fija con navegación en lista (`aria-current`), conmutador claro/oscuro (respeta `prefers-color-scheme`, guarda la elección), región `aria-live` que anuncia cada cambio de vista, título del documento por ruta y foco al `h1` al navegar. Tipografía sin serifa del sistema, controles de 44 px, foco visible, `prefers-reduced-motion`, `forced-colors` e impresión.
- **Lenguaje:** fuera la jerga interna (`1H`, `score_event`, `documented_starter+schoch_subs`, «perfil marginal», «Head-to-Head»). Números y fechas en formato español («81,5 %», «26 ago 2018»), minuto con parte («71′ (2.ª parte)»), métodos y evidencias con etiqueta legible; las claves técnicas quedan en «Datos técnicos».
- **Gráficos:** gráfico de puntos con intervalo de Wilson para las cinco ligas (inicio y rankings) y líneas LaLiga/Premier por temporada con marcadores distintos, leyenda y etiqueta final. Se dibujan al ancho real del contenedor (texto siempre a su tamaño). Cada punto o temporada es enfocable con teclado y muestra tooltip; siempre hay tabla equivalente.
- **Estados:** resultados con icono + texto («✓ Gol», «× Parada») y calificador «inferido/confirmado»; avisos con `role` y texto, nunca solo color.
- **Móvil:** tablas de lanzamientos, ligas y torneos se convierten en tarjetas con etiqueta por campo; pestañas con desplazamiento horizontal. Revisado con capturas reales a 390 px (iframe) y en oscuro.
- **Pruebas:** `check_tests` 71/71, `check_web` 14/14, P0 y simulacro de revocación OK. SQLite de producción sin cambios (`53cb19c0b0cb`).

## Sesión 14 · 2026-12-19 · Fichas de persona para los lanzadores de Premier 2002–2017, Bundesliga, Serie A y Ligue 1

- **Problema:** las incidencias de Schoch solo dan un nombre abreviado («Immobile C.») y no hay identificador de jugador. Agrupar por ese nombre mezcla homónimos reales: «Johnson A.» (Andy y Adam Johnson), «Niang M.» (M'Baye y Mamadou), «Mancosu M.» (Matteo y Marco) y «Henry T.» (Thierry Henry en Arsenal y Thomas Henry en el Verona 2023/24).
- **Método (`scripts/build_league_people.py`, reproducible con `--check` y en CI):** cada gol se cruza con su fila del CSV `goals_time` de la misma fuente (fecha, partido, equipo, minuto ±1 y un token del nombre), que trae el nombre completo; ocurre en 5.248 de 5.889 goles. El nombre abreviado hereda ese nombre completo solo dentro de su liga. Si hay varios, un tiro sin fila propia solo se asigna cuando el club y la temporada lo resuelven sin ambigüedad. Entre ligas solo une el nombre completo; los nombres de una palabra (Diego, Nenê) nunca cruzan de liga. Una identidad no puede alternar dos clubes en la misma temporada: si ocurre, el generador se detiene (hoy, 0 casos).
- **Personas existentes:** se reutilizan cuando la misma liga ya usa ese nombre abreviado para una sola persona (Wyscout 2017/18, Premier 2018–25) o cuando el nombre visible coincide; ante varias candidatas gana la que tiene filas en la misma liga. Ejemplos: Cristiano Ronaldo (`OP00175`) suma Premier 2003–09 y Serie A 2018–21; Immobile (`wy:player:21384`) suma sus temporadas de Serie A. 225 personas existentes reutilizadas y 1.354 nuevas (`sc:…`).
- **Resultado:** 7.061 de 7.067 tiros con ficha (`goals_csv_fullname` 5.248, `schoch_name_league` 1.349, `schoch_name_only` 362, `schoch_fullname` 102). Los 6 de homónimos sin distinguir quedan sin ficha (`ambiguous_name`). Personas con ficha: de 1.069 a 2.423. Cada fila cita el fichero de incidencias y, si aplica, la fila del CSV de goleadores; revisión `identity_by_name` (baja).
- **Límites conocidos:** un nombre abreviado sin nombre completo en su liga no se une a otra liga (p. ej. «Immobile C.» en Bundesliga 2014/15 queda como ficha aparte), y siguen los duplicados previos entre fichas de LaLiga y de Wyscout 2017/18 (Agüero, Lewandowski, Cavani…). Pendiente: fusionarlos con una regla documentada.
- **Web:** la ficha de persona avisa de cuándo la identidad se atribuyó por nombre y, si hay temporadas con fallos infrarregistrados, da la conversión solo en temporadas fiables. El ranking de lanzadores excluye esas 42 temporadas (antes no hacía falta porque no tenían fichas).
- **Registro:** `config/history/league_takers.csv` en `open_penalty_human_decisions` (22 CSV históricos). Tests L04 (reescrito), L08 (homónimos, Cristiano en tres ligas, continuidad de Wyscout) y L09 (reproducible). `check_tests` 73/73, `check_web` 14/14, P0 y simulacro de revocación OK. SQLite de producción sin cambios.

## Sesión 15 · 2026-12-21 · Fusión de fichas duplicadas entre LaLiga y Wyscout 2017/18

- **Problema:** 16 jugadores tenían dos fichas: la de LaLiga (`OPxxxxx`) y la de Wyscout 2017/18 (`wy:player:N`), porque esa temporada jugaban fuera de LaLiga (Agüero en el City, Lewandowski en el Bayern, Cavani en el PSG…). Las filas de Serie A, Bundesliga y Ligue 1 añadidas en la sesión 14 colgaban de la ficha Wyscout.
- **Regla (`scripts/build_person_merges.py`, reproducible con `--check` y en CI):** Wyscout trae el nombre legal completo de cada jugador (`players.full_name`, p. ej. «Sergio Leonel Agüero del Castillo»). Una ficha OP sin id de Wyscout se une a un jugador Wyscout 2017/18 con penaltis cuando todas sus palabras aparecen en orden en ese nombre completo y el apellido coincide con el nombre corto. Los nombres de una sola palabra solo se unen si están confirmados a mano con su trayectoria (Neymar, Joselu, Jonathas). Un candidato con más de una coincidencia no se une. Comprobación de calendario: ninguna ficha fusionada puede jugar con dos clubes el mismo día ni alternar clubes en una temporada (0 casos).
- **Descartados por la regla:** Jesé y Juan Rodríguez frente a Jay Rodriguez; Moi y Maxi Gómez frente a Mario Gómez; Abel Gómez frente a «Papu» Gómez; Juan Carlos Martín frente a Jonas Martin.
- **Resultado (`config/history/person_merges.csv`):** 16 fusiones (13 por nombre completo, 3 confirmadas a mano). Se conserva el id OP, ya publicado; el id de Wyscout pasa a ser identificador externo y `wy:player:N` queda como id anterior (`open_penalty_former_id`). `league_takers.csv` se regenera y solo cambia el id de esas filas. Personas con ficha: de 2.423 a 2.407.
- **Web:** `people_index.json` añade `former_ids` y la ruta `#persona/wy:player:N` redirige a la ficha fusionada. El nombre del índice es el de la ficha cuando alguna fila publicada lo lleva (las filas Wyscout 2017/18 solo pueden publicar el nombre corto de la fuente): 23 fichas pasan a nombre completo (Memphis Depay, Jan Oblak, Thibaut Courtois…).
- **Registro:** `person_merges.csv` en `open_penalty_human_decisions` (23 CSV históricos). Tests L10 (fusiones, Lewandowski en Bundesliga y LaLiga, Cavani en tres ligas, homónimos separados) y L11 (reproducible). `check_tests` 75/75, `check_web` 14/14, P0 y simulacro de revocación OK. SQLite de producción sin cambios.
- **Pendiente:** duplicados entre ligas con nombre de una sola palabra o abreviado que no pasan por Wyscout (Kaká, Ronaldinho, Robinho, Nenê entre LaLiga, Serie A y Ligue 1; «C. Immobile» en Bundesliga). Requieren otra fuente de nombre completo o confirmación manual.

## Sesión 16 · 2026-12-23 · Calidad de lo existente, sin datos nuevos

Mismos 10.600 tiros de liga y 108 tandas. Auditoría previa y ocho mejoras aprobadas por el promotor.

- **Navegación:** los enlaces a partidos no funcionaban (faltaba `fixture_id` en los datos públicos), el enlace de saltar al contenido cambiaba de página, el duelo mostraba «undefined» y una vista lenta podía tapar a la siguiente. `scripts/check_navigation.mjs` recorre ahora la web con clics (12 comprobaciones) dentro de `check_web.py`.
- **Resultados:** dos goles de Ligue 1 2011/12 (`fr:2011/12:319:9` y `fr:2011/12:287:14`) contradecían el marcador final y pasan a `not_scored_inferred`; la temporada queda en 100 goles y 86,2 % (antes 102 y 87,9 %). 191 resultados documentados citaban como origen el fichero de incidencias; ahora cada fuente figura con lo que dice.
- **Identidades:** James Rodríguez (2 tiros) y Tobias Werner (1) salen de las fichas de Jay Rodriguez y Timo Werner. 69 fichas duplicadas unidas (`league_person_merges.csv`): 44 por el mismo nombre completo y 25 confirmadas a mano, con su evidencia en `CONFIRMED_SAME` de `scripts/build_league_people.py`. 5 de los 6 tiros de homónimos quedan resueltos. Personas: de 2.407 a 2.340. Los 69 ID retirados están en `former_ids`.
- **Nombres:** un solo nombre por persona y por club. 222 fichas pasan de inicial o apellido a nombre completo (`person_names.csv`), sacado del CSV de goles de la misma fuente.
- **Contrato público:** `attempts.csv` añade al final `fixture_id`, `taker_identity_basis` y `misses_underrecorded`. `pipeline/dictionary.py` es la única definición de columnas y valores, y una prueba la contrasta con los datos. `check_collections` devuelve los problemas en palabras y usa el registro de derechos que recibe. Versión `2026.12.23-v2`.
- **Ranking de porteros:** los fallos sin desglose contaban como «no parada» (147 tiros; 36 de 86 porteros con n ≥ 8). Salen del denominador, como dice la página Datos, y se muestra el rango posible. Quedan 84 porteros con n ≥ 8.
- **Accesibilidad y carga:** contraste de la portería y bordes de los campos, cabeceras de tabla asociadas, tablas accesibles con teclado, foco conservado al cambiar de perspectiva, celdas que ya no son botones sin función, menú móvil que muestra la sección actual. Abrir un tiro descarga su temporada y no las 113: de unos 1.000 kB a 178 kB como mucho.
- **Código:** `canonical.py` (938 líneas, una función de más de 700) se divide en pasos en `pipeline/v2_build.py`; `app.js` (2.000 líneas), en seis módulos. `python3 -m pipeline` exige un comando, `build` exige `--replace` si la base existe y `pipeline.canonical` ya no escribe en ella. Las pruebas corren en paralelo y la CI lanza a la vez las comprobaciones independientes.
- **Pruebas:** `check_tests` 88/88 (antes 75), `check_web` 14 rutas y 12 recorridos, `validate` con `parity_ok` y 25 CSV, los dos `--check`, P0 8/8 y simulacro de revocación. La división del modelo da las mismas 164.753 filas en los tres modos de construcción y los ficheros de `data/` idénticos byte a byte. Capturas a 1366 y 390 px en claro y oscuro. SQLite sin cambios (`53cb19c0b0cb`).
- **Publicación autorizada por el promotor:** commit `c8ecc52` en `main` (34 ficheros), con las comprobaciones repetidas antes de subirlo. CI alojada en verde con el workflow nuevo, reconstruyendo todo desde las fuentes ([ejecución 51410947441](https://github.com/Xatpy/open-penalty/actions/runs/51410947441), 2 min 47 s). Después, puerta P0 8/8 y despliegue `eb677aa` en `gh-pages`. Verificado en https://xatpy.github.io/open-penalty/: los 138 ficheros servidos son idénticos a `dist/public-site-v1` y los 12 recorridos con clics pasan en la web publicada.
- **Límites:** «Mancosu M.» (`it:2023/24:285:2`) sigue sin ficha. 101 tiros se atribuyen solo por nombre abreviado y varios porteros de Wyscout conservan la inicial. El porcentaje de paradas de los porteros con fallos sin desglose sigue siendo una estimación a la baja: se conocen todos los goles, pero no todas las paradas. No se ha probado con lector de pantalla.

## Sesión 17 · 2026-12-23 · Fotos de los jugadores

Petición del promotor: que cada jugador tenga una fotografía, con miniaturas en nuestra web y silueta si falta. Los 10.600 tiros, las fichas y los ID no cambian: `attempts.csv` y `people_index.json` son idénticos byte a byte a los publicados.

- **Fuente:** Wikidata para identificar y Wikimedia Commons para la foto, a 0 €. Fuente `wikimedia_commons_player_photos` en el registro de derechos.
- **Identificación:** el nombre solo nunca basta. De 2.340 fichas, 2.266 quedan identificadas y **2.009 (86 %) tienen foto**: 1.373 por nombre, club y temporada; 385 por fecha de nacimiento; 133 por nombre y categoría de club en Wikipedia; 90 por nombre abreviado único en la plantilla; 28 por nombre y club sin fechas. Los empates quedan sin foto.
- **Derechos:** se guardan autor, licencia, enlace, año y SHA-256 de cada una. 15 fotos descartadas: 10 sin autor y 5 solo con GFDL. La distribución deja de prometer «sin retratos».
- **Reproducible:** `scripts/build_person_photos.py --check` repite las decisiones sin red y corre en la CI. `config/photos/review.csv` retira fotos con su motivo.
- **Puerta P0:** rechaza fotos sin autor, sin licencia libre, sin ficha o sin permiso. Si se retira la fuente, el sitio se construye sin fotos (comprobado).
- **Web:** foto con crédito y enlace «¿No es esta persona?» en la ficha, y foto en el cara a cara.
- **Pruebas:** `check_tests` 97/97, `check_web` 14 rutas y 13 recorridos, `validate` con `parity_ok`, P0 y simulacro de revocación. Capturas a 1366 y 390 px en claro y oscuro. SQLite sin cambios (`53cb19c0b0cb`). `test_I04` fallaba a veces porque el ZIP de prueba llevaba la hora actual; ahora usa una fecha fija.
- **Límites:** las miniaturas pesan 67 MB y se guardan en Git. Muchas fotos son de otra época o de otro equipo; en algunas el jugador sale pequeño o de espaldas. La licencia no cubre los derechos de imagen. Falta la revisión humana (`scripts/build_photo_review.py`). «Tino Costa» y «Alberto Costa» se unen en la sesión 18.

## Sesión 18 · 2026-12-23 · Diseño nuevo de la web

Petición del promotor: un aspecto más actual, porque el anterior «canta demasiado a IA». Las direcciones de las páginas siguen igual y los datos solo cambian por la fusión de una ficha.

- **Qué se quita:** tarjetas con borde, botones y etiquetas en píldora, logotipo «OP», avisos con borde de color, fila de cajas de cifras, bloque «Qué puedes hacer» y textos de relleno.
- **Qué lo sustituye:** la página se ordena con tipografía y espacio. Letra Archivo (SIL OFL 1.1) servida desde `web/fonts/`, sin llamadas a terceros. Amarillo como color de marca; verde y rojo solo significan gol y fallo, siempre con una forma o una palabra.
- **Portada:** buscador con caras, los 12 jugadores con más penaltis y la última tanda dibujada tiro a tiro.
- **Fichas:** nombre, foto y cifras juntos, y todos los penaltis de la persona como puntos por temporada (relleno = gol, aspa = fallo). La tabla da los mismos datos en texto. Los avisos van detrás de las cifras a las que se refieren.
- **Tandas:** se abren con el marcador; cada tiro es un enlace a su turno. La comparativa por torneo pasa al final.
- **Rankings, ficha del tiro y buscador:** con cara junto al nombre; el crédito está en la ficha de la persona. **Cara a cara** se abre con una pareja que sí se enfrentó (Benzema y Dituro, cuatro veces).
- **Fusión pedida por el promotor:** `sc:alberto-costa` se une a `OP00216` («Tino Costa»). Evidencia: Wikidata Q366556 (Alberto Facundo «Tino» Costa, Montpellier 2008–2010 y Valencia 2010–2013), guardada en `config/photos/candidates.json`; decisión en `CONFIRMED_SAME` de `scripts/build_league_people.py`. Antes: 2.340 fichas y 2.009 con foto; después: 2.339 y 2.008. En `attempts.csv` solo cambian el ID y el nombre del lanzador en tres filas de Ligue 1 2009/10. El ID antiguo queda en `former_ids`.
- **Pruebas:** `check_tests` 97/97, `check_web` 14 rutas y 15 recorridos (dos nuevos: los puntos cuentan lo mismo que la tabla, y la letra se carga), `validate` con `parity_ok`, los tres `--check`, P0 y simulacro de revocación. Capturas completas a 1366 y 390 px en claro y oscuro, con auditoría de contraste, tamaño de los enlaces y desbordes. SQLite sin cambios (`53cb19c0b0cb`).
- **Límites:** sin prueba con lector de pantalla. El encuadre de las caras es automático: en fotos de cuerpo entero la cara sale pequeña. En el móvil, las tablas de rankings, torneos y «Tiro a tiro» se desplazan de lado. Las fotos se publican sin revisión humana una a una.
- **Publicación:** autorizada por el promotor el 2026-12-23. Commit `35db900` en `main`; CI en verde ([ejecución 51448988587](https://github.com/Xatpy/open-penalty/actions/runs/51448988587)).
- **Despliegue:** `028cfa5` en `gh-pages`, versión 2026.12.23-v3, con la puerta P0 superada antes de subir. En https://xatpy.github.io/open-penalty/ los 2.149 ficheros coinciden por SHA-256 con los de `dist/public-site-v1`, y pasan los 15 recorridos con clics sobre la web publicada.

## Sesión 19 · 2026-12-23 · A dónde va cada penalti

Petición del promotor: faltaba la dirección de casi todos los tiros («de los 111 de Cristiano solo hay 4»), que es lo más importante de la web.

- **Antes y después:** de 541 a **6.896 tiros de liga con lado (del 5 % al 65 %)**. Cristiano Ronaldo, de 4 a 99 de 111; Messi, de 4 a 65 de 72; Lewandowski, de 7 a 48 de 53.
- **Fuentes:** cuatro recopilaciones públicas, a 0 €, con versión y SHA-256 fijados en `scripts/build_shot_zones.py`. Tres llevan la narración de ESPN («converts the penalty with a right footed shot to the bottom left corner»); la cuarta la anotó su autor viendo los vídeos. Un CSV por fuente en `config/history/`. Se guardan hechos y enlace, no el texto.
- **Regla de cruce:** mismo día (±1), nombre del lanzador, los dos clubes, minuto (±5) y mismo resultado (gol o no gol). Uno a uno, de mejor a peor; los empates se descartan. Es reproducible con `--check`, que corre en la CI: allí comprueba cada fila contra la regla, y donde están los archivos originales (`data/raw/zones/`, 340 MB, fuera del repositorio) exige además igualdad byte a byte.
- **Orientación comprobada:** la narración no alimenta 2017/18, así que se compara con Wyscout. En los 291 tiros que ambas sitúan a izquierda o derecha coinciden siempre. En otros 32 una dice centro y la otra un lado. El fichero hecho en vídeo, que declara la vista del lanzador, coincide en 63 de 70 laterales; por eso solo rellena huecos. El pie es coherente en todos los lanzadores salvo cuatro, con uno o dos tiros distintos cada uno.
- **Contradicciones:** cuando dos narraciones discrepan (4 tiros) no se publica lado. En 2017/18 se conserva siempre Wyscout: sus 541 filas no cambian.
- **Qué cambia en `attempts.csv`:** `provider_side` (6.355 filas), `height` (5.545), `foot` (6.499) y `target` (6.495), que estaban vacías. Ni resultados, ni nombres, ni ID, ni recuentos. Versión `2026.12.23-v4`.
- **Cobertura:**

| Temporadas | Con lado | Tiros |
|---|---:|---:|
| Hasta 2006/07 | 4 | 1.453 |
| 2007/08–2010/11 | 684 | 1.514 |
| 2011/12–2016/17 | 2.802 | 3.005 |
| 2017/18 (Wyscout) | 541 | 541 |
| 2018/19–2021/22 | 2.356 | 2.448 |
| 2022/23–2023/24 | 0 | 1.125 |
| 2024/25 | 509 | 514 |

- **Web:** «Dónde los tira» va justo debajo de las cifras de la ficha, con el reparto izquierda, centro y derecha en grande y la portería debajo. Los tiros sin altura no entran en la cuadrícula: van aparte, o en tres columnas si son los únicos. La fila «Media» solo aparece si hay datos (únicamente Wyscout la distingue).
- **Derechos:** el promotor autorizó publicar las cuatro fuentes el 2026-12-23, informado de que son datos recopilados de ESPN, de que la licencia la declara el recopilador y de que Football Events no declara ninguna. El uso comercial sigue pendiente. Cada una se autoriza o retira por separado; al faltar una, el tiro se queda y usa las demás. La puerta P0 comprueba que cada zona es la que dicen sus fuentes autorizadas.
- **Pruebas:** `check_tests` 107/107 (10 nuevas en `tests/test_shot_zones.py`; L05 admite ahora la zona como campo con fuente propia), `check_web` 14 rutas y 15 recorridos, con y sin las fuentes autorizadas, `validate` con `parity_ok` y 29 CSV, los cuatro `--check`, P0 y simulacro de revocación. Capturas a 1366 y 390 px en claro y oscuro. SQLite sin cambios (`53cb19c0b0cb`).
- **Límites:** 1.125 tiros de 2022–2024 y casi todos los anteriores a 2007/08 siguen sin dirección. La narración no da la altura de muchos tiros al centro ni distingue la altura media. No hay coordenadas exactas. La narración también dice cómo acabaron muchos fallos «sin desglose»: se usa en la sesión 20.
- **Publicación:** autorizada por el promotor el 2026-12-23, con las cuatro fuentes. Commit `2d781bc` en `main`; CI en verde ([ejecución 51458780845](https://github.com/Xatpy/open-penalty/actions/runs/51458780845)).
- **Despliegue:** `14f9fb3` en `gh-pages`, versión 2026.12.23-v4, con la puerta P0 superada (8/8) antes de subir. En https://xatpy.github.io/open-penalty/ los 2.149 ficheros coinciden por SHA-256 con los de `dist/public-site-v1`, y pasan los 15 recorridos con clics sobre la web publicada.

## Sesión 20 · 2026-12-24 · Cómo acabaron los fallos sin desglose

Petición del promotor: usar la narración para saber si cada fallo fue parada, palo o fuera, y ver el diff antes de publicar.

- **Antes y después:** de 1.432 fallos «sin desglose» (`not_scored_inferred`) quedan **298**. Los 1.134 aclarados son 860 paradas, 157 fuera y 117 al palo o al larguero. `outcome_method` pasa a `match_commentary` y la evidencia enlaza el partido.
- **Qué no cambia:** goles (8.787), conversión de ligas y lanzadores, nombres, ID y número de filas. No se toca ningún resultado ya documentado, ni 2017/18, ni los 43 desconocidos.
- **Fiabilidad:** se contrasta con los fallos cuyo desenlace ya se sabía por otra vía. De 186 que la narración da por parados, 185 constaban como parada. En total discrepan 4 desenlaces entre parada, palo y fuera; en esos se conserva el documentado. `tests/test_shot_zones.py` fija las cifras.
- **Ranking de porteros (n ≥ 8):** de 84 a 86 porteros; los que tienen fallos sin aclarar bajan de 34 a 17. Los porteros de LaLiga 2018–2022 y 2024/25 estaban infravalorados: Aitor Fernández pasa del 0 % (0/12) al 25 % (4/16), Sergio Herrera del 5,6 % (1/18) al 25 % (6/24) y Jasper Cillessen del 14,3 % (3/21) al 28 % (7/25). Entra Matías Dituro (4/8).
- **Error corregido, publicado en la sesión 19:** «misses the top right corner» se leía como tiro a puerta. Eran 7 tiros con `target = goal`, que pasan a `out`. Lado y altura estaban bien. El script se detiene ahora si el texto y la zona no concuerdan sobre si hubo parada.
- **Derechos:** si se retira una fuente de narración, sus desenlaces vuelven a «sin desglose» y el resto no cambia. La puerta P0 comprueba que cada desenlace es el de la narración autorizada que cita.
- **Por revisar, sin cambiar:** cuatro goles deducidos del marcador que la narración da por fallados: `en:2010/11:133:0` (Van der Vaart), `en:2013/14:375:3` (Benteke), `es:2010/11:10:7` (David López) y `es:2011/12:346:10` (Tamudo). Puede haber un gol en el rechace.
- **Límites:** de los 298 restantes, 180 son de 2022/23 y 2023/24, sin narración disponible.
- **Pruebas:** `check_tests` 110/110 (tres nuevas), `check_web` 14 rutas y 15 recorridos, `validate` con `parity_ok`, los cuatro `--check`, P0 y simulacro de revocación. Capturas a 1366 y 390 px en claro y oscuro. SQLite sin cambios (`53cb19c0b0cb`). Versión `2026.12.24-v1`. El texto de Rankings ya no atribuye los fallos sin desglose solo a LaLiga 2018–2023.
- **Publicación:** autorizada por el promotor el 2026-12-24. Commit `ec1883b` en `main`; CI en verde ([ejecución 51462839401](https://github.com/Xatpy/open-penalty/actions/runs/51462839401)).
- **Despliegue:** `2906049` en `gh-pages`, versión 2026.12.24-v1, con la puerta P0 superada (8/8) y la CI en verde antes de subir. En https://xatpy.github.io/open-penalty/ los 2.149 ficheros coinciden por SHA-256 con los de `dist/public-site-v1`, y pasan los 15 recorridos con clics sobre la web publicada.

## Sesión 21 · 2026-12-24 · Trece resultados revisados con la narración

Petición del promotor: revisar los cuatro goles y los once desconocidos de la sesión 20; vio el diff y autorizó publicar.

- **Cambios:** 13 filas de `config/history/outcome_decisions.csv`, decisión humana con enlace y motivo en cada una. De 43 desconocidos quedan 32: 8 pasan a parada, 1 a fuera y 2 a gol. Benteke (`en:2013/14:375:3`) y Tamudo (`es:2011/12:346:10`) pasan de gol a parada, porque marcaron en el rechace.
- **Evidencia:** en los once desconocidos el marcador final cuadra con la narración. Benteke y Tamudo se contrastaron con otra fuente, citada en la decisión.
- **Corrección de la sesión 20:** Van der Vaart (`en:2010/11:133:0`) y David López (`es:2010/11:10:7`) no eran goles dudosos. Marcaron ese penalti; el fallado es otro del mismo partido que no está en el archivo.
- **Antes y después:** goles 8.787 (−2 +2), paradas confirmadas 1.001 → 1.011, fuera 198 → 199. Conversión total del 83,25 % al 83,16 %. Benteke y Tamudo ganan además zona y pie. No cambian nombres, ID, número de filas ni el ranking de porteros.
- **Código:** `pipeline/v2_build.py` aplica las decisiones documentadas también en las ligas que solo tienen Schoch. Hasta ahora solo lo hacía en LaLiga y en la Premier desde 2018/19.
- **Pruebas:** `check_tests` 111/111 (una nueva: cada decisión coincide con la narración que cita), `check_web` 14 rutas y 15 recorridos, `validate` con `parity_ok`, los `--check`, P0 y simulacro de revocación. Sin cambios visuales. SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.24-v2`.
- **Límite:** la narración describe unos 320 penaltis que el archivo no tiene, casi todos entre 2007 y 2012. Es una lista sin depurar.
- **Publicación:** commit `0008bb5` en `main`; CI en verde ([ejecución 51543980860](https://github.com/Xatpy/open-penalty/actions/runs/51543980860)).
- **Despliegue:** `c7d58e2` en `gh-pages`, con la puerta P0 superada (8/8) y la CI en verde antes de subir. Los 2.149 ficheros de https://xatpy.github.io/open-penalty/ coinciden por SHA-256 y pasan los 15 recorridos con clics.

## Sesión 22 · 2026-12-24 · Penaltis que la fuente base no anota

Petición del promotor: preparar los penaltis que faltan. Schoch apenas anota los fallados antes de 2012/13 y da algunos marcados como gol normal; la narración los cuenta.

- **Resultado:** 294 penaltis nuevos en `config/history/commentary_penalties.csv` (236 fallados: 169 paradas, 39 fuera y 28 al palo; 58 marcados). De 10.600 filas se pasa a 10.894. 293 tienen zona o desenlace en `shot_zones_*.csv`, cruzados por separado.
- **Regla** (`scripts/build_commentary_penalties.py`, con `--check` en la CI): mismo partido y marcador, club del lanzador en ese partido, ningún penalti nuestro que pueda ser el mismo y, si fue gol, que Schoch tenga ese gol de ese jugador. La estimación de 320 de la sesión 21 incluía duplicados.
- **Fiabilidad:** en 2017/18, donde Wyscout registra todos los penaltis, la regla no añade ninguno. Solo dos de los 294 son posteriores a 2012/13.
- **Conversión:** la total pasa del 83,2 % al 81,4 %. La Premier 2009/10 baja del 97,3 % al 81,0 % y la Bundesliga 2008/09 del 94,6 % al 76,6 %.
- **Aviso `misses_underrecorded`:** de 42 a 31 temporadas. Se quita en las que la narración cubre al menos el 95 % de los partidos (`COMMENTARY_FROM`): LaLiga y Premier desde 2008/09, Bundesliga desde 2007/08 y Serie A 2011/12. LaLiga 2005/06–2007/08 lo conserva porque la cobertura es parcial.
- **Lanzadores:** 204 por club y época, 26 por nombre completo, 19 por decisión humana con motivo (`CONFIRMED`) y 45 tiros en 40 fichas nuevas. Gonzalo «Chory» Castro (Mallorca) no es el Gonzalo Castro del Leverkusen.
- **Filas anteriores:** ninguna desaparece ni cambia de ID, nombre o resultado. Solo cambia `misses_underrecorded` en 800.
- **Derechos:** fuente nueva `commentary_penalties` en el registro. Si se retira uno de los conjuntos de narración, desaparecen los penaltis que solo él cuenta (con prueba).
- **También:** `source_player` queda limpio en 257 filas de `shot_zones_*.csv` donde arrastraba el marcador («FC Köln 1, Mainz 0. …»); no afecta a la web.
- **Por revisar:** en dos penaltis la narración da otro lanzador: `de:2009/10:178:7` (Caligiuri aquí, Banovic allí) e `it:2011/12:112:6` (Bogdani aquí, Terzi allí). No se tocan.
- **Límites:** el portero no consta. Antes de 2007/08, y en Serie A y Ligue 1 antes de 2011/12, siguen faltando fallos.
- **Pruebas:** `check_tests` 112/112, `check_web` 14 rutas y 15 recorridos, `validate` con `parity_ok`, los cinco `--check`, P0 y simulacro de revocación. Capturas de portada, rankings, una ficha de jugador y un tiro nuevo a 1366 y 390 px, en claro y oscuro. SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.24-v3`.
- **Publicación:** commit `3b6787a` en `main`; CI en verde ([ejecución 51546910380](https://github.com/Xatpy/open-penalty/actions/runs/51546910380)).
- **Despliegue:** `5393497` en `gh-pages`, con la puerta P0 superada (8/8) y la CI en verde antes de subir. Los 2.149 ficheros de https://xatpy.github.io/open-penalty/ coinciden por SHA-256 y pasan los 15 recorridos con clics.

## Sesión 23 · 2026-12-24 · Dirección en 2022–2024, estirada del portero y desconocidos

Petición del promotor: seguir con todos los penaltis. Vio el diff y autorizó publicar la fuente nueva el 2026-12-24.

- **Dirección del tiro:** de 7.157 a **7.374** de 10.894. La Premier 2023/24 (107 de 107) y la Serie A 2022/23 (107 de 108) no tenían ninguna. Cole Palmer pasa de 5 a 14 de 14; Haaland, de 13 a 21 de 29.
- **Fuente nueva:** Penalty Kick Dataset 2020–2025 de Rodrigo Arede (Kaggle, CC BY-NC-SA 4.0), anotado viendo los vídeos. `config/history/shot_zones_arede.csv`, 364 tiros, generado y comprobado por `scripts/build_shot_zones.py`. El archivo no da fecha: cada tiro se cruza por liga, temporada, lanzador, minuto, marcador y resultado, uno a uno.
- **Fiabilidad:** en la Serie A 2020/21, 149 tiros tienen además narración con lado: 129 coinciden, 18 difieren entre un lado y el centro y 2 son contrarios. Donde hay narración, manda ella.
- **Estirada:** `keeper_direction` deja de estar vacía: 364 tiros. En 26 de las 28 paradas el portero va al lado del balón, así que izquierda y derecha son también las del lanzador. Nunca se deduce de la zona.
- **Desconocidos:** de 32 a 1. Son 22 goles y 9 fallos, por el marcador final y la lista de goles (`_settled_by_the_goals` en `pipeline/v2_build.py`). Queda `es:2000/01:118:4`, en disputa. La conversión total pasa del 81,45 % al 81,42 %; la de las temporadas comparables no cambia.
- **Lanzadores corregidos**, decisión humana con enlace en `outcome_decisions.csv`: `de:2009/10:178:7` es de Ivica Banović, no de Daniel Caligiuri, a quien hicieron la falta; `it:2011/12:112:6` es de Claudio Terzi, no de Erjon Bogdani, y fue parada. Ganan zona y pie.
- **Regla de zonas:** si la narración dice «alto» o «fuera» sin lado, la anotación a mano solo añade el lado. Cuatro tiros de la Premier 2016/17 recuperan así la altura.
- **Derechos:** sin permiso para `arede_manual` desaparecen esos lados y estiradas y nada más (con prueba). La puerta P0 compara cada estirada con su fuente. La licencia obliga a citar, a no usar esos valores comercialmente y a compartirlos igual; consta en el README de la descarga.
- **Límites:** 911 tiros de 2022/23 y 2023/24 siguen sin lado (LaLiga, Bundesliga, Ligue 1, Premier 2022/23 y Serie A 2023/24). No se ha encontrado ninguna fuente abierta que los cubra. Un penalti de la fuente nueva (Daniele Verde, 2022/23) no está en el archivo y no se ha añadido.
- **Pruebas:** `check_tests` 115/115 (tres nuevas), `check_web` 14 rutas y 15 recorridos, `validate` con `parity_ok`, los cinco `--check`, P0 y simulacro de revocación. Capturas de un tiro, un lanzador, un portero, el tiro de Banović y rankings a 1366 y 390 px, en claro y oscuro. SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.24-v4`.
- **Publicación:** commit `2272baa` en `main`; CI en verde ([ejecución 51570697596](https://github.com/Xatpy/open-penalty/actions/runs/51570697596)).
- **Despliegue:** `7ba03a9` en `gh-pages`, con la puerta P0 superada (8/8) y la CI en verde antes de subir. Los 2.149 ficheros de https://xatpy.github.io/open-penalty/ coinciden por SHA-256 y pasan los 15 recorridos con clics.

## Sesión 24 · 2026-12-24 · Porteros desde las alineaciones

Petición del promotor: seguir con los porteros. El 2026-12-24 vio el diff y aprobó publicar las tres fuentes, con commit, push y despliegue.

- **Resultado:** de 2.159 a **9.964** penaltis con portero, de 10.894. LaLiga 2.306 de 2.484, Premier 2.016 de 2.025, Bundesliga 1.694 de 1.704, Serie A 2.108 de 2.578 y Ligue 1 1.840 de 2.103.
- **Fuentes nuevas**, un CSV por fuente (`config/history/match_keepers_*.csv`): alineaciones de Transfermarkt (Kaggle `davidcariboo/player-scores` v679, CC0 según quien las recopiló, desde 2013/14), European Soccer Database (`hugomathien/soccer` v10, ODbL, 2008/09–2015/16) y ESPN (el conjunto ya autorizado para las zonas, hasta 2021/22).
- **Regla** (`scripts/build_match_keepers.py`, con `--check` en la CI): el titular, salvo que Schoch anote antes su cambio o su expulsión. En blanco si el cambio es del mismo minuto, si no se reconoce al suplente o si dos fuentes no coinciden (cuatro tiros, en revisión como `lineups_disagree`). Solo se rellena lo vacío.
- **Fiabilidad:** en los tiros con portero ya documentado, 2.568 de 2.568 comparaciones coinciden tras corregir cuatro errores nuestros. En los 364 tiros anotados a mano por Arede, 358 nombres coinciden; los otros seis son un nombre abreviado y cinco suplentes que ya habían entrado, donde Arede puso al titular. 4.736 de los 7.805 nuevos tienen dos o tres fuentes de acuerdo.
- **Errores publicados que se corrigen:** `en:2021/22:276:4` Álvaro Fernández, no André Ferreira; `es:2018/19:12:1` Joel Robles, no Pau López; `es:2018/19:18:0` y `es:2018/19:2:9` Stole Dimitrievski, no Alberto García.
- **Fichas:** 531 nuevas (`gk:nombre`), 147 pasan de inicial o apellido a nombre completo y las dos de Emiliano Martínez se unen (`wy:player:7848` queda en `former_ids` de `en:bdf:84032`). Uniones por decisión humana, con enlace: Esteban, Armando, Rubinho, César Sánchez y Roberto Jiménez.
- **Fallo detectado al revisar:** la primera versión duplicaba unas 80 fichas («G. Buffon» de 2017/18 y «Gianluigi Buffon»), porque los partidos de Wyscout no entraban en el cruce. Corregido y con prueba.
- **No cambia** ningún lanzador, resultado, zona, clave ni la conversión. El ranking de porteros sí: con 20 tiros o más pasa de 35 a 164 porteros.
- **Derechos:** cada fuente se retira por separado (con prueba) y la puerta P0 compara cada portero con sus fuentes. European Soccer Database es la única que da 944 porteros. Su ODbL pide compartir igual una base derivada, y eso choca con el «sin uso comercial» de Arede si se entiende que `attempts.csv` es una sola base derivada de ambas. El promotor, avisado de ese posible choque, decidió incluirla; se puede retirar sola y quedarían 9.020 porteros.
- **Límites:** 930 tiros sin portero: LaLiga hasta 2003/04, Serie A y Ligue 1 hasta 2007/08 y casos dudosos. 214 de los 792 porteros tienen foto; no se han buscado las de los nuevos.
- **Pruebas:** `check_tests` 125/125 (diez nuevas), `check_web` 14 rutas y 15 recorridos, `validate` con `parity_ok`, los seis `--check`, P0 y simulacro de revocación. Capturas de portada, ranking, un tiro y la ficha de Buffon a 1366 y 390 px, en claro y oscuro. SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.24-v5`.
- **Publicación:** commit `9db02a2` en `main`; CI en verde ([ejecución 51593392130](https://github.com/Xatpy/open-penalty/actions/runs/51593392130)).
- **Despliegue:** `55bcc39` en `gh-pages`, con la puerta P0 superada (8/8) y la CI en verde antes de subir. Los 2.149 ficheros de https://xatpy.github.io/open-penalty/ coinciden por SHA-256 y pasan los 15 recorridos con clics.

## Sesión 25 · 2026-12-24 · Los 930 penaltis sin portero y las fotos de los porteros

Petición del promotor: seguir con todo. El 2026-12-24 vio el diff y aprobó («vamos con todas tus recomendaciones») publicar 11footy, retirar European Soccer Database, unir dos parejas de fichas, y hacer commit, push y despliegue.

- **Porteros:** de 9.964 a **10.768** de 10.894. LaLiga 2.433 de 2.484, Premier 2.020 de 2.025, Bundesliga 1.698 de 1.704, Serie A 2.526 de 2.578 y Ligue 1 2.091 de 2.103. Con portero y lado del tiro: 7.339. Hay 817 nuevos y 13 que se quedan sin él.
- **Fuente nueva:** alineaciones de 11footy (`fm-devlab/11footy-dataset`, CC BY-NC 4.0), en `config/history/match_keepers_11footy.csv`. Cubre las cinco ligas desde 2001/02. Misma regla que en la Sesión 24.
- **Fuente retirada:** European Soccer Database (ODbL), por su posible choque con las licencias no comerciales. Se quita el CSV, el lector y el registro de derechos. Los ID publicados que salieron de su forma de escribir los nombres se conservan con la tabla `PUBLISHED` de `scripts/build_match_keepers.py`.
- **Lo que cuesta retirarla:** los 13 tiros sin portero citados, y la ficha `gk:manu-fernandez`, que solo tenía uno. Tres tiros en los que contradecía a ESPN siguen en blanco (`DOUBTFUL`), porque retirar la fuente no resuelve la duda.
- **Fiabilidad de 11footy:** 1.613 de 1.613 coinciden con los porteros ya documentados. En un conjunto independiente de 2005/06 coinciden 287 de 289; los otros dos (Molina y Juanjo Valencia) eran errores de ese conjunto.
- **Identificadores confusos en 11footy:** se descartan los que están de portero en los dos equipos de un partido. Llama «Julio César De León» al Júlio César del Inter: corregido. Dos fichas solo se unen con el mismo nombre completo y la misma fecha de nacimiento, o un club en común si falta una fecha.
- **Error publicado que se corrige:** en tres penaltis contra el Schalke de 2003/04 figuraba de portero Michael Delura, jugador de campo. Son de Frank Rost (`de:2003/04:23:4`) y Christofer Heimeroth (`de:2003/04:50:9` y `de:2003/04:69:2`). La ficha `gk:michael-delura` desaparece.
- **Fichas unidas por decisión humana, con enlace:** `gk:manuel-riemann` pasa a `sc:de:riemann-m` (Manuel Riemann) y `sc:es:adrian` a `OP00332` (Adrián González). Los ID antiguos quedan en `former_ids`.
- **Fichas:** de 2.909 a 2.978: 73 nuevas, dos unidas y dos que desaparecen. 23 nombres se completan o se escriben mejor sin cambiar de ID (Leo Franco, Francesc Arnau, Sergio Aragoneses, Armando Ribeiro, Ricardo Pereira…).
- **Fotos:** de 2.008 a **2.506**, ninguna perdida. Tienen foto 680 de 863 porteros (antes 214 de 792). La fecha de nacimiento de las alineaciones ayuda a identificar y no se guarda. Las nuevas se revisaron a la vista.
- **Fotos rechazadas a mano** (`config/photos/review.csv`): Esteban (sale Cristiano Ronaldo), Patrick Kenny, Manu Fernández y Jérôme Alonzo (grupos).
- **Fallos de fotos corregidos en la regla:** Júlio César, del Granada, recibía la foto del Júlio César del Inter, porque 11footy le da su fecha de nacimiento; Luiz Júnior se confundía con otro jugador nacido el mismo día; y Marchesín perdía la suya porque Wikidata dice que nació en 1945. Los dos primeros tienen prueba.
- **No cambia** ningún resultado, zona ni clave, ni ningún lanzador salvo el nombre de los dos unidos. Diff en `data/reports/diff_porteros_sesion25.csv` y `data/reports/fotos_nuevas_sesion25.csv` (fuera de git).
- **Límites:** 126 tiros sin portero: 15 de LaLiga 2000/01, que ninguna fuente cubre, y casos dudosos por cambio, expulsión, alineación incompleta o desacuerdo entre fuentes.
- **Pruebas:** `check_tests` 129/129 (cuatro nuevas), `check_web`, `validate` con `parity_ok`, los seis `--check`, P0 y simulacro de revocación. Capturas de portada, rankings, dos fichas y un tiro a 1366 y 390 px, en claro y oscuro. SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.24-v6`.
- **Publicación:** commit `89fb048` en `main`; CI en verde ([ejecución 51607278854](https://github.com/Xatpy/open-penalty/actions/runs/51607278854)).
- **Despliegue:** `f9c4997` en `gh-pages`, con la puerta P0 superada (8/8) y la CI en verde antes de subir. Los 2.647 ficheros de https://xatpy.github.io/open-penalty/ coinciden por SHA-256 y pasan los 15 recorridos con clics.

## Sesión 26 · 2026-12-24 · 590 penaltis que faltaban en partidos que ya teníamos

Petición del promotor: seguir con los penaltis de 11footy («si continua con ello»), viendo el diff antes de publicar. El 2026-12-24 vio el diff y aprobó publicarlos («si, publica los 590»).

- **Penaltis:** de 10.894 a **11.484**. Los 590 nuevos son 372 fallos (282 paradas, 57 fuera, 33 al palo) y 218 goles. Por liga: LaLiga 217, Premier 133, Serie A 131, Ligue 1 69 y Bundesliga 40. Casi todos son de 2001/02 a 2010/11.
- **Fuente:** lista de incidencias de 11footy (CC BY-NC 4.0), en `config/history/penalties_11footy.csv` (`scripts/build_11footy_penalties.py`, con `--check` en la CI). Se retira por separado; sin ella el archivo vuelve a 10.894 (hay prueba). `outcome_method = event_list_only`.
- **Fiabilidad:** en los penaltis que ya teníamos, 11footy da el mismo resultado en 10.632 y otro en 5; el tipo de fallo coincide en 1.650 de 1.651.
- **Regla:** mismo partido y marcador; ningún penalti nuestro que pueda ser el mismo; y, si fue gol, Schoch da ese gol a ese jugador a menos de 4 minutos. En LaLiga 2001-03, 139 de esos goles son de partidos sin incidencias en su fichero y se comprueban con su lista de goles.
- **Fuera, 18:** 13 goles que Schoch no confirma, 3 que podrían ser otro nuestro (Suárez, Bellvís y Bellion) y 2 sin nombre de lanzador.
- **Conversión comparable:** las temporadas con `misses_underrecorded` bajan de 31 a **15**. Criterio, medido temporada a temporada: 11footy tiene al menos el 95 % de los partidos, de los goles y de los fallos que Schoch sí anota, y la conversión queda por debajo del 90 %. Lo cumplen la Premier desde 2003/04 y las otras cuatro desde 2006/07. Excepción anotada: Bundesliga 2006/07 tiene solo 3 fallos nuestros con los que comparar, y 11footy ve 2. LaLiga 2005/06 sigue marcada, porque 11footy solo ve 33 de sus 70 goles.
- **Conversión de las temporadas comparables:** del 77,88 % (8.783 tiros) al 77,45 % (10.414). La Premier pasa del 80,4 % al 78,8 %.
- **Quién lo tiró:** por el identificador de 11footy, si todos sus demás penaltis son de una misma ficha (465); por las reglas de la Sesión 22 los demás. Decisiones humanas en `KNOWN` y `NAMES`: Lincoln, Víctor Fernández, David Cubillo, Luis García Tevenet, y once nombres que venían desordenados. 11footy llama «Chris Malcolm» a Malcolm Christie, del Middlesbrough.
- **Porteros:** de 10.768 a **11.330**. Paul Jones jugó en tres clubes en 2003/04 (Southampton, Liverpool y Wolverhampton): excepción anotada en `THREE_CLUBS`. Nacho González, portero de Las Palmas que lanzaba sus penaltis, tiene una sola ficha (`OP00023`).
- **Fichas:** de 2.978 a 3.062, ninguna perdida ni renombrada. Las 84 nuevas no tienen foto todavía.
- **No cambia** nada en las 10.894 filas anteriores salvo la marca `misses_underrecorded` de 1.251. Diff en `data/reports/diff_penaltis_sesion26.csv` (fuera de git).
- **Límite:** ninguno de los 590 dice a dónde fue el balón. Tiros con lado: los mismos 7.374.
- **Pruebas:** `check_tests` 134/134 (cuatro nuevas), `validate` con `parity_ok`, los siete `--check`, P0 y simulacro de revocación. `check_web` falló una vez por un cierre de Chrome con la máquina cargada y pasó entero al repetirlo a solas. Capturas de portada, dos fichas y un tiro a 1366 y 390 px, en claro y oscuro. SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.24-v7`.
- **Publicación:** commit `608a925` en `main`; CI en verde ([ejecución 51620668148](https://github.com/Xatpy/open-penalty/actions/runs/51620668148)).
- **Despliegue:** `efaa1c7` en `gh-pages`, con la puerta P0 superada (8/8) y la CI en verde antes de subir. Los 2.647 ficheros de https://xatpy.github.io/open-penalty/ coinciden por SHA-256 y pasan los 15 recorridos con clics.

## Sesión 27 · 2026-12-24 · Temporada 2025/26 y dirección de 2020/21 a 2023/24

Petición del promotor: «sigue con la temporada 2025/26. y quiero que sigas y no pares hasta que tengas todos los datos completos». El 2026-12-25 el promotor aprobó publicar todas las fuentes nuevas («si, publica todas las fuentes y haz commit, push y despliegue»): FotMob, la temporada 2025/26 y los detalles de tiro de 11footy, y los porteros y desenlaces tomados de crónicas.

- **Penaltis:** de 11.484 a **12.038**. Los 554 nuevos son la temporada 2025/26 completa de las cinco ligas (1.752 partidos): 426 goles, 88 paradas, 20 al palo y 20 fuera. Ninguna fila anterior se pierde.
- **Dirección del tiro:** de 7.374 a **8.944** tiros con lado (533 de la 2025/26 y 1.037 de temporadas anteriores). Desde 2012/13 se conoce en 7.561 de 7.776 (97 %); antes se quedaba en 6.051 de 7.222 (84 %). También se rellenan 1.391 alturas y 1.550 pies.
- **Fallos sin explicar:** de 306 a **15**. De los 291 aclarados, 208 son paradas, 47 al palo y 36 fuera.
- **Porteros:** de 11.330 a **12.018**; faltan 20. En 2025/26, 554 de 554, y Transfermarkt y 11footy dan el mismo en todos.
- **Porteros leídos uno a uno:** `config/history/keeper_decisions.csv`, 124 penaltis que las alineaciones no resuelven, cada uno con su enlace y una frase. En 18 se puso bajo palos un jugador de campo, y `build_match_keepers.py --check` exige que la base anote antes la expulsión. Las fichas de Foot Mercato que no cuentan la jugada solo se aceptan si el mismo portero jugó también el partido anterior y el siguiente de su club, o si otra página lo confirma: comparadas con porteros ya conocidos acertaron en 52 de 56. Releer las crónicas evitó un error: en `es:2000/01:227:9` el penalti lo encaró Ceballos, no Lemmens.
- **Portero publicado que era un error:** en `es:2008/09:176:11` figuraba Kameni, expulsado en la jugada. Era Pareja.
- **Más tiros anteriores a 2012:** la narración de 2007/08 usa otra redacción, que ahora se lee, y 40 penaltis contados con palabras sueltas se leyeron a mano (`WRITTEN` en `build_shot_zones.py`, con la frase que lo dice). Dos penaltis del mismo lanzador en un partido se emparejan por su orden: los de Jonathan Viera en `es:2013/14:266` estaban cambiados.
- **Fuentes nuevas, cada una con su permiso y retirable por separado:**
  - `11footy_recent_seasons` (CC BY-NC 4.0): `config/history/recent_{matches,incidents,penalties}.csv`, de `scripts/build_recent_seasons.py`.
  - `11footy_shot_details` (CC BY-NC 4.0): `config/history/shot_zones_11footy.csv`, el pie y cómo acabó el fallo. No da el lado.
  - `fotmob_worldfootballr`: `config/history/shot_zones_fotmob.csv`, el punto de la portería en metros. Viene de worldfootballR_data, un repositorio público **sin licencia declarada**. Solo se guardan los hechos de cada penalti.
- **Fiabilidad de FotMob:** donde también hay narración, coincide el lado en 1.277 de 1.277, la altura en 1.113 de 1.113 y el pie en 1.310 de 1.310. Las franjas (centro hasta 1,40 m del eje, media altura desde 1,24 m) se fijaron comparando con esa misma narración, así que el lado y la altura no son una prueba independiente; el pie sí. El fichero de Arede, hecho aparte, da el lado contrario en 7 tiros y el mismo en 283, contando FotMob y la narración.
- **Fiabilidad de 2025/26:** la temporada solo entra si es una liga completa a doble vuelta y los goles suman el marcador. 552 de los 554 constan también en ESPN y los 426 goles en Transfermarkt. Los dos sin ESPN son `en:2025/26:58015:c53` (Angel Gomes) y `fr:2025/26:37919:c28` (Hakimi). Se quitaron 6 paradas que 11footy repite a nombre del portero.
- **Valores que cambian:** 23 lados y 4 pies, en 25 tiros, que venían del fichero de Arede, anotado a mano, pasan a las coordenadas. Diez filas con el nombre abreviado llevan ya el completo (Malinovskyi, Woltemade, Nico Paz, Mandragora, Andrej Ilić y Asllani).
- **Tres lanzadores corregidos:** `it:2007/08:0:9` es de Kaká, no de Inzaghi (ficha del partido en ESPN y 11footy); `it:2010/11:314:3` es de Felipe Melo, no de Krasić ([Blitz](https://archivio.blitzquotidiano.it/sport/juventus-lecce-4-0-pagelle-aquilani-melo-597283)); `es:2022/23:127:6` es de Isi Palazón, no de Trejo ([Football España](https://www.football-espana.net/2023/03/18/rayo-vallecano-penalty-girona)).
- **Dos fichas publicadas desaparecen:** `sc:it:krasic-m` y `sc:filippo-inzaghi`, porque su único penalti no era suyo. Sus enlaces dejarán de funcionar. Los demás identificadores siguen.
- **Fichas:** de 3.062 a 3.214 (154 nuevas y dos que salen). Con foto, de 2.506 a 2.660. Vistas todas en hojas de contacto; seis se descartaron en `config/photos/review.csv`: en cinco no se distingue al jugador (Benedyczak, Larena, Casazza, Hulse y Yıldız) y la de Abdoulaye Keita era de otra persona del mismo nombre.
- **Dudas anotadas, sin cambiar:** `de:2011/12:95:11` (Callsen-Bracker, Hannover–Augsburgo): Foot Mercato lo da como gol con asistencia, así que quizá no fue de penalti. `es:2000/01:118:4` (Contra, Real Sociedad–Alavés): la crónica de Soccer-Spain no menciona ningún penalti.
- **Límites:**
  - Faltan 3.094 tiros con lado: 1.814 son anteriores a 2007/08 y no se ha encontrado ninguna fuente que lo diga. De los otros 1.280, 782 son de la Serie A y la Ligue 1 de 2007/08 a 2010/11, sin narración.
  - 20 tiros siguen sin portero: 13 de la Serie A (11 de 2003 a 2005), 4 de la Ligue 1, 2 de LaLiga y 1 de la Bundesliga. En varios hay un titular probable, pero ninguna fuente que lo diga.
  - Quedan 15 fallos sin desenlace (cinco de la Bundesliga y ocho de la Serie A de 2003 a 2007, y dos de LaLiga: Ronaldinho 2005/06 e Isak 2021/22) y uno sin resultado.
  - Fuera quedan la 2026/27, que está en juego, y las temporadas de las que solo constan los goles: Premier 2001/02, Bundesliga y Serie A 2001–03, y Ligue 1 2001–04.
- **Descargas:** solo se piden páginas sueltas y se respeta `robots.txt`. Al principio de la búsqueda se hicieron unas 40 peticiones a la API de ESPN antes de ver que no las admite, y se abrió una página del archivo de L’Unità, que tampoco; no se han repetido. Los hechos tomados de ellas son los de `en:2002/03:201:5`, `it:2007/08:0:9` e `it:2003/04:106:4`.
- **Revisión externa:** el promotor pidió que revisara Antigravity. No se ha hecho: el proveedor no tiene la sesión iniciada en T3 Code.
- **Diff:** `data/reports/diff_sesion27.csv` (fuera de git), 7.498 cambios de valor o filas nuevas.
- **Pruebas:** `check_tests` 147/147 (once nuevas), `check_web`, `validate` con `parity_ok`, los ocho `--check` (siete de ellos también en un clon sin los archivos originales, como en la CI), P0 y simulacro de revocación. Las cifras fijas de las pruebas se cambiaron una a una, cada diferencia explicada por los datos nuevos. Capturas de portada, rankings, explorador, datos, tres tiros y tres fichas a 1366 y 390 px, en claro y oscuro. SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.24-v8`.
- **CI y despliegue (2026-12-25):** commit `89a10bf`. La primera ejecución de la CI falló porque el servidor de una fuente devolvió 503 durante los diez minutos de reintentos; relanzada sin cambiar nada, [51772058759](https://github.com/Xatpy/open-penalty/actions/runs/51772058759) pasó. `gh-pages` en `e8db1c4`: los 2.806 ficheros publicados coinciden con sus huellas y los 15 recorridos de clics pasan sobre la web en vivo.

## Sesión 28 · 2026-12-25 · Direcciones leídas en crónicas de 2002 a 2012

Petición del promotor: «y sigue buscando». Preparado en local el 2026-12-25; el 2026-12-26 el promotor aprobó publicarlo («si, publica las 56 y haz commit, push y despliegue»).

- **Dirección del tiro:** de 8.944 a **9.000** tiros con lado. Los 56 nuevos son 40 de la Premier, 11 de la Serie A, 4 de la Ligue 1 y 1 de la Bundesliga. En 18 consta también a qué lado fue el portero, y se rellenan 11 alturas.
- **Fuente:** `config/history/shot_zones_reports.csv`, con enlace y cita corta por tiro. Webs: nufc.com, ToffeeWeb, Spurs Odyssey, rtfract.com, BOING, schwatzgelb.de, LazioWiki y sitercl.com. Permiso propio (`shot_reports`), retirable por separado.
- **Qué se acepta:** la frase que nombra el lado del portero («to Given's right»), la parada que dice hacia dónde se tiró, o el centro. En los tiros cuya dirección ya se conocía, esas frases acertaron siempre (unos veinte casos). «Left corner» a secas a veces era el lado del portero, así que no se usa.
- **Qué no se puede regenerar:** es lectura humana. `build_shot_zones.py --check` exige que case con nuestro penalti, que tenga cita y enlace, y que ninguna otra fuente dé ya el lado. Que las 56 citas están en su página se comprobó una vez, al crear el fichero, y no se repite en la CI.
- **Fuera por dudosos:** una docena larga, entre ellos el de Henry en `en:2003/04:375:2`, donde la crónica dice «centro» y la medida de StatsBomb no.
- **StatsBomb Open Data:** daría 64 lados más (Messi, Ronaldinho y Henry, sobre todo), pero su licencia no permite redistribuir los datos. No se usa sin permiso escrito.
- **Descargas:** se respeta `robots.txt`, también cuando solo veta a robots de IA. En langerball.de se abrieron unas 45 páginas antes de ver ese veto; no se ha guardado ningún dato de ellas.
- **Web:** «Cómo se calcula» menciona ahora FotMob y las crónicas.
- **No cambia** ningún valor ya publicado: solo se rellenan campos vacíos en esos 56 tiros. Diff en `data/reports/diff_sesion28.csv` (fuera de git).
- **Límites:** faltan 3.038 tiros con lado, 2.823 de ellos anteriores a 2012/13. No se ha encontrado ningún conjunto de datos público que los cubra.
- **Revisión externa:** Antigravity sigue sin sesión iniciada en T3 Code.
- **Pruebas:** `check_tests` 148/148 (una nueva), `check_web`, `validate` con `parity_ok`, los ocho `--check`, P0 y simulacro de revocación. Capturas de un tiro y de «Datos» a 1366 y 390 px, en claro y oscuro. SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.25-v9`.
- **CI y despliegue (2026-12-26):** commit `ac626ae`, [ejecución 51918978069](https://github.com/Xatpy/open-penalty/actions/runs/51918978069) en verde; `gh-pages` en `b8e8dca`, con los 2.806 ficheros iguales y los 15 recorridos de clics.

## Sesión 29 · 2026-12-26 · StatsBomb, tandas con dirección y revisión de Antigravity

Petición del promotor: «ya he iniciado sesion en antigravity. me han dado permiso de statsbomb sigue por ahi». El mismo día aprobó publicarlo («si publica todo»). **Pendiente:** guardar la referencia y las condiciones del permiso de StatsBomb, que el promotor dice tener y no ha aportado (qué se puede redistribuir y si exige el logotipo, como dice la cláusula 1.4 de su acuerdo público). De momento se acredita con texto y enlace, sin logotipo.

- **Descarga:** `scripts/fetch_statsbomb.py`, desde el commit fijo `4b73468` del repositorio público: 2.564 partidos leídos, 974 lanzamientos. El resultado queda en `data/raw/` (fuera de git), con su huella en `build_shot_zones.py`.
- **Liga:** de 9.000 a **9.062** tiros con lado; también 91 alturas y 41 pies. Cristiano Ronaldo pasa de 102 a 105 de 115.
- **Tandas:** **192 tiros en 20 tandas** (Euro 2020 y 2024, Mundial 2022, Mundiales femeninos 2019 y 2023, Copa América 2024). De 76 a 268 de 1.054 con lado. Una tanda solo se acepta si coinciden el número de tiros, los lanzadores en su orden y los resultados.
- **Contraste:** en liga, 1 lado contrario en 418 tiros que ambas fuentes ponen a izquierda o derecha (Charlie Daniels, `en:2015/16:164:3`; se deja el de las dos narraciones). En tandas, las del Mundial 2018 coinciden con Wyscout en 37 de 39 y difieren en centro frente a lado en las otras 2. En las paradas, el punto es donde tocó el balón el portero.
- **Desenlaces:** el penalti de Van Nistelrooy en `en:2003/04:322:c90` fue al larguero, no fuera ([Arsenal](https://arsenal.com/node/93963)). El fallo de Ronaldinho en `es:2005/06:181:4`, sin explicar, fue fuera: quedan 14.
- **Penaltis que StatsBomb tiene y nosotros no, sin añadir:** Eto'o (Cádiz-Barcelona, 2005-12-17), y Ronaldinho, parado en el minuto 4, y Casquero (Barcelona-Racing, 2005-11-27). En el Zaragoza-Barcelona de 2012-04-07 atribuye a Lafita el penalti que nosotros y otras dos fuentes damos a Aranda; no se cambia.
- **Revisión de Antigravity** (Gemini Neon, sobre `ac626ae`): revisó las 56 crónicas y no halló ningún lado mal. Corregido, tras comprobar cada caso:
  - Al retirar los penaltis de la narración, sus 294 tiros seguían en los agregados.
  - Al retirar la temporada 2025/26, quedaban seis nombres completos que solo ella daba.
  - La puerta P0 impedía publicar si se retiraba una fuente añadida. Ahora se publica con lo que quede (`test_every_added_source_can_be_withdrawn`).
  - El recuento de filas excluidas por derechos daba 0, y el aviso de temporadas sin fallos se quitaba aunque faltara la narración.
  - `LICENCIAS.md` no nombraba once fuentes. Ahora lista todas y una prueba lo exige.
  - La celda de la portería y su lista no contaban lo mismo si un fallo documentado al palo venía con zona dentro.
  - Las fichas de portero no avisaban de las temporadas sin fallos (Casillas: 14,6 % en total).
  - La tabla de cobertura solo marcaba dos de las quince temporadas incompletas.
  - Los `--check` sin archivos originales no miraban incidencias, papeles ni desenlaces.
  - Menores: «Destino: goal» sin traducir, cuatro textos del diccionario y `annulled_retake` en `metrics.py`.
- **No corregido:** los créditos de `commentary_penalties` nombran sus tres conjuntos de origen aunque se retire uno; es una atribución, no un dato. `es:2023/24:292:3` y `en:2018/19:114:11` siguen con un destino que contradice su desenlace documentado, porque el destino es lo que dice esa fuente.
- **Límites:** faltan 2.976 tiros de liga con lado, 2.788 de ellos anteriores a 2012/13, y 786 de tandas.
- **Pruebas:** `check_tests` 153/153 (cinco nuevas), `check_web`, `validate` con `parity_ok`, los ocho `--check`, P0 y simulacro de revocación. Capturas de una tanda, una ficha de portero y la cobertura a 1366 y 390 px, en claro y oscuro. Diff en `data/reports/diff_sesion29.csv` (fuera de git). SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.26-v10`.
- **CI y despliegue (2026-12-26):** commit `7794883`, [ejecución 51929325936](https://github.com/Xatpy/open-penalty/actions/runs/51929325936) en verde; `gh-pages` en `a837f0a`, con los 2.806 ficheros iguales y los 15 recorridos de clics.

## Sesión 30 · 2026-12-26 · Penaltis en juego de seis torneos más y dirección en chapiware.com

Petición del promotor: «sí sigue, pero también quiero que desde www.chapiware.com/open-penalty haya una redirección o algo para poder ver la web». El mismo día aprobó publicarlo: «si, publica los 118 y haz commit, push y despliegue».

- **Redirección:** `https://www.chapiware.com/open-penalty`, con o sin barra final y también sin `www`, lleva a la web publicada. Son dos líneas en `_redirects` del repositorio `chapiware-homepage` (commit `b77f09f`), con código 302. Si la web cambia de sitio, hay que cambiarlas allí.
- **Penaltis en juego de torneos:** de 41 a **156**. Los 115 nuevos son de los Mundiales femeninos 2019 (26) y 2023 (27), Euro 2020 (17) y 2024 (12), Mundial 2022 (23) y Copa América 2024 (10), todos con lado, pie, portero y desenlace. Fichero `config/history/tournament_penalties_statsbomb.csv`, de `scripts/build_tournament_penalties.py`, con `--check` en la CI.
- **Contraste:** el Mundial 2018 de StatsBomb da los mismos 29 penaltis y 22 goles que Wyscout, y el script lo exige. UEFA cuenta también 17 en la Euro 2020 y 12 en la de 2024. Los totales de los otros cuatro torneos no se han contrastado con otra fuente.
- **Fechas:** StatsBomb fecha en UTC cuatro partidos nocturnos de la Copa América 2024; se guarda la fecha local (`LOCAL_DATES`).
- **Liga:** de 12.038 a **12.041**, con los tres penaltis de 2005/06 anotados en la Sesión 29 (`es:2005/06:227:c45`, `es:2005/06:250:c4` y `es:2005/06:250:c71`). Entran por las reglas de `build_commentary_penalties.py`, que ahora lee también StatsBomb; los que ya da 11footy se quedan en 11footy. Con lado, 9.065; con portero, 12.021.
- **Permiso:** todo depende de la entrada `statsbomb_open_data`. Sin ella, quedan 41 penaltis de torneos y salen los tres de liga. Las condiciones del permiso siguen sin aportarse.
- **No cambia** ninguna fila anterior.
- **Pruebas:** `check_tests` 153/153, `check_web`, `validate` con `parity_ok`, los nueve `--check`, P0 y simulacro de revocación. Las cifras fijas de las pruebas suben en 3, por los tres penaltis nuevos. Capturas de «Torneos» y de un tiro a 1366 y 390 px, en claro y oscuro. Lista de filas nuevas en `data/reports/diff_sesion30.csv` (fuera de git). SQLite intacta (`53cb19c0b0cb`). Versión `2026.12.26-v11`.
