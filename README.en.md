# Open Penalty · Public Release (2026.12.16-v2)

- **Budget & access:** 0 EUR · Free consultation and download without registration or API keys.
- **Scope of this public release:**
  - **European Big-5 Leagues 2017/18:** 541 penalty attempts across 1,826 matches (Bundesliga, LaLiga, Ligue 1, Premier League, Serie A).
  - **International Tournament Penalty Shootouts (2016–2024):** 179 kicks (123 goals) across 19 shootouts checked by the local rules engine (Mundial 2018, Mundial 2022, UEFA Euro 2016, UEFA Euro 2020, UEFA Euro 2024).
  - **International Tournament In-Match Penalties:** 41 kicks (30 goals) in UEFA Euro 2016, Mundial 2018, kept separate from shootouts.
  - **Explicit exclusions:** 2992 historical working records remain excluded from this public bundle while upstream provenance permissions are pending.
- **Known limitations:** 0 goalkeeper dive-direction observations (`keeper_direction`); provider shot zones remain labeled as provider zones pending independent visual orientation validation.
- **Run locally:** unzip and run `python3 -m http.server 8080`, then open `http://localhost:8080/`.
- **Credits & licenses:** see `data/CREDITS_AND_LICENSES.md` and `data/data_dictionary.csv`.
