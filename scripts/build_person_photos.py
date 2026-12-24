"""Find a free photo for each person record (Wikidata + Wikimedia Commons, 0 EUR).

  --check   offline: repeat every decision from config/photos/ and compare with photos.csv (CI)
  --decide  offline: rewrite photos.csv after editing review.csv, keeping what is already downloaded
  --fetch   network: read Wikidata, Wikipedia and Commons again, and download missing thumbnails

The network part is serial, cached in data/raw/photos/ and obeys Retry-After: running it again only
asks for what is missing. The rules live in pipeline/photos.py.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import html
import http.client
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import photos  # noqa: E402
from pipeline.export_static import DEFAULT_DB, _ensure_v2_connection  # noqa: E402

BASE = ROOT / photos.PHOTOS
RAW = ROOT / "data/raw/photos"
UA = {"User-Agent": "open-football-archive-photo-credits/1.0 (python-urllib; low volume)"}
LANGS = "'en','es','de','it','fr','mul'"
FOOTBALLER = "wd:Q937857"
# Clubs whose first team also has an item of its own.
SAME_CLUB = {"Q97905916": "Q15755"}
WIDTH = 250


# --- What we know -----------------------------------------------------------------------------

def model() -> tuple[dict, dict, dict]:
    """names, club-seasons and Wyscout ids by person, from the same model the site is built with."""
    with tempfile.TemporaryDirectory() as tmp:
        db = _ensure_v2_connection(DEFAULT_DB, Path(tmp), ROOT)
        db.row_factory = None
        people = db.execute("SELECT person_id, display_name, wyscout_id FROM v2_people ORDER BY person_id").fetchall()
        cols = ("season", "team", "defending_team", "taker_person_id", "keeper_person_id")
        rows = [dict(zip(cols, r)) for r in db.execute(f"SELECT {', '.join(cols)} FROM v2_attempts_view")]
        db.close()
    return {p: n for p, n, _ in people}, photos.club_seasons(rows), {p: w for p, _, w in people if w}


# --- Network ----------------------------------------------------------------------------------

def request(url: str, data: str | None = None) -> bytes:
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, data=data.encode() if data else None, headers=UA)
            with urllib.request.urlopen(req, timeout=65) as r:
                body = r.read()
            time.sleep(0.3)
            return body
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            wait = int(e.headers.get("Retry-After") or 5 * (attempt + 1))
            print(f"  HTTP {e.code}: espera {wait} s", file=sys.stderr, flush=True)
            time.sleep(min(wait, 120) + 1)
        except (TimeoutError, OSError, http.client.HTTPException) as e:
            print(f"  red: {e}", file=sys.stderr, flush=True)
            time.sleep(5)
    raise RuntimeError(f"Sin respuesta: {url[:120]}")


def cached(url: str, data: str | None = None) -> dict:
    path = RAW / "cache" / (hashlib.sha256((url + "|" + (data or "")).encode()).hexdigest() + ".json")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        body = request(url, data)
        json.loads(body)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(body)
        tmp.replace(path)
    return json.loads(path.read_text(encoding="utf-8"))


def sparql(query: str) -> list[dict]:
    j = cached("https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": query, "format": "json"}))
    return [{k: v["value"] for k, v in b.items()} for b in j["results"]["bindings"]]


def api(host: str, **q) -> dict:
    return cached(f"https://{host}/w/api.php?" + urllib.parse.urlencode(dict(q, format="json", formatversion=2)))


def chunks(items, n):
    items = list(items)
    return [items[i:i + n] for i in range(0, len(items), n)]


def item(uri: str) -> str:
    return uri.rsplit("/", 1)[1]


def wd(ids) -> str:
    return " ".join("wd:" + q for q in ids)


def year(value: str) -> str:
    return value[:4] if re.match(r"\d{4}-", value) else ""


def lineup_births() -> dict:
    """Dates of birth of the goalkeepers in the line-up archives. Someone with two different ones gets none."""
    found = defaultdict(set)
    for name, archive, column in (("transfermarkt", "tm.zip", "date_of_birth"), ("11footy", "11footy/players.csv.zip", "birth_date")):
        with zipfile.ZipFile(ROOT / "data/raw/zones" / archive) as z, z.open("players.csv") as raw:
            born = {r["player_id"]: r[column][:10] for r in csv.DictReader(io.TextIOWrapper(raw, "utf-8"))}
        for r in photos.read_csv(ROOT / f"config/history/match_keepers_{name}.csv"):
            if born.get(r["source_player_id"]):
                found[r["person_id"]].add(born[r["source_player_id"]])
    return {pid: min(dates) for pid, dates in found.items() if len(dates) == 1}


def fetch_candidates(people, seasons, wyscout) -> dict:
    clubs = {r["wikidata_id"]: r["club"] for r in photos.read_csv(BASE / "clubs.csv")}
    clubs |= {extra: clubs[q] for extra, q in SAME_CLUB.items()}
    born = {}
    for p in json.loads((ROOT / "data/raw/players.json").read_text(encoding="utf-8")):
        born[p["wyId"]] = p["birthDate"]
    birth = lineup_births() | {pid: born[w] for pid, w in wyscout.items() if born.get(w)}

    print("1/5 candidatos por nombre", flush=True)
    by_name = defaultdict(set)
    for part in chunks(sorted(set(people.values())), 60):
        values = " ".join(json.dumps(n, ensure_ascii=False) + "@" + l for n in part for l in ("en", "es", "de", "mul"))
        for b in sparql("SELECT DISTINCT ?n ?p WHERE { VALUES ?n { " + values + " } ?p rdfs:label|skos:altLabel ?n . ?p wdt:P106 " + FOOTBALLER + " }"):
            by_name[b["n"]].add(item(b["p"]))

    print("2/5 candidatos por fecha de nacimiento", flush=True)
    by_date = defaultdict(set)
    for part in chunks(sorted(set(birth.values())), 120):
        values = " ".join(f'"{d}T00:00:00Z"^^xsd:dateTime' for d in part)
        for b in sparql("SELECT ?d ?p WHERE { VALUES ?d { " + values + " } ?p wdt:P569 ?d ; wdt:P106 " + FOOTBALLER + " }"):
            by_date[b["d"][:10]].add(item(b["p"]))

    info = defaultdict(lambda: {"names": set(), "stints": set(), "births": set(), "images": set(), "categories": []})

    def details(ids):
        for part in chunks(sorted(ids), 400):
            v = wd(part)
            for b in sparql("SELECT ?p ?b ?i WHERE { VALUES ?p { " + v + " } OPTIONAL { ?p wdt:P569 ?b } OPTIONAL { ?p wdt:P18 ?i } }"):
                if "b" in b:
                    info[item(b["p"])]["births"].add(b["b"][:10])
                if "i" in b:
                    info[item(b["p"])]["images"].add(urllib.parse.unquote(item(b["i"])))
            for b in sparql("SELECT ?p ?c ?s ?e WHERE { VALUES ?p { " + v + " } ?p p:P54 ?x . ?x ps:P54 ?c . OPTIONAL { ?x pq:P580 ?s } OPTIONAL { ?x pq:P582 ?e } }"):
                if item(b["c"]) in clubs:
                    info[item(b["p"])]["stints"].add((clubs[item(b["c"])], year(b.get("s", "")), year(b.get("e", ""))))
            for b in sparql("SELECT ?p ?l WHERE { VALUES ?p { " + v + " } ?p rdfs:label|skos:altLabel ?l FILTER(lang(?l) IN (" + LANGS + ")) }"):
                info[item(b["p"])]["names"].add(b["l"])

    details({q for v in by_name.values() for q in v} | {q for v in by_date.values() for q in v})

    def candidate(pid, q):
        d = info[q]
        ours = {c for c, _ in seasons.get(pid, ())}
        names = sorted(l for l in d["names"] if photos.short_name_fits(people[pid], l)
                       or set(photos.tokens(people[pid])[-1:]) & set(photos.tokens(l)))
        # Only the outcome of comparing birth dates is kept, never the date.
        # A date that makes them over 50 in our own records is a mistake in Wikidata (Marchesín, "1945").
        first = min((y for _, y in seasons.get(pid, ())), default=0)
        births = {b for b in d["births"] if not b[:4].isdigit() or first - int(b[:4]) <= 50}
        state = "unknown"
        if pid in birth and births:
            state = ("same" if birth[pid] in births else
                     "same_year" if birth[pid][:4] in {b[:4] for b in births} else "differs")
        return {"id": q, "names": names[:12], "stints": sorted(s for s in d["stints"] if s[0] in ours), "birth": state,
                "categories": sorted(d["categories"]), "image": min(d["images"], default="")}

    def gather(pid, extra=()):
        ids = by_name.get(people[pid], set()) | by_date.get(birth.get(pid), set()) | set(extra)
        return [c for c in (candidate(pid, q) for q in sorted(ids)) if c["names"]]

    found = {pid: gather(pid) for pid in people}
    names = {r["club"]: r["wikidata_label"] for r in photos.read_csv(BASE / "clubs.csv")}
    pending = people.keys() - photos.decide(people, seasons, found, names).keys()

    print(f"3/5 plantillas de los clubes de {len(pending)} fichas sin resolver", flush=True)
    ids = {r["club"]: r["wikidata_id"] for r in photos.read_csv(BASE / "clubs.csv")}
    squads = defaultdict(set)
    for part in chunks(sorted({ids[c] for pid in pending for c, _ in seasons.get(pid, ())}), 6):
        for b in sparql("SELECT ?p ?c ?s ?e WHERE { VALUES ?c { " + wd(part) + " } ?x ps:P54 ?c . ?p p:P54 ?x . ?x pq:P580 ?s . OPTIONAL { ?x pq:P582 ?e } FILTER(YEAR(?s)>=1990) }"):
            squads[clubs[item(b["c"])]].add((item(b["p"]), year(b["s"]), year(b.get("e", ""))))
    mates = {pid: {q for club, y in seasons.get(pid, ()) for q, s, e in squads[club] if photos.season_fits(s, e, y)} for pid in pending}
    for part in chunks(sorted({q for v in mates.values() for q in v} - info.keys()), 450):
        for b in sparql("SELECT ?p ?l WHERE { VALUES ?p { " + wd(part) + " } ?p rdfs:label|skos:altLabel ?l FILTER(lang(?l) IN ('en','es','mul')) }"):
            info[item(b["p"])]["names"].add(b["l"])
    fits = {pid: {q for q in mates[pid] if any(photos.short_name_fits(people[pid], l) for l in info[q]["names"])} for pid in pending}
    details({q for v in fits.values() for q in v})
    for pid in pending:
        found[pid] = gather(pid, fits[pid])
    pending = people.keys() - photos.decide(people, seasons, found, names).keys()

    print(f"4/5 categorías de Wikipedia para {len(pending)} fichas", flush=True)
    titles = {}
    for part in chunks(sorted({c["id"] for pid in pending for c in found[pid]}), 300):
        for b in sparql("SELECT ?p ?a WHERE { VALUES ?p { " + wd(part) + " } ?a schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/> }"):
            titles[urllib.parse.unquote(b["a"].rsplit("/wiki/", 1)[1]).replace("_", " ")] = item(b["p"])
    for part in chunks(sorted(titles), 25):
        more = {}
        while True:
            j = api("en.wikipedia.org", action="query", prop="categories", titles="|".join(part), cllimit="max", clshow="!hidden", **more)
            for page in j["query"]["pages"]:
                cats = [c["title"][9:] for c in page.get("categories", [])]
                if page["title"] in titles:
                    info[titles[page["title"]]]["categories"] += [c for c in cats if photos.category_club(c)]
            if "continue" not in j:
                break
            more = j["continue"]
    for pid in pending:
        found[pid] = gather(pid, fits.get(pid, ()))

    # Keep only candidates with something besides the name: the rest cannot change a decision.
    return {pid: kept for pid, cands in sorted(found.items())
            if (kept := [c for c in cands if c["stints"] or c["categories"] or c["birth"] in ("same", "same_year")])}


def plain(value: str) -> str:
    """Commons credits come as HTML: keep the words."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(style|script)\b.*?</\1>", " ", value)))
    return re.sub(r"\s+", " ", text).strip()


