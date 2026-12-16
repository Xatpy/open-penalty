# Traspaso de Open Penalty

## Cómo empezar

Abre en tu herramienta la carpeta que contiene README.md, pipeline/, config/, tests/ y plan/. Si usas la misma carpeta del proyecto, conserva la caché y verifica antes de descargar. Si utilizas el ZIP de traspaso, extráelo en una carpeta nueva. El ZIP contiene los documentos, configuración, código y pruebas existentes. Excluye la base SQLite, los archivos originales, los CSV de resultados, secretos y cachés. No lo descomprimas encima de una copia más reciente.

Para conversar solo sobre el diseño, basta con adjuntar el ZIP de planificación. Para implementar hace falta que el agente tenga acceso a los archivos del proyecto. Ningún mensaje de una conversación previa es imprescindible. No es necesario adjuntar ficheros de proveedores, datos privados ni vídeos al modelo. El promotor decide qué documentación y código comparte.

## Mensaje inicial para pegar en Gemini

> Continúa Open Penalty como responsable técnico del producto y de los datos. Trabaja en español. La visión es construir un archivo abierto y reutilizable de penaltis de fútbol con consultas para aficionados, profesionales e investigadores. La prioridad activa es Primera División española y la identificación histórica del portero efectivo en cada lanzamiento. El límite de desembolso es 0 €. No contrates, compres, aceptes pruebas de pago, pidas tarjetas, despliegues ni envíes mensajes a terceros. No publiques los datos de trabajo. No uses servicios comerciales o modelos de pago como dependencia del producto.
>
> Lee primero plan/INICIO_GEMINI.md, las secciones 1–5 de plan/PLAN_MAESTRO.md, plan/BACKLOG.csv y las pruebas relacionadas de plan/PRUEBAS.md. Inspecciona la estructura, el código, las vistas y los tests reales. Si un documento antiguo contradice la situación actual, señala la diferencia y conserva las decisiones ya realizadas. No empieces desde cero. Si solo tienes documentos y no puedes leer el código, indica esa limitación y no inventes ejecuciones ni resultados.
>
> Empieza por OP-00.01 a OP-00.04 y la investigación OP-01.01. Trabaja sobre una copia o directorio temporal para pruebas destructivas. Haz una auditoría reproducible y una prueba de control independiente de la salida anterior. En cuanto estén cubiertas esas dependencias, implementa en incrementos el reloj e intervalos del portero y contrástalos con los 113 tiros de 2017/18. El objetivo siguiente es un lote de 20 partidos de 2018/19, incluido Girona–Real Madrid del 26/08/2018. No afirmes que hay alineaciones disponibles para esa edición sin comprobarlo. Si una fuente no permite el uso pretendido, registra la limitación y avanza con lo que sí esté permitido. No fuerces el portero titular ni infieras el movimiento del lado del balón.
>
> Preserva los identificadores OP, las claves de evento, los datos originales y los registros de decisiones. Mantén separados el dato observado, la inferencia, el conflicto y el permiso de redistribución. No edites la base generada a mano. Añade pruebas por cambio, ejecuta las relevantes, comprueba los conteos y actualiza la documentación. No modifiques una expectativa solo para lograr que pase una prueba. No necesitas implementar todo el plan en una conversación. Cierra unidades demostrables y deja un punto de reanudación. Al terminar cada entrega indica tareas realizadas, archivos, comandos ejecutados, resultados reales, cobertura, riesgos, coste, bloqueos y siguiente ID recomendado.

## Qué debe hacer la primera sesión

1. Confirmar que está en la raíz correcta y listar los cambios del usuario sin sobrescribirlos. Si falta historial Git, no inventar una rama o un commit. Hacer copia local antes de sustituir instantáneas.
2. Leer el código de carga y las configuraciones. Distinguir la CLI real de los nombres futuros del plan. Detectar si existe data/raw y si data/open-penalty.sqlite es accesible. Verificar los resultados locales si ya existen.
3. En una copia con caché, probar primero python3 -m unittest -v. En una copia sin caché, ejecutar la descarga gratuita con python3 -m pipeline si hay red autorizada. Si la red no está disponible, probar los tests unitarios y registrar integraciones omitidas. No reemplazar fuentes que fallen por ejemplos inventados sin distinguirlos.
4. Capturar manifiesto, resultado y diferencias. Comprobar la reconstrucción en otra copia. Identificar dónde se guardarán los nuevos objetos antes de cambiar el esquema.
5. Crear el archivo de seguimiento a partir de [ESTADO.md](ESTADO.md). Dejar intacta la tabla original de tareas como planificación si resulta más práctico. Al continuar en otra sesión cargar el estado antes de elegir una tarea.

