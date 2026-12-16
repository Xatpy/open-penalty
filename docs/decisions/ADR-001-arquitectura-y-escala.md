# ADR-001 · Decisión de arquitectura de datos, exportación y escala (OP-08.04, OP-08.05, OP-08.07)

Fecha: 2026-12-16 · Estado: Aceptada · Presupuesto: 0 €

## Contexto y mediciones reales (corte 2026-12-16)

| Artefacto / Operación | Medición real en entorno local |
|---|---|
| Base operativa `data/open-penalty.sqlite` (2.820 registros, 10.946 partidos) | 2,24 MB |
| Reconstrucción integral 5 ligas + 25 temporadas LaLiga desde caché (`--offline`) | ~6–8 s |
| Paquete público completo `dist/open-penalty-public-v1.zip` (web + 541 liga + 39 tandas) | **112,7 KB** |
| Primera pantalla web (`web/index.html` + CSS + JS + índices `demo-local` 2.820 filas) | 246,1 KB raw / **39,3 KB gzip** (presupuesto < 500 KB) |
| Lecturas concurrentes en cliente web estático | Escalado horizontal nativo por CDN/archivos estáticos, 0 bloqueos |

## Decisiones

1. **Conservar SQLite como motor operativo por lotes (`O04`):** Con 2,24 MB y escrituras exclusivamente por lotes deterministas (sin escrituras concurrentes de usuarios finales), migrar hoy a PostgreSQL añadiría complejidad operativa sin beneficio medible. Criterio de revisión futura: superar 500.000 ejecuciones o requerir escritura concurrente multiusuario.
2. **Archivos estáticos particionados por edición frente a API dinámica (`O03`):** Con 39,3 KB gzip en primera pantalla y particiones JSON por edición de ~90–150 KB, toda la exploración, filtrado y descarga CSV funciona en el navegador a coste **0 €** y sin riesgo de caída de servidor. Una API REST paginada por cursor (`/v1/attempts`) solo se justificará cuando las consultas superen la memoria de cliente o exista demanda externa sostenida con hosting gratuito viable.
3. **CSV UTF-8 como formato tabular base; Parquet opcional bajo demanda (`OP-08.04`):** CSV garantiza cero dependencias externas (solo biblioteca estándar Python) y apertura universal en Python, R, SQL y hojas de cálculo (con protección contra fórmulas `P03`). Se añadirá exportación Parquet (`pyarrow` o `duckdb`, licencias Apache 2.0 / MIT) cuando el archivo redistribuible supere 50.000 filas o investigadores lo soliciten.
4. **Aislamiento estricto de entornos:** `web/annotator.html`, `web/data/demo/`, `data/raw/` y `data/open-penalty.sqlite` quedan **siempre excluidos** de `dist/open-penalty-public-v1.zip` (verificado automáticamente por `pipeline/release.py:run_p0_gate`).
