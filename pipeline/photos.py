"""Player photos: who is who on Wikidata, which photo may be published, and with what credit.

Everything here works offline from `config/photos/`, so CI can repeat every decision:

- `clubs.csv`       our club name -> Wikidata item
- `candidates.json` what Wikidata and Wikipedia said about each candidate on the day it was read
- `review.csv`      people whose photo was withdrawn or rejected by a human, with the reason
- `photos.csv`      the result: one row per published photo, with author, licence and hashes
- `thumbs/`         the thumbnails, exactly as Wikimedia Commons serves them

`scripts/build_person_photos.py` talks to the network and writes those files.
A wrong face is worse than no face: any doubt leaves the record without a photo.
"""
import csv
from collections import defaultdict
import json
import re
import shutil
import unicodedata
from pathlib import Path

from .sources import digest

ROOT = Path(__file__).resolve().parents[1]
PHOTOS = "config/photos"
PHOTOS_CSV = f"{PHOTOS}/photos.csv"
SOURCE_ID = "wikimedia_commons_player_photos"
COLUMNS = ("person_id", "name", "wikidata_id", "basis", "commons_file", "author", "license", "license_url",
           "source_url", "year", "thumb", "width", "height", "sha256")
REVIEW_COLUMNS = ("person_id", "wikidata_id", "reason", "decided_on")
PUBLIC_JSON = "people_photos.json"
MAX_THUMB_BYTES = 500_000

# Free licences that allow republishing with credit. GFDL alone is left out: it demands the full licence text.
FREE_LICENSE = re.compile(r"CC0|Public domain|Attribution|Copyrighted free use|CC BY(-SA)? \d\.\d( [a-z]{2})?")

BASIS = {
    "birth_date": "Mismo nombre y misma fecha de nacimiento que en la fuente deportiva",
    "name_club_season": "Mismo nombre, y en ese club en esa temporada según Wikidata",
    "squad_name": "Único jugador con ese nombre abreviado en ese club y temporada según Wikidata",
    "name_club": "Mismo nombre y mismo club según Wikidata, que no da las fechas",
    "name_club_category": "Mismo nombre y mismo club según las categorías de Wikipedia",
}

_LETTERS = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "ß": "ss", "ı": "i", "đ": "d", "Đ": "D", "æ": "ae", "Æ": "AE",
                          "'": "", "’": ""})
_CLUB_WORDS = {"fc", "cf", "afc", "sc", "ac", "as", "ss", "ssc", "sv", "ud", "cd", "rcd", "rc", "us", "ca", "aj", "cs", "1", "f", "c", "a", "s"}


def tokens(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text.translate(_LETTERS)).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", plain)


def same_name(ours: str, label: str) -> bool:
    return sorted(tokens(ours)) == sorted(tokens(label))


def short_name_fits(ours: str, label: str) -> bool:
    """Every word of our name is in the label; a lone initial only needs a word that starts with it."""
    mine, theirs = [t for t in tokens(ours) if t not in ("de", "da", "jr")], tokens(label)
    return bool(mine) and all(t in theirs if len(t) > 1 else any(x[0] == t for x in theirs) for t in mine)


def club_core(name: str) -> tuple[str, ...]:
    return tuple(t for t in tokens(name) if t not in _CLUB_WORDS)


def category_club(category: str) -> tuple[str, ...]:
    """'Girona FC players' -> ('girona',). Other categories give an empty tuple."""
    m = re.fullmatch(r"(.+?) (?:players|footballers)", category)
    return club_core(m[1]) if m else ()


def season_fits(start: str, end: str, year: int) -> bool:
    """A dated stint covers the season that starts in `year` (one year of slack at the start: winter signings)."""
    if not start and not end:
        return False
    return (not start or int(start) <= year + 1) and (not end or int(end) >= year)


def club_seasons(attempts) -> dict[str, set[tuple[str, int]]]:
    """person_id -> {(club, first year of the season)} from rows with the public column names."""
    out = defaultdict(set)
    for r in attempts:
        year = int(r["season"][:4])
        for pid, club in ((r["taker_person_id"], r["team"]), (r["keeper_person_id"], r["defending_team"])):
            if pid:
                out[pid].add((club, year))
    return out


def judge(name: str, seasons: set, cand: dict, club_names: dict[str, str]) -> tuple[int, int, str] | None:
    """(strength, club-seasons that fit, basis) or None when the evidence is not enough."""
    exact = any(same_name(name, label) for label in cand["names"])
    fits = exact or any(short_name_fits(name, label) for label in cand["names"])
    dated = sum(any(c == club and season_fits(s, e, year) for c, s, e in cand["stints"]) for club, year in seasons)
    undated = sum(any(c == club and not s and not e for c, s, e in cand["stints"]) for club, _ in seasons)
    surname = tokens(name)[-1:]
    birth = cand.get("birth", "unknown")
    if birth == "same":
        if fits or (surname and any(surname[0] in tokens(label) for label in cand["names"])):
            # A shared last word alone ("Júnior") is weaker than the whole name.
            return (8 if fits else 6) - (0 if dated or undated else 1), dated, "birth_date"
        return None
    if birth == "differs":  # same year is a known kind of typo between sources; anything else is another person
        return None
    if exact and dated:
        return 4, dated, "name_club_season"
    if birth == "same_year":
        return None
    if fits and dated:
        return 3, dated, "squad_name"
    if exact and undated:
        return 2, undated, "name_club"
    clubs = {core for club, _ in seasons for core in (club_core(club), club_core(club_names.get(club, club))) if core}
    if exact and any(category_club(c) in clubs for c in cand.get("categories", [])):
        return 1, 1, "name_club_category"
    return None


