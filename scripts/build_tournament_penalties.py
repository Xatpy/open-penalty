"""Build config/history/tournament_penalties_statsbomb.csv: penalties of international matches, shoot-outs apart.

From StatsBomb Open Data (scripts/fetch_statsbomb.py), only for tournaments it covers whole: Women's World Cup
2019 and 2023, Euro 2020 and 2024, World Cup 2022 and Copa America 2024. World Cup 2018 is read too, as a test:
it must give the same penalties as Wyscout, which is the one published (pipeline/tournament_penalties.py).

Usage:
  python3 scripts/build_tournament_penalties.py           # write the CSV
  python3 scripts/build_tournament_penalties.py --check   # rules; with the download at hand, byte equality
"""
import argparse
import csv
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.tournament_penalties import CSV_COLS, PERIOD_END, STATSBOMB_CSV, STATSBOMB_LICENSE, STATSBOMB_TOTALS  # noqa: E402
from pipeline.zones import classify  # noqa: E402
from scripts.build_shot_zones import DATASETS, RAW, STATSBOMB, statsbomb_shot  # noqa: E402

NAMES = {("Women's World Cup", "2019"): "Mundial femenino 2019", ("Women's World Cup", "2023"): "Mundial femenino 2023",
         ("Euro", "2020"): "UEFA Euro 2020", ("Euro", "2024"): "UEFA Euro 2024", ("World Cup", "2022"): "Mundial 2022",
         ("Copa America", "2024"): "Copa América 2024"}
CONTROL = ("World Cup", "2018")
# StatsBomb dates these evening matches of the United States in UTC, a day later.
LOCAL_DATES = {3939979: '2024-06-26', 3939983: '2024-06-28', 3939986: '2024-06-29', 3942228: '2024-07-04'}
# Players without the usual name in its line-ups.
SHORT = {"Catalina Pérez Jaramillo": "Catalina Pérez", "Francisca Alejandra Lara Lara": "Francisca Lara", "Ingrid Filippa Angeldal": "Filippa Angeldal",
         "Julio José González Vela-Alvizu": "Julio González", "Patrick Gilmar Sequeira Mejías": "Patrick Sequeira"}
PERIODS = {1: ("1H", 0), 2: ("2H", 45), 3: ("E1", 90), 4: ("E2", 105)}
OUTCOMES = {"Goal": "goal", "Saved": "save_confirmed", "Saved to Post": "save_confirmed", "Post": "woodwork",
            "Off T": "off_target", "Wayward": "off_target"}


def country(name: str) -> str:
    return name.removesuffix(" Women's").removesuffix(" W")


def matches() -> list:
    path = RAW / DATASETS[STATSBOMB][0]
    if hashlib.sha256(path.read_bytes()).hexdigest() != DATASETS[STATSBOMB][3]:
        raise ValueError(f"Huella inesperada: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def penalty(match: dict, kick: dict, competition: str) -> dict:
    shot = kick["shot"]
    period, _ = PERIODS[shot["period"]]
    minute, end = shot["minute"] + 1, PERIOD_END[period]
    home, away = country(match["home"]), country(match["away"])
    team = country(shot["team"]["name"])
    keeper, = (e["player"] for e in kick["related"] if e["type"]["name"] == "Goal Keeper")
    told = statsbomb_shot(match, kick)
    side, height, target = classify(told["zone"], told["scored"])
    return {
        "event_key": f"sb:{shot['id']}", "competition": competition, "season": match["season"],
        "stage": "Fase de grupos" if match["stage"] == "Group Stage" else "Fase eliminatoria",
        "local_date": LOCAL_DATES.get(match["match_id"], match["date"]), "match_id": match["match_id"],
        "match_label": f"{home} - {away}, {match['score'][0]} - {match['score'][1]}", "home": home, "away": away,
        "team": team, "defending_team": away if team == home else home, "period": period, "minute": minute,
        "clock": f"{end}+{minute - end}'" if minute > end else f"{minute}'",
        "taker_id": "", "taker": SHORT.get(told["player"], told["player"]), "keeper_id": "",
        "keeper": SHORT.get(keeper["name"], match["nicknames"].get(str(keeper["id"]), keeper["name"])), "keeper_method": "lineup+event",
        "foot": told["foot"], "provider_side": side, "height": height, "target": target,
        "outcome": OUTCOMES[shot["shot"]["outcome"]["name"]], "source_license": STATSBOMB_LICENSE, "reference_url": told["url"]}


def build() -> bytes:
    rows, control = [], Counter()
    for match in matches():
        for kick in match["penalties"]:
            if kick["shot"]["period"] < 5:
                tournament = match["competition"], match["season"]
                if tournament == CONTROL:
                    control[kick["shot"]["shot"]["outcome"]["name"] == "Goal"] += 1
                elif tournament in NAMES:
                    rows.append(penalty(match, kick, NAMES[tournament]))
    if control != {True: 22, False: 7}:
        raise ValueError(f"El Mundial 2018 no es el de Wyscout: {control}")
    rows.sort(key=lambda r: (r["local_date"], r["match_id"], list(PERIOD_END).index(r["period"]), r["minute"], r["event_key"]))
    out = io.StringIO()
    w = csv.DictWriter(out, CSV_COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def check_rows() -> int:
    """What can be proved without the download."""
    with (ROOT / STATSBOMB_CSV).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    goals = Counter()
    for r in rows:
        if ({r["team"], r["defending_team"]} != {r["home"], r["away"]} or not r["taker"] or not r["keeper"] or r["taker"] == r["keeper"]
                or r["period"] not in PERIOD_END or r["outcome"] not in OUTCOMES.values() or r["provider_side"] not in ("left", "center", "right")
                or r["target"] != {"woodwork": "post", "off_target": "out"}.get(r["outcome"], "goal")):
            raise SystemExit(f"{r['event_key']}: fila mal formada")
        goals[r["match_id"], r["match_label"], r["team"] == r["away"]] += r["outcome"] == "goal"
    for (_, label, away), n in goals.items():
        if n > int(label.rsplit(", ", 1)[1].split(" - ")[away]):
            raise SystemExit(f"{label}: más goles de penalti que goles")
    totals = {c: (sum(r["competition"] == c for r in rows), sum(r["competition"] == c and r["outcome"] == "goal" for r in rows))
              for c in {r["competition"] for r in rows}}
    if totals != STATSBOMB_TOTALS:
        raise SystemExit(f"Totales distintos: {totals}")
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        (ROOT / STATSBOMB_CSV).write_bytes(build())
    print(f"{check_rows()} penaltis cumplen las reglas")
    if args.check:
        if not (RAW / DATASETS[STATSBOMB][0]).exists():
            print("Sin la descarga no se regenera")
        elif (ROOT / STATSBOMB_CSV).read_bytes() != build():
            raise SystemExit(f"{STATSBOMB_CSV} no coincide con lo regenerado")
    print("OK")


if __name__ == "__main__":
    main()
