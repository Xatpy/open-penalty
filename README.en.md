# Open Penalty · Public Release (2026.12.16-v2)

- **Budget & access:** 0 EUR · Free consultation and download without registration or API keys.
- **Scope of this public release:**
  - **League penalties:** 10600 attempts across the big five leagues: LaLiga 2000/01–2024/25, Premier League 2002/03–2024/25, Bundesliga and Serie A 2003/04–2024/25 and Ligue 1 2004/05–2024/25. The five 2017/18 leagues come from Wyscout Open Data (CC BY 4.0); the rest builds on David Schoch's football-data (ODC-By 1.0). For LaLiga and Premier League 2018/19–2024/25 Open Penalty adds documented goalkeepers and outcomes with reference links; elsewhere no goalkeeper is given and takers are linked to a person record by name: the full name in the same source's scorer list and the short name within each league (6 attempts by indistinguishable namesakes stay unlinked). Seasons without incident data and relegation play-offs are excluded.
  - **International Tournament Penalty Shootouts (1976–2026):** 1054 kicks (770 goals) across 108 shootouts checked by the local rules engine: men's World Cups 1982–2026, women's World Cups 1995–2023, Euros 1976–2024 and Copa América 1993–2024. Shootouts before 2016, Copa América and World Cup 2026 are documented from Wikipedia lists (CC BY-SA 4.0, pinned revision); misses there are `not_scored` because the source does not tell saves from misses.
  - **International Tournament In-Match Penalties:** 41 kicks (30 goals) in UEFA Euro 2016, Mundial 2018, kept separate from shootouts.
  - **Records excluded by rights:** 0. Outcomes flagged as inferred (`goal_inferred`, `not_scored_inferred`) are deduced from the score, not observed directly.
- **Known limitations:** 0 goalkeeper dive-direction observations (`keeper_direction`); provider shot zones remain labeled as provider zones pending independent visual orientation validation.
- **Run locally:** unzip and run `python3 -m http.server 8080`, then open `http://localhost:8080/`.
- **Credits & licenses:** see `data/CREDITS_AND_LICENSES.md` and `data/data_dictionary.csv`.
