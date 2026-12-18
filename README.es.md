# Open Penalty · Distribución pública (2026.12.16-v2)

- **Presupuesto y acceso:** 0 € · Consulta y descarga abiertas sin registro ni claves de API.
- **Alcance de esta versión pública:**
  - **Cinco grandes ligas europeas 2017/18:** 541 lanzamientos en 1.826 partidos (Bundesliga, LaLiga, Ligue 1, Premier League, Serie A).
  - **Tandas de penaltis de grandes torneos internacionales (1976–2026):** 1054 lanzamientos (770 goles) en 108 tandas verificadas turno a turno: Mundiales masculinos 1982–2026 y femeninos 1995–2023, Eurocopas 1976–2024 y Copas América 1993–2024. Las tandas anteriores a 2016 y las de la Copa América y el Mundial 2026 se documentan con listas de Wikipedia (CC BY-SA 4.0, revisión fijada); en ellas un fallo figura como `not_scored` porque la fuente no distingue parada, palo o fuera.
  - **Penaltis en juego de torneos internacionales:** 41 lanzamientos (30 goles) en UEFA Euro 2016, Mundial 2018, en colección separada de las tandas.
  - **Agregados históricos numéricos permitidos:** evolución temporada a temporada 2017/18–2024/25 en LaLiga y Premier League (sin filas restringidas).
  - **Exclusiones explícitas:** 2992 registros históricos de trabajo se mantienen excluidos de esta entrega pública mientras la procedencia de contenidos individuales de David Schoch (`ODC-By 1.0`) siga pendiente de confirmación.
- **Limitaciones conocidas:**
  - 0 observaciones de movimiento del portero (`keeper_direction`) en esta versión; la zona reportada del balón nunca sustituye a la estirada.
  - Perspectiva geométrica de las etiquetas de zona del proveedor pendiente de validación visual asimétrica.
  - No es una plataforma en tiempo real ni actualizada jornada a jornada.
- **Cómo usarlo en local:** descomprime el ZIP y ejecuta `python3 -m http.server 8080` dentro de la carpeta extraída; abre `http://localhost:8080/`.
- **Privacidad y rectificación:** únicamente incluye hechos deportivos mínimos (sin fechas de nacimiento ni retratos). Para proponer una corrección con referencia verificable, utiliza GitHub Issues o el generador JSON local en la ficha de cualquier lanzamiento.
- **Créditos y licencias:** consultar `data/CREDITS_AND_LICENSES.md` y `data/data_dictionary.csv`.
