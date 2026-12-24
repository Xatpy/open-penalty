"""Versioned inputs. Local cache is verified even in offline mode."""
import csv
import hashlib
import io
import json
import shutil
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

FIG = "https://ndownloader.figshare.com/files/"
CREDIT = "Luca Pappalardo, Emanuele Massucco"
SCHOCH_ROOT = "https://raw.githubusercontent.com/schochastics/football-data/6ba5e7e8f8657b6ccdeb0e89778765423f8d5aaf/data/"
SCHOCH = SCHOCH_ROOT + "goals_time2/"
FILES = {
    "e.zip": ("14464685", "7770599.v1", "877e015b716ffdeea18f04418e3f24fed307ed03c37ff305cabe1f47c4822a45"),
    "matches.zip": ("14464622", "7770422.v1", "c8f92bb7533e5c127e043cee764c991b5c25b4f5e70a65be931baae0b1765ce9"),
    "players.json": ("15073721", "7765196.v3", "877a111cb1005b73df5645e9338bd74fb4b496bace2fbc545a72abb3b73efa2e"),
    "tags2name.csv": ("21385239", "11743818.v1", "e0bc1bd8ff6ea5339586fdfc3e8e9b285a4a18f1ae2f5868ccc9ec9cecc8a922"),
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def open_url(url, waits=(5, 15, 45, 90)):
    """The server may be busy for a while (HTTP 429 or 5xx): wait and ask again. Any other error is final."""
    for wait in (*waits, None):
        try:
            return urllib.request.urlopen(url, timeout=90)
        except urllib.error.HTTPError as e:
            if wait is None or (e.code != 429 and e.code < 500):
                raise
            time.sleep(wait)


def fetch(path, url, expected, offline):
    if not path.exists():
        if offline:
            raise FileNotFoundError(path)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            try:
                with open_url(url) as response:
                    shutil.copyfileobj(response, f)
                f.close()
                if digest(tmp) != expected:
                    raise ValueError(f"SHA256 incorrecto: {url}")
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
    if digest(path) != expected:
        raise ValueError(f"SHA256 incorrecto en caché: {path}")


def prepare(db, raw, configs, offline):
    raw.mkdir(parents=True, exist_ok=True)
    for name, (file_id, doi, sha) in FILES.items():
        url = FIG + file_id
        fetch(raw / name, url, sha, offline)
        credit = "Luca Pappalardo" if name.endswith(".csv") else CREDIT
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?)",
                   (name, url, f"{credit} · 10.6084/m9.figshare.{doi}", "CC-BY-4.0", sha))
    for cfg in configs:
        name = cfg["schoch"]
        if Path(name).name != name:
            raise ValueError(name)
        fetch(raw / name, SCHOCH + name, cfg["sha256"], offline)
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?)",
                   (name, SCHOCH + name, "David Schoch · football-data", "ODC-By-1.0", cfg["sha256"]))
    with (raw / "tags2name.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tag = int(row["Tag"])
            if 1201 <= tag <= 1223:
                target, height, side = ("goal", "center", "center") if tag == 1203 else row["Description"].lower().split()[1:]
                db.execute("INSERT INTO zones VALUES (?,?,?,?)", (tag, target, height, side))


def archive_rows(path, member):
    # Decode one JSON object at a time without expanding an entire league in RAM.
    decoder = json.JSONDecoder()
    with zipfile.ZipFile(path) as archive, archive.open(member) as binary:
        stream = io.TextIOWrapper(binary, encoding="utf-8")
        buf = ""
        first = True
        while block := stream.read(1024 * 1024):
            buf += block
            if first:
                if not buf.lstrip().startswith("["):
                    raise ValueError(member)
                buf = buf.lstrip()[1:]
                first = False
            pos = 0
            while pos < len(buf):
                if buf[pos] in " \n\t\r,":
                    pos += 1
                    continue
                try:
                    row, pos = decoder.raw_decode(buf, pos)
                except json.JSONDecodeError:
                    break  # Partial object crosses a chunk boundary, or closing bracket.
                yield row
            buf = buf[pos:]
        if buf.strip() != "]":
            raise ValueError(f"JSON incompleto: {member}")