def decide(people: dict[str, str], seasons: dict[str, set], candidates: dict[str, list], club_names: dict[str, str]) -> dict[str, tuple[dict, str]]:
    """person_id -> (candidate, basis), only when one candidate is strictly better than the rest."""
    chosen = {}
    for pid, name in people.items():
        judged = [(j, c) for c in candidates.get(pid, []) if (j := judge(name, seasons.get(pid, set()), c, club_names))]
        judged.sort(key=lambda x: (-x[0][0], -x[0][1], x[1]["id"]))
        if judged and (len(judged) == 1 or judged[0][0][:2] != judged[1][0][:2]):
            chosen[pid] = (judged[0][1], judged[0][0][2])
    # Two of our people cannot be the same Wikidata person at two clubs in one season: a source mixed them up.
    # Whoever has a club there that fits keeps the photo.
    same = defaultdict(list)
    for pid, (cand, _) in chosen.items():
        same[cand["id"]].append(pid)
    for pids in same.values():
        clubs = {pid: {(c, y) for c, y in seasons.get(pid, ())} for pid in pids}
        clash = {a for a in pids for b in pids if a != b
                 and any(y == z and c != d for c, y in clubs[a] for d, z in clubs[b])}
        for pid in clash:
            cand = chosen[pid][0]
            if not any(c == club and season_fits(s, e, year) for c, s, e in cand["stints"] for club, year in clubs[pid]):
                del chosen[pid]
    return chosen


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, strict=True))


def load(root: Path = ROOT) -> dict:
    base = root / PHOTOS
    clubs = read_csv(base / "clubs.csv")
    return {
        "club_names": {r["club"]: r["wikidata_label"] for r in clubs},
        "club_ids": {r["club"]: r["wikidata_id"] for r in clubs},
        "candidates": json.loads((base / "candidates.json").read_text(encoding="utf-8"))["people"],
        "review": read_csv(base / "review.csv"),
        "photos": read_csv(base / "photos.csv"),
    }


def photo_problems(rows: list[dict], thumbs: Path, review: list[dict]) -> list[str]:
    """Everything that would make a published photo wrong on its own terms, in plain words."""
    problems, seen = [], set()
    withdrawn = {r["person_id"] for r in review}
    for r in rows:
        who = f"{r['person_id']} ({r['name']})"
        if r["person_id"] in seen:
            problems.append(f"{who}: dos fotos")
        seen.add(r["person_id"])
        if r["person_id"] in withdrawn:
            problems.append(f"{who}: foto retirada que sigue en la lista")
        if not r["author"].strip():
            problems.append(f"{who}: sin autor")
        if not FREE_LICENSE.fullmatch(r["license"]):
            problems.append(f"{who}: licencia no admitida «{r['license']}»")
        if not r["source_url"].startswith("https://commons.wikimedia.org/wiki/File:"):
            problems.append(f"{who}: sin enlace a Commons")
        if r["basis"] not in BASIS:
            problems.append(f"{who}: motivo de identificación desconocido «{r['basis']}»")
        path = thumbs / r["thumb"]
        if Path(r["thumb"]).name != r["thumb"] or not path.is_file():
            problems.append(f"{who}: falta la miniatura {r['thumb']}")
        elif digest(path) != r["sha256"]:
            problems.append(f"{who}: la miniatura no coincide con su huella")
        elif path.stat().st_size > MAX_THUMB_BYTES:
            problems.append(f"{who}: miniatura demasiado grande")
    extra = {p.name for p in thumbs.iterdir()} - {r["thumb"] for r in rows} if thumbs.is_dir() else set()
    problems += [f"miniatura sin ficha: {name}" for name in sorted(extra)]
    return problems


def public_entry(row: dict) -> dict:
    return {"file": row["thumb"], "width": int(row["width"]), "height": int(row["height"]), "author": row["author"],
            "license": row["license"], "license_url": row["license_url"], "source_url": row["source_url"],
            "wikidata_id": row["wikidata_id"], "year": row["year"]}


def export_photos(data_dir: Path, root: Path = ROOT, people_ids=None) -> dict:
    """Write people_photos.json and photos/ into a data folder. Only for people with a record in it."""
    book = load(root)
    rows = [r for r in book["photos"] if people_ids is None or r["person_id"] in people_ids]
    problems = photo_problems(book["photos"], root / PHOTOS / "thumbs", book["review"])
    if problems:
        raise ValueError(f"Fotos no publicables: {problems[:5]}")
    out = data_dir / "photos"
    out.mkdir(parents=True)
    for name in sorted({r["thumb"] for r in rows}):
        shutil.copyfile(root / PHOTOS / "thumbs" / name, out / name)
    (data_dir / PUBLIC_JSON).write_text(
        json.dumps({r["person_id"]: public_entry(r) for r in sorted(rows, key=lambda r: r["person_id"])},
                   ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return {"people_with_photo": len(rows), "files": len({r["thumb"] for r in rows})}
