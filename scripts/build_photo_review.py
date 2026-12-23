"""Local page to look over the player photos before publishing them. Weakest evidence first.

  python3 scripts/build_photo_review.py   -> data/reports/fotos/revision.html (not versioned)

Mark the wrong ones and copy the lines it gives into config/photos/review.csv; then run
`python3 scripts/build_person_photos.py --decide`.
"""
import html
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_person_photos import BASE, ROOT, model  # noqa: E402
from pipeline import photos  # noqa: E402

ORDER = ["name_club_category", "name_club", "squad_name", "name_club_season", "birth_date"]

PAGE = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Revisión de fotos</title>
<style>:root{color-scheme:light dark}body{font:15px system-ui;margin:1rem auto;max-width:1400px;padding:0 1rem}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:.8rem}label{display:block;border:2px solid transparent;border-radius:8px;padding:.4rem;cursor:pointer;background:color-mix(in srgb,CanvasText 6%,Canvas)}
label:has(:checked){border-color:#d22;background:color-mix(in srgb,#d22 18%,Canvas)}img{width:100%;height:180px;object-fit:contain}small{display:block;opacity:.8}
textarea{width:100%;height:7rem;font:13px ui-monospace,monospace}#o{position:sticky;top:0;background:Canvas;padding:.5rem 0;z-index:1}</style>
<h1>Revisión de fotos</h1><p>Marca las que no sean esa persona o no sirvan. Las menos seguras van primero.</p>
<div id="o"><strong><span id="n">0</span> marcadas</strong> <input id="q" type="search" placeholder="Buscar jugador o club" aria-label="Buscar"><details><summary>Líneas para review.csv</summary><textarea id="t" readonly aria-label="Líneas para review.csv"></textarea></details></div>
%s
<script>const k="op-fotos",box=[...document.querySelectorAll("input[data-l]")];let s=new Set();try{s=new Set(JSON.parse(localStorage[k]||"[]"))}catch{}
const show=()=>{const m=box.filter(b=>b.checked);n.textContent=m.length;t.value=m.map(b=>b.dataset.l).join("\\n");try{localStorage[k]=JSON.stringify(m.map(b=>b.dataset.l))}catch{}};
box.forEach(b=>{b.checked=s.has(b.dataset.l);b.onchange=show});q.oninput=()=>document.querySelectorAll("label").forEach(l=>l.hidden=!l.textContent.toLowerCase().includes(q.value.toLowerCase()));show()</script></html>"""


def main():
    people, seasons, _ = model()
    rows = photos.read_csv(BASE / "photos.csv")
    out = ROOT / "data/reports/fotos/revision.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    thumbs = os.path.relpath(BASE / "thumbs", out.parent)
    parts, today = [], time.strftime("%Y-%m-%d")
    for basis in ORDER:
        group = sorted((r for r in rows if r["basis"] == basis), key=lambda r: r["name"])
        parts.append(f"<h2>{html.escape(photos.BASIS[basis])} ({len(group)})</h2><div class=g>")
        for r in group:
            clubs = sorted(seasons.get(r["person_id"], ()), key=lambda c: c[1])
            years = f"{clubs[0][1]}–{clubs[-1][1] + 1}" if clubs else ""
            line = f"{r['person_id']},{r['wikidata_id']},revisión: foto incorrecta o no apta,{today}"
            parts.append(f'<label><img loading="lazy" src="{thumbs}/{r["thumb"]}" alt=""><input type="checkbox" data-l="{html.escape(line)}"> '
                         f'<strong>{html.escape(r["name"])}</strong><small>{html.escape(", ".join(dict.fromkeys(c for c, _ in clubs)))} · {years}</small>'
                         f'<small>foto {r["year"] or "sin fecha"} · {html.escape(r["license"])} · <a href="https://www.wikidata.org/wiki/{r["wikidata_id"]}">Wikidata</a></small></label>')
        parts.append("</div>")
    out.write_text(PAGE.replace("%s", "\n".join(parts)), encoding="utf-8")
    print(out, len(rows), "fotos")


if __name__ == "__main__":
    main()
