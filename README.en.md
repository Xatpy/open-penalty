# Open Penalty · Public Release (2026.12.16-v2)

- **Budget & access:** 0 EUR · Free consultation and download without registration or API keys.
- **Scope of this public release:**
  - **European Big-5 Leagues 2017/18:** 541 penalty attempts across 1,826 matches (Bundesliga, LaLiga, Ligue 1, Premier League, Serie A).
  - **International Tournament Penalty Shootouts (1976–2026):** 1054 kicks (770 goals) across 108 shootouts checked by the local rules engine: men's World Cups 1982–2026, women's World Cups 1995–2023, Euros 1976–2024 and Copa América 1993–2024. Shootouts before 2016, Copa América and World Cup 2026 are documented from Wikipedia lists (CC BY-SA 4.0, pinned revision); misses there are `not_scored` because the source does not tell saves from misses.
  - **International Tournament In-Match Penalties:** 41 kicks (30 goals) in UEFA Euro 2016, Mundial 2018, kept separate from shootouts.
  - **Explicit exclusions:** 2992 historical working records remain excluded from this public bundle while upstream provenance permissions are pending.
- **Known limitations:** 0 goalkeeper dive-direction observations (`keeper_direction`); provider shot zones remain labeled as provider zones pending independent visual orientation validation.
- **Run locally:** unzip and run `python3 -m http.server 8080`, then open `http://localhost:8080/`.
- **Credits & licenses:** see `data/CREDITS_AND_LICENSES.md` and `data/data_dictionary.csv`.
