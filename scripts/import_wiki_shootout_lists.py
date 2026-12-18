"""Import historical shoot-outs from pinned Wikipedia list revisions into a curated Open Penalty config.

Offline-reproducible: wikitext is cached by revision id under data/raw/wikipedia/. The output
config/shootouts/historical_lists.json is the reviewed artefact; the pipeline never reads Wikipedia.
Usage: python3 scripts/import_wiki_shootout_lists.py [--fetch]
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/raw/wikipedia"
OUT = ROOT / "config/shootouts/historical_lists.json"
# key: (title, pinned revision id). Already-published editions are cross-checked, not duplicated.
PAGES = {
    "wc": ("List of FIFA World Cup penalty shoot-outs", 1365176818),
    "euro": ("List of UEFA European Championship penalty shoot-outs", 1376891703),
    "wwc": ("List of FIFA Women's World Cup penalty shoot-outs", 1390982227),
    "copa": ("List of Copa América penalty shoot-outs", 1385351347),
}
SHA256 = {
    "wc": "9a5e784f1bf8ae7902b4b054b36f8434fead9aa76c6fb688e27d6d484659a0fd",
    "euro": "e93e2ddb4d85ce95f2374be8f0536a126fb6ed7dac49b04d3e04530e38fba4f7",
    "wwc": "abfea14bd5127443df599c46e28aca63cb180bf43bc1d915b9330aa268294e41",
    "copa": "790b5d9c8807a3e3ec42864d3fc6c13b0511881948d2f7d7e04cb95dcb2d596c",
}
EXISTING_EDITIONS = {("wc", "2018"), ("wc", "2022"), ("euro", "2016"), ("euro", "2020"), ("euro", "2024")}
FIRST_MARK = re.compile(r"#C3C3C3|silver", re.I)
LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
TEAM = re.compile(r"\{\{fbw?\|([A-Z]{3})")
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July",
                                         "August", "September", "October", "November", "December"], 1)}


def revision_url(title: str, revid: int) -> str:
    return "https://en.wikipedia.org/w/index.php?" + urllib.parse.urlencode({"title": title.replace(" ", "_"), "oldid": revid})


def wikitext(key: str, fetch: bool) -> str:
    title, revid = PAGES[key]
    path = CACHE / f"{key}-{revid}.wikitext"
    if not path.exists():
        if not fetch:
            raise FileNotFoundError(f"{path} no existe; ejecutar con --fetch")
        req = urllib.request.Request(
            "https://en.wikipedia.org/w/index.php?" + urllib.parse.urlencode({"oldid": revid, "action": "raw"}),
            headers={"User-Agent": "OpenPenaltyResearch/0.1"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
        if hashlib.sha256(data).hexdigest() != SHA256[key]:
            raise ValueError(f"SHA256 incorrecto en la revisión {revid}")
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256[key]:
        raise ValueError(f"SHA256 incorrecto en caché: {path}")
    return data.decode("utf-8")


def clean_name(s: str) -> str:
    s = re.sub(r"\s*\([^)]*\)", "", s).strip()
    return s


def _top_split(body: str, seps=("||", "!!")) -> list[str]:
    parts, depth, cur, i = [], 0, "", 0
    while i < len(body):
        two = body[i:i + 2]
        if two in ("{{", "[["):
            depth += 1; cur += two; i += 2; continue
        if two in ("}}", "]]"):
            depth = max(0, depth - 1); cur += two; i += 2; continue
        if depth == 0 and two in seps:
            parts.append(cur); cur = ""; i += 2; continue
        cur += body[i]; i += 1
    parts.append(cur)
    return parts


ATTRS = re.compile(r'\s*(?:[a-z-]+\s*=\s*(?:"[^"]*"|[^\s"]+)\s*)+')


def _strip_attrs(part: str) -> str:
    depth, i = 0, 0
    while i < len(part):
        two = part[i:i + 2]
        if two in ("{{", "[["):
            depth += 1; i += 2; continue
        if two in ("}}", "]]"):
            depth -= 1; i += 2; continue
        if depth == 0 and part[i] == "|":
            return part[i + 1:] if ATTRS.fullmatch(part[:i]) else part
        i += 1
    return part


def split_cells(row: str) -> list[str]:
    cells = []
    for line in row.split("\n"):
        if line.startswith("----") and cells:
            cells[-1] += "\n" + line
            continue
        if line[:1] in "|!":
            for part in _top_split(line[1:]):
                cells.append(_strip_attrs(part))
        elif cells:
            cells[-1] += "\n" + line
    return cells


def parse_takers(cell: str) -> tuple[list[dict], bool, int | None]:
    # sudden death separator "----" ; entries split by <br>
    entries = []
    first_marked = False
    sd_start = None
    parts = re.split(r"\n----\n?|----", cell)
    for pi, part in enumerate(parts):
        if pi == 1:
            sd_start = len(entries)
        for item in re.split(r"<br\s*/?>", part):
            if "pengoal" not in item and "penmiss" not in item:
                continue
            link = LINK.search(item)
            if not link:
                raise ValueError(f"taker sin enlace: {item!r}")
            title, label = link.group(1), link.group(2)
            entries.append({
                "taker": clean_name(title),
                "label": (label or clean_name(title)).strip(),
                "outcome": "goal" if "pengoal" in item else "missed",
                "first": bool(FIRST_MARK.search(item)),
            })
    first_marked = bool(entries) and entries[0]["first"]
    if any(e["first"] for e in entries[1:]):
        raise ValueError("marca de primer lanzador en posición no inicial")
    return entries, first_marked, sd_start


def parse_date(cell_text: str, row: str) -> str | None:
    m = re.search(r"\{\{dts\|[^}]*?(\d{4})-(\d{2})-(\d{2})", row)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"\{\{dts\|(?:format=\w+\|)?(\d{4})\|(\d{1,2})\|(\d{1,2})", row)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = re.search(r"\{\{dts\|(?:format=\w+\|)?(\d{4})\|([A-Z][a-z]+)\|(\d{1,2})", row)
    if m and m.group(2) in MONTHS:
        return f"{m.group(1)}-{MONTHS[m.group(2)]:02d}-{int(m.group(3)):02d}"
    m = re.search(r"\b(\d{1,2}) (" + "|".join(MONTHS) + r")(?:,? (\d{4}))?", row)
    if m:
        return (m.group(3), MONTHS[m.group(2)], int(m.group(1)))  # year may be None
    m = re.search(r"\b(" + "|".join(MONTHS) + r") (\d{1,2}),? (\d{4})", row)
    if m:
        return f"{m.group(3)}-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}"
    return None


def parse_page(text: str) -> list[dict]:
    out = []
    edition_link = None
    last_round = None
    for row in re.split(r"\n\|-[^\n]*", text):
        if row.count("pengoal") + row.count("penmiss") < 4 or "{{fb" not in row:
            continue
        cells = split_cells(row)
        taker_idx = [i for i, c in enumerate(cells) if ("pengoal" in c or "penmiss" in c)]
        if len(taker_idx) != 2:
            raise ValueError(f"{len(taker_idx)} celdas de lanzadores en {row[:200]!r}")
        teams = TEAM.findall("\n".join(cells[:taker_idx[0]]))
        if len(teams) < 2:
            raise ValueError(f"equipos no encontrados {row[:200]!r}")
        winner, loser = teams[0], teams[1]
        gk_w = LINK.search(cells[taker_idx[0] - 1])
        gk_l = LINK.search(cells[taker_idx[1] + 1]) if taker_idx[1] + 1 < len(cells) else None
        non_taker = [c for i, c in enumerate(cells) if i not in taker_idx and "<ref" not in c[:5]]
        new_ed = None
        for c in non_taker:
            m = re.match(r"\s*\[\[((?:(?:19|20)\d\d [^\]|#]+)|(?:UEFA Euro (?:19|20)\d\d)|(?:Copa América Centenario))\|", c)
            if m and "#" not in m.group(1) and not re.search(r"knockout|final|stage|phase", m.group(1)):
                new_ed = m.group(1)
                break
        if new_ed:
            if new_ed != edition_link:
                last_round = None
            edition_link = new_ed
        rnd_plain = None
        for c in non_taker:
            txt = re.sub(r"\{\{[Hh]s\|\d\}\}|\[\[[^\]|]*\||\]\]|\[\[|\{\{efn[^}]*\}\}", "", c).strip()
            if (re.fullmatch(r"(?i)(final|semi-finals?|quarter-finals?|round of \d+|(3rd|third) place play-off|second round|first round|knockout stage)", txt)
                    and "fb|" not in c):
                rnd_plain = txt
                break
        if rnd_plain is None:
            rnd_plain = last_round
        last_round = rnd_plain
        rnd = None
        report = LINK.search(next((c for c in cells[:taker_idx[0]] if re.search(r"\d+[–-]\d+", c) and "[[" in c and "fb|" not in c), "")) if True else None
        wt, wf, wsd = parse_takers(cells[taker_idx[0]])
        lt, lf, lsd = parse_takers(cells[taker_idx[1]])
        score = re.search(r"'''(?:\{\{nowrap\|)?(\d+)[–-](\d+)", row) or re.search(r"\n!\s*(\d+)[–-](\d+)", row)
        aet = None
        for c in cells[:taker_idx[0]]:
            m = re.search(r"(?:\|)(\d+)[–-](\d+)\]\]|^\s*(?:\{\{nowrap\|)?(\d+)[–-](\d+)", c)
            if m and "CNone" not in c and "'''" not in c:
                g = [x for x in m.groups() if x is not None]
                aet = f"{g[0]}-{g[1]}"
                break
        out.append({
            "edition_link": edition_link,
            "round": rnd.group(2) if rnd else rnd_plain,
            "round_anchor": rnd.group(1) if rnd else None,
            "report_link": report.group(1) if report else None,
            "winner": winner, "loser": loser,
            "score_aet_winner_first": aet,
            "pens": (int(score.group(1)), int(score.group(2))) if score else None,
            "gk_winner": clean_name(gk_w.group(1)) if gk_w else None,
            "gk_loser": clean_name(gk_l.group(1)) if gk_l else None,
            "date": parse_date("", row),
            "winner_kicks": wt, "loser_kicks": lt,
            "first": winner if wf else (loser if lf else None),
        })
    return out



TEAMS = {  # code: (es, en)
    "ARG": ("Argentina", "Argentina"), "AUS": ("Australia", "Australia"), "BEL": ("Bélgica", "Belgium"),
    "BRA": ("Brasil", "Brazil"), "BUL": ("Bulgaria", "Bulgaria"), "CAN": ("Canadá", "Canada"),
    "CHI": ("Chile", "Chile"), "CHN": ("China", "China PR"), "COL": ("Colombia", "Colombia"),
    "CRC": ("Costa Rica", "Costa Rica"), "CRO": ("Croacia", "Croatia"), "CZE": ("Chequia", "Czech Republic"),
    "DEN": ("Dinamarca", "Denmark"), "ECU": ("Ecuador", "Ecuador"), "EGY": ("Egipto", "Egypt"),
    "ENG": ("Inglaterra", "England"), "ESP": ("España", "Spain"), "SPA": ("España", "Spain"),
    "FRA": ("Francia", "France"), "FRG": ("Alemania Occidental", "West Germany"), "GER": ("Alemania", "Germany"),
    "GHA": ("Ghana", "Ghana"), "GRE": ("Grecia", "Greece"), "HON": ("Honduras", "Honduras"),
    "IRL": ("Irlanda", "Republic of Ireland"), "ITA": ("Italia", "Italy"), "JPN": ("Japón", "Japan"),
    "KOR": ("Corea del Sur", "South Korea"), "MAR": ("Marruecos", "Morocco"), "MEX": ("México", "Mexico"),
    "NED": ("Países Bajos", "Netherlands"), "NGA": ("Nigeria", "Nigeria"), "NOR": ("Noruega", "Norway"),
    "PAR": ("Paraguay", "Paraguay"), "PER": ("Perú", "Peru"), "POL": ("Polonia", "Poland"),
    "POR": ("Portugal", "Portugal"), "ROU": ("Rumanía", "Romania"), "RUS": ("Rusia", "Russia"),
    "SUI": ("Suiza", "Switzerland"), "SVN": ("Eslovenia", "Slovenia"), "SWE": ("Suecia", "Sweden"),
    "TCH": ("Checoslovaquia", "Czechoslovakia"), "TUR": ("Turquía", "Turkey"), "UKR": ("Ucrania", "Ukraine"),
    "URU": ("Uruguay", "Uruguay"), "USA": ("Estados Unidos", "United States"), "VEN": ("Venezuela", "Venezuela"),
    "YUG": ("Yugoslavia", "Yugoslavia"),
}
ROUND_ES = {
    "final": "Final", "semi-finals": "Semifinales", "semi-final": "Semifinales",
    "quarter-finals": "Cuartos de final", "quarter-final": "Cuartos de final",
    "round of 16": "Octavos de final", "round of 32": "Dieciseisavos de final",
    "3rd place play-off": "Tercer puesto", "third place play-off": "Tercer puesto",
}
DATE_FIX = {("wwc", "1999 FIFA Women's World Cup", "Final"): ("1999-07-10", "La tabla fuente indica 2015-06-14; la final se jugó el 10/07/1999.")}
def edition_year(key, link):
    if link == "Copa América Centenario":
        return "2016"
    return re.search(r"(19|20)\d\d", link).group(0)


def comp_label(key, year):
    return {"wc": f"Mundial {year}", "euro": f"UEFA Euro {year}", "wwc": f"Mundial femenino {year}",
            "copa": f"Copa América {year}" if year != "2016" else "Copa América Centenario 2016"}[key]


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()




def build_specs(fetch: bool = False) -> tuple[list[dict], list[dict]]:
    """Return (new specs, specs of already-published editions kept for cross-checking)."""
    specs, crosscheck = [], []
    for key in PAGES:
        title, revid = PAGES[key]
        for s in parse_page(wikitext(key, fetch)):
            year = edition_year(key, s["edition_link"])
            rnd = ROUND_ES[s["round"].lower()]
            date = s["date"]
            note = ""
            fix = DATE_FIX.get((key, s["edition_link"], s["round"]))
            if fix:
                date, note = fix
            if isinstance(date, tuple):
                date = f"{year}-{date[1]:02d}-{date[2]:02d}"
            if not date.startswith(year) and not (key == "euro" and year == "2020" and date.startswith("2021")):
                raise ValueError(f"fecha fuera de edición {key} {year} {date}")
            w, l = s["winner"], s["loser"]
            home, away = w, l
            m = re.match(r"(.+?) vs\.? (.+)", (s.get("report_link") or "").split("#")[-1])
            if m:
                en = {v[1]: c for c, v in TEAMS.items() if c in (w, l)}
                if m.group(1) in en and m.group(2) in en:
                    home, away = en[m.group(1)], en[m.group(2)]
            hs, as_ = TEAMS[home][0], TEAMS[away][0]
            a, b = s["score_aet_winner_first"].split("-")
            if home != w:
                a, b = b, a
            spec = {
                "shootout_id": f"{key}{year}:{re.sub(r'[^a-z0-9]+', '', rnd.lower())[:6]}:{home.lower()}-{away.lower()}",
                "competition": comp_label(key, year),
                "season": "2020/21" if (key, year) == ("euro", "2020") else year,
                "stage": rnd,
                "local_date": date,
                "home": hs, "away": as_,
                "score_aet": f"{a}-{b}",
                "match_label": f"{hs} {a}–{b} {as_} (t.p.)",
                "first_team": TEAMS[s["first"]][0],
                "keepers": {TEAMS[w][0]: s["gk_winner"], TEAMS[l][0]: s["gk_loser"]},  # own goalkeeper per team
                "reference_url": revision_url(title, revid),
                "kicks_by_team": {
                    TEAMS[code][0]: [{"taker": k["taker"], "outcome": "goal" if k["outcome"] == "goal" else "not_scored"}
                                     for k in ks]
                    for code, ks in ((w, s["winner_kicks"]), (l, s["loser_kicks"]))
                },
            }
            if s["pens"] != tuple(sum(k["outcome"] == "goal" for k in ks) for ks in (s["winner_kicks"], s["loser_kicks"])):
                raise ValueError(f"marcador de tanda incoherente {spec['shootout_id']}")
            if note:
                spec["note"] = note
            (crosscheck if (key, year) in EXISTING_EDITIONS else specs).append(spec)
    if len({s["shootout_id"] for s in specs}) != len(specs):
        raise ValueError("ids duplicados")
    return specs, crosscheck


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="descargar las revisiones fijadas si faltan en caché")
    ap.add_argument("--check", action="store_true", help="regenerar en memoria y exigir igualdad con el JSON del repositorio")
    args = ap.parse_args()
    specs, _ = build_specs(args.fetch)
    cfg = {
        "schema_version": "1.0",
        "license": "Hechos deportivos históricos curados por Open Penalty. Referencia documental: listas de tandas de Wikipedia (CC BY-SA 4.0), revisión fijada en reference_url.",
        "budget_eur": 0,
        "keeper_method": "documented_list",
        "sources": [{"key": k, "title": t, "revid": r, "url": revision_url(t, r)} for k, (t, r) in PAGES.items()],
        "outcome_policy": "not_scored: la fuente no distingue parada, palo o fuera.",
        "shootouts": specs,
    }
    text = json.dumps(cfg, ensure_ascii=False, indent=1) + "\n"
    if args.check:
        if OUT.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{OUT.relative_to(ROOT)} no coincide con las revisiones fijadas")
        print(f"{len(specs)} tandas reproducidas sin diferencias")
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"{len(specs)} tandas -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
