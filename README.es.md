# Open Penalty · Distribución pública (2026.12.16-v2)

- **Presupuesto y acceso:** 0 € · Consulta y descarga abiertas sin registro ni claves de API.
- **Alcance de esta versión pública:**
  - **Cinco grandes ligas europeas 2017/18:** 541 lanzamientos en 1.826 partidos (Bundesliga, LaLiga, Ligue 1, Premier League, Serie A).
  - **Tandas de penaltis de grandes torneos internacionales (2016–2024):** 179 lanzamientos (123 goles) en 19 tandas verificadas turno a turno (Mundial 2018, Mundial 2022, UEFA Euro 2016, UEFA Euro 2020, UEFA Euro 2024).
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