def credit(value: str) -> str:
    """The author as they ask to be named; of an e-mail address, only the part before the @."""
    return re.sub(r"([\w.+-]+)@(?:[\w-]+\.)+[a-z]{2,}", r"\1", plain(value))


def fetch_files(files: list[str]) -> dict:
    """Commons metadata by file name."""
    out = {}
    for part in chunks(files, 50):
        j = api("commons.wikimedia.org", action="query", prop="imageinfo", titles="|".join("File:" + f for f in part),
                iiprop="url|size|mime|sha1|extmetadata", iiurlwidth=WIDTH, iiextmetadatalanguage="en",
                iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Attribution|AttributionRequired|DateTimeOriginal|Restrictions|License|Credit")
        back = {n["to"]: n["from"] for n in j["query"].get("normalized", [])}
        for page in j["query"]["pages"]:
            ii = (page.get("imageinfo") or [None])[0]
            if not ii:
                continue
            meta = {k: v.get("value", "") for k, v in ii.get("extmetadata", {}).items()}
            taken = re.search(r"\b(19[89]\d|20[0-4]\d)\b", plain(str(meta.get("DateTimeOriginal", ""))))
            out[back.get(page["title"], page["title"])[5:]] = {
                "author": credit(meta.get("Attribution") or meta.get("Artist", "")), "license": meta.get("LicenseShortName", ""),
                "license_url": meta.get("LicenseUrl", "").replace("http://", "https://"), "source_url": ii["descriptionurl"],
                "year": taken[1] if taken else "", "thumb_url": ii["thumburl"], "width": ii["thumbwidth"], "height": ii["thumbheight"]}
    return out


# --- Writing ----------------------------------------------------------------------------------

def write_csv(path: Path, columns, rows) -> None:
    path.write_text(csv_text(columns, rows), encoding="utf-8")


def csv_text(columns, rows) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, columns, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def rows_for(chosen: dict, people: dict, review: list[dict], have: dict[str, dict]) -> list[dict]:
    """Photo rows in a stable order. `have` maps a Commons file to its credit, size and hash."""
    withdrawn = {r["person_id"] for r in review}
    rows = []
    for pid, (cand, basis) in sorted(chosen.items()):
        photo = have.get(cand["image"])
        if pid in withdrawn or not photo:
            continue
        rows.append({"person_id": pid, "name": people[pid], "wikidata_id": cand["id"], "basis": basis,
                     "commons_file": cand["image"], **photo})
    return rows


def known_files(rows) -> dict:
    keep = [c for c in photos.COLUMNS if c not in ("person_id", "name", "wikidata_id", "basis", "commons_file")]
    return {r["commons_file"]: {k: r[k] for k in keep} for r in rows}


def fetch() -> None:
    people, seasons, wyscout = model()
    BASE.joinpath("thumbs").mkdir(parents=True, exist_ok=True)
    cands = fetch_candidates(people, seasons, wyscout)
    snapshot = {"source": "Wikidata (CC0) y categorías de Wikipedia en inglés", "read_on": time.strftime("%Y-%m-%d"), "people": cands}
    text = json.dumps(snapshot, ensure_ascii=False, indent=0, separators=(",", ":"))
    BASE.joinpath("candidates.json").write_text(text + "\n", encoding="utf-8")
    names = {r["club"]: r["wikidata_label"] for r in photos.read_csv(BASE / "clubs.csv")}
    chosen = photos.decide(people, seasons, cands, names)
    review = photos.read_csv(BASE / "review.csv")
    wanted = {pid: (c, b) for pid, (c, b) in chosen.items() if c["image"] and pid not in {r["person_id"] for r in review}}
    print(f"5/5 créditos y miniaturas de {len(wanted)} fichas", flush=True)
    meta = fetch_files(sorted({c["image"] for c, _ in wanted.values()}))
    refused, have = Counter(), {}
    qids = {c["image"]: c["id"] for c, _ in wanted.values()}
    todo = sorted(meta.items())
    for i, (name, m) in enumerate(todo, 1):
        if not m["author"] or not photos.FREE_LICENSE.fullmatch(m["license"]):
            refused["sin autor" if not m["author"] else m["license"]] += 1
            continue
        ext = Path(urllib.parse.urlsplit(m["thumb_url"]).path).suffix.lower().replace("jpeg", "jpg")
        path = BASE / "thumbs" / (qids[name] + ext)
        stamp = RAW / "thumbs" / (hashlib.sha256(name.encode()).hexdigest() + ext)
        if not stamp.exists():
            stamp.parent.mkdir(parents=True, exist_ok=True)
            tmp = stamp.with_suffix(".tmp")
            tmp.write_bytes(request(m["thumb_url"]))
            tmp.replace(stamp)
        path.write_bytes(stamp.read_bytes())
        have[name] = {**{k: m[k] for k in ("author", "license", "license_url", "source_url", "year", "width", "height")},
                      "thumb": path.name, "sha256": photos.digest(path)}
        if i % 100 == 0:
            print(f"  {i}/{len(todo)}", flush=True)
    finish(rows_for(chosen, people, review, have))
    print("descartadas:", dict(refused))


def finish(rows) -> None:
    write_csv(BASE / "photos.csv", photos.COLUMNS, rows)
    keep = {r["thumb"] for r in rows}
    for p in (BASE / "thumbs").iterdir():
        if p.name not in keep:
            p.unlink()
    print(json.dumps({"con_foto": len(rows), "por_motivo": dict(Counter(r["basis"] for r in rows))}, ensure_ascii=False))


def offline() -> tuple[list[dict], dict]:
    people, seasons, _ = model()
    book = photos.load(ROOT)
    chosen = photos.decide(people, seasons, book["candidates"], book["club_names"])
    return rows_for(chosen, people, book["review"], known_files(book["photos"])), book


def check() -> None:
    rows, book = offline()
    problems = photos.photo_problems(book["photos"], BASE / "thumbs", book["review"])
    if csv_text(photos.COLUMNS, rows) != (BASE / "photos.csv").read_text(encoding="utf-8"):
        want, got = {r["person_id"]: r["wikidata_id"] for r in rows}, {r["person_id"]: r["wikidata_id"] for r in book["photos"]}
        problems.append(f"photos.csv no sale de las reglas: {sorted(want.items() ^ got.items())[:6]}")
    if problems:
        raise SystemExit("\n".join(problems[:20]))
    print(json.dumps({"con_foto": len(rows), "por_motivo": dict(Counter(r["basis"] for r in rows))}, ensure_ascii=False))
    print("photos.csv reproducible")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    for flag in ("check", "decide", "fetch"):
        mode.add_argument(f"--{flag}", action="store_true")
    args = parser.parse_args()
    if args.check:
        check()
    elif args.decide:
        finish(offline()[0])
    else:
        fetch()