## Comandos existentes

Desde la raíz, en una carpeta de trabajo, con Python 3.11 o superior. La primera alternativa descarga los archivos cuando faltan. La segunda solo acepta caché previamente disponible. Ambas reconstruyen SQLite y pueden sustituir el fichero generado.

```sh
python3 --version
python3 -m pipeline --help
python3 -m pipeline.report --help
```

Elegir una de las dos alternativas de construcción cuando toque reconstruir:

```sh
python3 -m pipeline
# Alternativa con todos los originales disponibles
python3 -m pipeline --offline
```

Verificación y consultas:

```sh
python3 -m unittest -v
python3 -m pipeline.report summary
python3 -m pipeline.report laliga_summary
python3 -m pipeline.report laliga_takers
python3 -m pipeline.report identity_decisions
python3 -m pipeline.report laliga_review
```

Consultas de control sobre SQLite, con apertura de solo lectura y sin necesidad de instalar un ejecutable adicional:

```sh
python3 - <<'PY'
import sqlite3
from contextlib import closing
with closing(sqlite3.connect("file:data/open-penalty.sqlite?mode=ro", uri=True)) as db:
    for sql in (
        "PRAGMA integrity_check",
        "PRAGMA foreign_key_check",
        "SELECT count(*), count(DISTINCT event_key) FROM all_records",
        "SELECT count(*),count(person_id),count(DISTINCT person_id),count(keeper_id),count(keeper_direction) FROM laliga",
        "SELECT identity_basis,count(*) FROM laliga GROUP BY 1",
        "SELECT competition,count(*),sum(outcome='goal') FROM penalties GROUP BY 1",
        "SELECT season,records,with_keeper FROM laliga_summary ORDER BY season",
        "SELECT count(*) FROM sources",
    ):
        print(sql, db.execute(sql).fetchall())
PY
```

Valores de orientación para el corte inicial: integridad ok, sin violaciones de claves externas, 2.820 claves únicas en el conjunto consolidado, 2.392 registros españoles, 2.391 con persona, 515 personas distintas, 113 porteros asignados en filas españolas, 0 movimientos de portero y 34 archivos en sources. Consultar el plan para conocer las excepciones. En una copia vacía algunos enlaces a informes locales de otros documentos no funcionarán hasta regenerarlos.

## Mensaje para reanudar después de cada sesión

> Lee plan/ESTADO.md y comprueba el estado real de los archivos. Continúa por el primer ID preparado de plan/BACKLOG.csv que responda a la prioridad activa. Verifica sus dependencias, ejecuta el cambio mínimo completo, prueba su criterio de aceptación en plan/PRUEBAS.md y documenta cualquier discrepancia. Mantén presupuesto 0 €, fuentes trazables y decisiones reversibles. Si una dependencia sigue bloqueada, elige la siguiente tarea independiente que acerque a la misma entrega. No declares completada una investigación que solo tiene una hipótesis.

## Interpretación de los documentos

- [PLAN_MAESTRO.md](PLAN_MAESTRO.md) explica producto, diseño, prioridades, riesgos y operación.
- [BACKLOG.csv](BACKLOG.csv) contiene 77 unidades futuras. OP-01.03 corresponde a la tercera tarea de E1. P0 es imprescindible para la versión pública propuesta, P1 mejora posterior y P2 investigación. Las dependencias se separan por espacios.
- [PRUEBAS.md](PRUEBAS.md) especifica los comportamientos esperados, muchos todavía sin implementar. Los tests reales están en tests/.
- [ESTADO.md](ESTADO.md) sirve de memoria entre sesiones. Los estados de partida del backlog son pendientes porque corresponden al trabajo nuevo, no porque el proyecto empiece vacío.
