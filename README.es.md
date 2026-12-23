# Open Penalty · Distribución pública (2026.12.24-v1)

- **Presupuesto y acceso:** 0 € · Consulta y descarga abiertas sin registro ni claves de API.
- **Alcance de esta versión pública:**
  - **Penaltis de liga:** 10600 lanzamientos de las cinco grandes ligas: LaLiga 2000/01–2024/25, Premier League 2002/03–2024/25, Bundesliga y Serie A 2003/04–2024/25 y Ligue 1 2004/05–2024/25. Las cinco ligas de 2017/18 proceden de Wyscout Open Data (CC BY 4.0). El resto se basa en football-data de David Schoch (ODC-By 1.0). En LaLiga y Premier 2018/19–2024/25 Open Penalty añade porteros y desenlaces documentados, cada uno con su enlace de referencia; en las demás temporadas no hay portero y el lanzador se une a su ficha por nombre: el nombre completo de la lista de goleadores de la misma fuente y el nombre abreviado dentro de cada liga (un tiro de homónimos sin distinguir queda sin ficha; la columna `taker_identity_basis` dice cómo se atribuyó cada uno). Se excluyen las temporadas en que la fuente no registra incidencias y los partidos de promoción.
  - **Tandas de penaltis de grandes torneos internacionales (1976–2026):** 1054 lanzamientos (770 goles) en 108 tandas verificadas turno a turno: Mundiales masculinos 1982–2026 y femeninos 1995–2023, Eurocopas 1976–2024 y Copas América 1993–2024. Las tandas anteriores a 2016 y las de la Copa América y el Mundial 2026 se documentan con listas de Wikipedia (CC BY-SA 4.0, revisión fijada); en ellas un fallo figura como `not_scored` porque la fuente no distingue parada, palo o fuera.
  - **Penaltis en juego de torneos internacionales:** 41 lanzamientos (30 goles) en UEFA Euro 2016, Mundial 2018, en colección separada de las tandas.
  - **Agregados históricos numéricos permitidos:** conversión por liga y temporada en las cinco ligas y comparativa LaLiga vs Premier League 2017/18–2024/25.
  - **Registros excluidos por derechos:** 0. Los resultados marcados como inferidos (`goal_inferred`, `not_scored_inferred`) se deducen del marcador y no de una observación directa del tiro.
- **Limitaciones conocidas:**
  - En 42 temporadas antiguas la fuente apenas anota los penaltis fallados. Sus tiros se publican con `misses_underrecorded = 1`, pero no deben usarse para medir la conversión.
  - 0 observaciones de movimiento del portero (`keeper_direction`) en esta versión; la zona reportada del balón nunca sustituye a la estirada.
  - Perspectiva geométrica de las etiquetas de zona del proveedor pendiente de validación visual asimétrica.
  - No es una plataforma en tiempo real ni actualizada jornada a jornada.
- **Cómo usarlo en local:** descomprime el ZIP y ejecuta `python3 -m http.server 8080` dentro de la carpeta extraída; abre `http://localhost:8080/`.
- **Privacidad y rectificación:** los datos son hechos deportivos mínimos, sin fechas de nacimiento. 2008 de 2339 fichas llevan una foto con licencia libre de Wikimedia Commons, con su autor y licencia en `data/people_photos.json`; la licencia cubre los derechos de autor, no los de imagen. Cualquier foto se retira si la persona lo pide o si no es ella. Para proponer una corrección con referencia verificable, utiliza GitHub Issues o el generador JSON local en la ficha de cualquier lanzamiento.
- **Créditos y licencias:** consultar `data/CREDITS_AND_LICENSES.md` y `data/data_dictionary.csv`.
