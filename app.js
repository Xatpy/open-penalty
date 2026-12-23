// Open Penalty Static Web Explorer (E3) - Zero external dependencies, zero telemetry, 0 EUR.

const DATA_ROOT = window.OPEN_PENALTY_DATA_ROOT || "./data/demo";
const state = {
  manifest: null,
  people: [],
  coverage: [],
  shootouts: null,
  tournamentPenalties: null,
  editionCache: new Map(),
  allLoaded: null,
  perspective: "taker", // 'taker' | 'keeper'
};

const SIDE_FLIP = { left: "right", right: "left", center: "center" };
const SIDE_ES = { left: "Izquierda", center: "Centro", right: "Derecha" };
const HEIGHT_ES = { high: "Alta", center: "Media", low: "Baja" };
const TARGET_ES = { goal: "a puerta", post: "al poste", out: "fuera" };
const EVIDENCE_METHOD_ES = {
  wyscout: "Dato de Wyscout", provider_tag: "Etiqueta del proveedor",
  shortName: "Nombre corto del proveedor", name: "Nombre del proveedor",
  goals_csv_fullname: "Nombre completo según la lista de goleadores de la misma fuente",
  schoch_fullname: "Nombre completo tal como lo da la fuente",
  schoch_name_league: "Mismo nombre abreviado en la misma liga",
  schoch_name_only: "Solo el nombre abreviado de la fuente",
  schoch_name: "Nombre abreviado de la fuente",
  ambiguous_name: "Nombre compartido por varios jugadores: sin ficha de persona",
};
const NAME_BASED_IDENTITY = new Set(["goals_csv_fullname", "schoch_fullname", "schoch_name_league", "schoch_name_only"]);
const OUTCOME_LABELS = {
  goal: ["Gol", "badge-goal"],
  goal_inferred: ["Gol (inferido)", "badge-goal"],
  save_confirmed: ["Parada (confirmada)", "badge-miss"],
  save_inferred: ["Parada (inferida)", "badge-miss"],
  woodwork: ["Madera", "badge-miss"],
  off_target: ["Fuera", "badge-miss"],
  not_scored: ["No convertido", "badge-miss"],
  not_scored_inferred: ["No convertido (inferido)", "badge-miss"],
  pass: ["Pase indirecto", "badge-info"],
  annulled_retake: ["Repetición anulada", "badge-neutral"],
  unknown: ["Desconocido", "badge-warn"],
};
const GITHUB_REPO = "https://github.com/Xatpy/open-penalty";
const FORMULA_PREFIXES = ["=", "+", "-", "@", "\t", "\r"];

function esc(val) {
  return String(val ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function normText(s) {
  return String(s ?? "")
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replaceAll("-", " ")
    .replace(/\s+/g, " ")
    .trim();
}

const BADGE_ICON = { "badge-goal": "✓", "badge-miss": "✕", "badge-warn": "?", "badge-info": "•", "badge-neutral": "•" };

function outcomeBadge(outcome) {
  const [label, cls] = OUTCOME_LABELS[outcome] || [outcome || "—", "badge-neutral"];
  const m = /^(.*?) \((inferid[oa]|confirmad[oa])\)$/.exec(label);
  const main = m ? m[1] : label;
  const qual = m ? ` <small>${esc(m[2])}</small>` : "";
  const title = m && m[2].startsWith("inferid") ? ' title="Deducido del marcador, no observado directamente"' : "";
  return `<span class="badge ${cls}"${title}><span class="ico" aria-hidden="true">${BADGE_ICON[cls] || "•"}</span>${esc(main)}${qual}</span>`;
}

// ---------- Spanish formatting ----------
const NF = new Intl.NumberFormat("es-ES");
function fmtN(n) {
  return n === null || n === undefined || n === "" ? "—" : NF.format(Number(n));
}
function fmtPct(p, digits = 1) {
  if (p === null || p === undefined || p === "" || Number.isNaN(Number(p))) return "—";
  return `${Number(p).toLocaleString("es-ES", { minimumFractionDigits: digits, maximumFractionDigits: digits })} %`;
}
function fmtCi(w) {
  return w ? `${Number(w.low).toLocaleString("es-ES", { minimumFractionDigits: 1 })}–${fmtPct(w.high)}` : "—";
}
const MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"];
function fmtDate(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
  return m ? `${Number(m[3])} ${MONTHS_ES[Number(m[2]) - 1]} ${m[1]}` : (iso || "—");
}
function dateHtml(iso) {
  return iso ? `<time datetime="${esc(iso)}">${esc(fmtDate(iso))}</time>` : "—";
}
const PERIOD_ES = { "1H": "1.ª parte", "2H": "2.ª parte", ET1: "prórroga", ET2: "prórroga", P: "tanda", HT: "descanso" };
function clockText(r) {
  const c = String(r.clock || "").replace("'", "′");
  return PERIOD_ES[r.period] ? `${c} (${PERIOD_ES[r.period]})` : c;
}
const OUTCOME_METHOD_ES = {
  paired: "Evento registrado por Wyscout",
  score_event: "Deducido: el marcador cambia con el penalti",
  score_balance: "Deducido: el marcador final no lo incluye",
  goals_csv: "Deducido: aparece en el registro de goles",
  documented_outcome: "Documentado con referencia",
  pass: "Pase indirecto",
  unknown: "Sin evidencia suficiente",
};
const KEEPER_METHOD_ES = {
  "lineup+event": "Alineación y evento del partido",
  lineup: "Alineación del partido",
  "emergency+event": "Jugador de campo en portería (evento)",
  "documented_starter+schoch_subs": "Titular documentado, sin cambio de portero antes del tiro",
  "documented_sub+schoch_subs": "Suplente documentado que ya había entrado",
  documented_list: "Lista documentada de la tanda",
  unknown: "Sin portero identificado",
};
const FIELD_ES = { outcome: "Resultado", taker: "Lanzador", keeper: "Portero", ball_zone: "Zona del balón", names: "Nombres", review: "Revisión" };
function human(map, code) {
  return map[code] || code || "—";
}

// ---------- Charts (accessible SVG: focusable marks, tooltip, table view elsewhere) ----------
function svgEsc(v) {
  return esc(v);
}

function leagueSummary(aggs) {
  return [...new Set(aggs.map((a) => a.competition))].map((c) => {
    const list = aggs.filter((a) => a.competition === c && !a.misses_underrecorded);
    const goals = list.reduce((t, a) => t + a.goals, 0);
    const n = list.reduce((t, a) => t + a.direct_valid, 0);
    const seasons = list.map((a) => a.season).sort();
    return { c, goals, n, w: wilson(goals, n), first: seasons[0], last: seasons[seasons.length - 1], seasons: seasons.length };
  }).filter((x) => x.n > 0).sort((a, b) => Number(b.w.pct) - Number(a.w.pct));
}

function chartWidth(max = 760) {
  // Charts are drawn at the real container width so text stays at its CSS size on every screen.
  const main = document.getElementById("main-content");
  const w = (main?.clientWidth || 720) - 72;
  return Math.round(Math.max(300, Math.min(max, w)));
}

function renderLeagueDotChart(rows, { caption = "Conversión por liga" } = {}) {
  // Dot plot with 95 % Wilson interval: estimates are close, so position (not bar length) carries the value.
  const W = chartWidth(880), narrow = W < 480;
  const rowH = 44, top = 20, left = narrow ? 104 : 132, right = narrow ? 64 : 92, bottom = 30;
  const H = top + rows.length * rowH + bottom;
  const lo = 70, hi = 90;
  const x = (v) => left + ((Number(v) - lo) / (hi - lo)) * (W - left - right);
  const ticks = narrow ? [70, 80, 90] : [70, 75, 80, 85, 90];
  const grid = ticks.map((t) => `
      <line class="grid-line" x1="${x(t)}" x2="${x(t)}" y1="${top - 8}" y2="${H - bottom}"/>
      <text class="tick" x="${x(t)}" y="${H - bottom + 18}" text-anchor="middle">${t} %</text>`).join("");
  const marks = rows.map((r, i) => {
    const cy = top + i * rowH + rowH / 2;
    const tip = `<strong>${esc(r.c)}</strong>${fmtPct(r.w.pct)} de conversión<br>${fmtN(r.goals)} goles en ${fmtN(r.n)} tiros<br>IC 95 %: ${fmtCi(r.w)}<br>${esc(r.first)}–${esc(r.last)} (${r.seasons} temporadas)`;
    const label = `${r.c}: ${fmtPct(r.w.pct)}, intervalo de ${fmtCi(r.w)}, ${fmtN(r.n)} tiros`;
    return `
      <g>
        <text class="label" x="${left - 12}" y="${cy + 4}" text-anchor="end">${svgEsc(r.c)}</text>
        <line class="ci" x1="${x(r.w.low)}" x2="${x(r.w.high)}" y1="${cy}" y2="${cy}"/>
        <line class="ci" x1="${x(r.w.low)}" x2="${x(r.w.low)}" y1="${cy - 5}" y2="${cy + 5}"/>
        <line class="ci" x1="${x(r.w.high)}" x2="${x(r.w.high)}" y1="${cy - 5}" y2="${cy + 5}"/>
        <circle class="s1 mark" cx="${x(r.w.pct)}" cy="${cy}" r="7"/>
        <text class="value" x="${W - right + (narrow ? 8 : 12)}" y="${cy + 4}">${fmtPct(r.w.pct)}</text>
        <rect class="hit" x="0" y="${cy - rowH / 2}" width="${W}" height="${rowH}" tabindex="0" role="img"
              aria-label="${esc(label)}" data-tip="${esc(tip)}"/>
        <rect class="focus-ring" x="2" y="${cy - rowH / 2 + 2}" width="${W - 4}" height="${rowH - 4}" rx="6"/>
      </g>`;
  }).join("");
  return `
    <figure class="chart" style="margin:0;">
      <figcaption class="visually-hidden">${esc(caption)}. Punto: conversión; línea: intervalo de confianza del 95 %.</figcaption>
      <svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(caption)}">
        ${grid}
        ${marks}
      </svg>
      <div class="chart-tip" hidden></div>
    </figure>`;
}

function renderSeasonLineChart(rows, series) {
  // rows: [{season, values: [v1|null, v2|null], extra: [..]}]; series: [{name, cls, shape}]
  const W = chartWidth(760), narrow = W < 480;
  const H = narrow ? 260 : 300, top = 20, left = 44, right = narrow ? 104 : 120, bottom = 34;
  const all = rows.flatMap((r) => r.values).filter((v) => v !== null);
  const lo = Math.max(0, Math.floor((Math.min(...all) - 3) / 5) * 5);
  const hi = Math.min(100, Math.ceil((Math.max(...all) + 3) / 5) * 5);
  const step = (W - left - right) / Math.max(1, rows.length - 1);
  const x = (i) => left + i * step;
  const y = (v) => top + (1 - (v - lo) / (hi - lo)) * (H - top - bottom);
  const ticks = [];
  for (let t = lo; t <= hi; t += 5) ticks.push(t);
  const grid = ticks.map((t) => `
      <line class="grid-line" x1="${left}" x2="${W - right}" y1="${y(t)}" y2="${y(t)}"/>
      <text class="tick" x="${left - 8}" y="${y(t) + 4}" text-anchor="end">${t} %</text>`).join("");
  const every = step < 44 ? Math.ceil(44 / step) : 1;
  const showTick = (i) => i === rows.length - 1 || (i % every === 0 && rows.length - 1 - i >= every);
  const xTicks = rows.map((r, i) => !showTick(i) ? "" : `<text class="tick" x="${x(i)}" y="${H - bottom + 20}" text-anchor="middle">${esc(r.season.slice(2))}</text>`).join("");
  const lines = series.map((s, k) => {
    const pts = rows.map((r, i) => (r.values[k] === null ? null : [x(i), y(r.values[k])]));
    const d = pts.filter(Boolean).map((pt, i) => `${i ? "L" : "M"}${pt[0].toFixed(1)},${pt[1].toFixed(1)}`).join(" ");
    const markers = pts.map((pt) => {
      if (!pt) return "";
      return s.shape === "square"
        ? `<rect class="${s.cls} mark" x="${pt[0] - 5}" y="${pt[1] - 5}" width="10" height="10" rx="1.5"/>`
        : `<circle class="${s.cls} mark" cx="${pt[0]}" cy="${pt[1]}" r="5.5"/>`;
    }).join("");
    const last = [...pts].reverse().find(Boolean);
    const lastVal = [...rows].reverse().find((r) => r.values[k] !== null)?.values[k];
    return { k, d, markers, last, lastVal, s };
  });
  // End labels, nudged apart when they collide.
  const ends = lines.filter((l) => l.last).map((l) => ({ ...l, ly: l.last[1] }));
  ends.sort((a, b) => a.ly - b.ly);
  for (let i = 1; i < ends.length; i++) if (ends[i].ly - ends[i - 1].ly < 36) ends[i].ly = ends[i - 1].ly + 36;
  const endLabels = ends.map((l) => `
      <text class="value" x="${W - right + 12}" y="${l.ly - 2}">${esc(l.s.name)}</text>
      <text class="tick" x="${W - right + 12}" y="${l.ly + 14}">${fmtPct(l.lastVal)}</text>`).join("");
  const cols = rows.map((r, i) => {
    const tip = `<strong>Temporada ${esc(r.season)}</strong>` + series.map((s, k) =>
      `${esc(s.name)}: ${r.values[k] === null ? "sin datos" : fmtPct(r.values[k])}${r.extra?.[k] ? ` <span class="muted">(${esc(r.extra[k])})</span>` : ""}`).join("<br>");
    const label = `Temporada ${r.season}. ` + series.map((s, k) => `${s.name}: ${r.values[k] === null ? "sin datos" : fmtPct(r.values[k])}`).join(". ");
    const x0 = i === 0 ? left - step / 2 : x(i) - step / 2;
    return `
      <rect class="hit" x="${x0}" y="${top}" width="${step}" height="${H - top - bottom}" tabindex="0" role="img"
            aria-label="${esc(label)}" data-tip="${esc(tip)}"/>
      <line class="focus-ring" x1="${x(i)}" x2="${x(i)}" y1="${top}" y2="${H - bottom}"/>`;
  }).join("");
  return `
    <ul class="chart-legend" aria-hidden="true">
      ${series.map((s) => `<li><span class="swatch ${s.cls} ${s.shape === "square" ? "sq" : ""}"></span>${esc(s.name)}</li>`).join("")}
    </ul>
    <figure class="chart" style="margin:0;">
      <figcaption class="visually-hidden">Evolución de la conversión por temporada: ${series.map((s) => s.name).join(" y ")}.</figcaption>
      <svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="Conversión por temporada">
        ${grid}
        <line class="axis-line" x1="${left}" x2="${W - right}" y1="${H - bottom}" y2="${H - bottom}"/>
        ${xTicks}
        ${lines.map((l) => `<path class="line l${l.k + 1}" d="${l.d}"/>`).join("")}
        ${lines.map((l) => l.markers).join("")}
        ${endLabels}
        ${cols}
      </svg>
      <div class="chart-tip" hidden></div>
    </figure>`;
}

function bindChartTips(root = document) {
  root.querySelectorAll(".chart").forEach((fig) => {
    const tip = fig.querySelector(".chart-tip");
    if (!tip) return;
    const show = (el) => {
      tip.innerHTML = el.dataset.tip;
      tip.hidden = false;
      const fb = fig.getBoundingClientRect();
      const eb = el.getBoundingClientRect();
      const cx = Math.min(Math.max(eb.left + eb.width / 2 - fb.left, 80), fb.width - 80);
      tip.style.left = `${cx}px`;
      tip.style.top = `${Math.max(eb.top - fb.top + (el.tagName === "rect" && eb.height > 100 ? 40 : 6), 0)}px`;
    };
    const hide = () => { tip.hidden = true; };
    fig.querySelectorAll("[data-tip]").forEach((el) => {
      el.addEventListener("pointerenter", () => show(el));
      el.addEventListener("focus", () => show(el));
      el.addEventListener("pointerleave", hide);
      el.addEventListener("blur", hide);
    });
    fig.addEventListener("keydown", (e) => { if (e.key === "Escape") hide(); });
  });
}

function wilson(k, n) {
  if (!n || n <= 0) return null;
  const z = 1.959963984540054;
  const p = k / n;
  const z2 = z * z;
  const denom = 1 + z2 / n;
  const center = (p + z2 / (2 * n)) / denom;
  const margin = (z * Math.sqrt((p * (1 - p) + z2 / (4 * n)) / n)) / denom;
  return {
    pct: (100 * p).toFixed(1),
    low: (100 * Math.max(0, center - margin)).toFixed(1),
    high: (100 * Math.min(1, center + margin)).toFixed(1),
  };
}

function isDirectValid(r) {
  return r.is_valid !== 0 && r.is_valid !== false && r.outcome !== "pass" && r.execution_type !== "indirect_pass";
}

function displaySide(rawSide, perspective) {
  if (!rawSide || !SIDE_FLIP[rawSide]) return null;
  return perspective === "keeper" ? SIDE_FLIP[rawSide] : rawSide;
}

function summarize(rows) {
  const valid = rows.filter(isDirectValid);
  const known = valid.filter((r) => r.outcome && r.outcome !== "unknown");
  const goals = valid.filter((r) => r.outcome === "goal" || r.outcome === "goal_inferred").length;
  const saves = valid.filter((r) => r.outcome === "save_confirmed" || r.outcome === "save_inferred").length;
  const savesConfirmed = valid.filter((r) => r.outcome === "save_confirmed").length;
  const savesInferred = valid.filter((r) => r.outcome === "save_inferred").length;
  const woodwork = valid.filter((r) => r.outcome === "woodwork").length;
  const offTarget = valid.filter((r) => r.outcome === "off_target").length;
  const passes = rows.filter((r) => r.outcome === "pass").length;
  const unknown = valid.filter((r) => !r.outcome || r.outcome === "unknown").length;
  const withKeeper = valid.filter((r) => Boolean(r.keeper_person_id)).length;
  const withZone = valid.filter((r) => Boolean(r.provider_side)).length;
  const withKeeperDir = valid.filter((r) => Boolean(r.keeper_direction)).length;
  return {
    physical: rows.length,
    valid: valid.length,
    known: known.length,
    goals,
    saves,
    savesConfirmed,
    savesInferred,
    woodwork,
    offTarget,
    passes,
    unknown,
    withKeeper,
    withZone,
    withKeeperDir,
    conv: wilson(goals, known.length),
    savePerAttempt: wilson(saves, known.length),
    saveVsGoal: wilson(saves, goals + saves),
  };
}

function sanitizeCsvCell(v) {
  if (v === null || v === undefined) return "";
  const s = String(v);
  const safe = FORMULA_PREFIXES.includes(s[0]) ? "'" + s : s;
  return /[",\n\r]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}

function downloadFilteredCsv(rows, filename) {
  const cols = [
    "event_key", "competition", "season", "local_date", "home", "away", "team",
    "defending_team", "period", "clock", "taker_person_id", "taker",
    "keeper_person_id", "keeper", "keeper_method", "foot", "provider_side",
    "height", "target", "keeper_direction", "outcome", "outcome_method",
  ];
  const lines = [cols.join(",")];
  for (const r of rows) {
    lines.push(cols.map((c) => sanitizeCsvCell(r[c])).join(","));
  }
  const blob = new Blob([lines.join("\n") + "\n"], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

async function fetchJson(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`Error ${res.status} al cargar ${path}`);
  return res.json();
}

async function loadEdition(edKey) {
  if (state.editionCache.has(edKey)) return state.editionCache.get(edKey);
  const info = state.manifest.editions[edKey];
  if (!info) return [];
  const data = await fetchJson(`${DATA_ROOT}/${info.path}`);
  state.editionCache.set(edKey, data);
  return data;
}

async function loadEditions(edKeys) {
  const unique = [...new Set(edKeys)];
  const chunks = await Promise.all(unique.map(loadEdition));
  return chunks.flat();
}

async function loadAllRecords() {
  if (state.allLoaded) return state.allLoaded;
  const all = await loadEditions(Object.keys(state.manifest.editions));
  all.sort((a, b) =>
    (a.local_date || "").localeCompare(b.local_date || "") ||
    (a.event_key || "").localeCompare(b.event_key || "")
  );
  state.allLoaded = all;
  return all;
}

function parseHash() {
  const raw = (location.hash || "#inicio").slice(1);
  const [pathPart, queryPart] = raw.split("?");
  const segments = pathPart.split("/").map(decodeURIComponent).filter(Boolean);
  const params = new URLSearchParams(queryPart || "");
  return { route: segments[0] || "inicio", arg: segments.slice(1).join("/"), params };
}

function renderGoalMap(rows, { title = "Zonas de lanzamiento reportadas", cellFilter = null, onCellAction = null } = {}) {
  const valid = rows.filter(isDirectValid);
  const withZone = valid.filter((r) => r.provider_side);
  if (!withZone.length) {
    // No zone data at all: a short note instead of an empty widget.
    return `<p class="note stack">Sin datos de zona del balón en esta selección. La zona solo está disponible para la temporada 2017/18 (Wyscout).</p>`;
  }
  const cells = {};
  const sideOnly = { left: 0, center: 0, right: 0 };
  let woodwork = 0;
  let offTarget = 0;

  for (const r of withZone) {
    const s = displaySide(r.provider_side, state.perspective);
    if (!s) continue;
    sideOnly[s]++;
    if (r.target === "post" || r.outcome === "woodwork") {
      woodwork++;
      continue;
    }
    if (r.target === "out" || r.outcome === "off_target") {
      offTarget++;
      continue;
    }
    if (r.height && HEIGHT_ES[r.height]) {
      const key = `${r.height}_${s}`;
      cells[key] = cells[key] || { total: 0, goals: 0 };
      cells[key].total++;
      if (r.outcome === "goal" || r.outcome === "goal_inferred") cells[key].goals++;
    }
  }

  const maxCell = Math.max(1, ...Object.values(cells).map((c) => c.total));
  const heights = ["high", "center", "low"];
  const sides = ["left", "center", "right"];
  const perspLabel = state.perspective === "taker" ? "Lanzador mirando a portería" : "Portero (espejo horizontal)";

  const gridHtml = heights.map((h) =>
    sides.map((s) => {
      const key = `${h}_${s}`;
      const c = cells[key] || { total: 0, goals: 0 };
      const alpha = c.total ? (0.12 + 0.45 * (c.total / maxCell)).toFixed(2) : "0";
      const pct = c.total ? `${Math.round((100 * c.goals) / c.total)} % gol` : "0 tiros";
      const activeCls = cellFilter === key ? "active-cell" : "";
      return `
        <button type="button" class="goal-cell ${activeCls}" data-goal-cell="${key}"
                style="background: color-mix(in srgb, var(--series-1) ${Math.round(alpha * 100)}%, var(--surface));"
                aria-label="${HEIGHT_ES[h]} ${SIDE_ES[s]}: ${c.total} tiros, ${c.goals} goles">
          <span class="cell-label">${HEIGHT_ES[h]} · ${SIDE_ES[s]}</span>
          <span class="cell-count">${c.total}</span>
          <span class="cell-sub">${pct}</span>
        </button>`;
    }).join("")
  ).join("");

  return `
    <section class="card" aria-label="${esc(title)}">
      <div class="btn-row" style="justify-content:space-between; margin-bottom:0.5rem;">
        <div>
          <h3 style="margin:0;">${esc(title)}</h3>
          <p class="note" style="margin:0.25rem 0 0;">Con zona: <strong>${fmtN(withZone.length)} de ${fmtN(valid.length)}</strong> tiros · Vista: <strong>${perspLabel}</strong>. Las zonas son las del proveedor y aún no se han validado de forma independiente.</p>
        </div>
        <div class="btn-row">
          <button type="button" class="btn btn-sm" data-toggle-perspective="taker" ${state.perspective === "taker" ? 'aria-pressed="true"' : ""}>Vista lanzador</button>
          <button type="button" class="btn btn-sm" data-toggle-perspective="keeper" ${state.perspective === "keeper" ? 'aria-pressed="true"' : ""}>Vista portero</button>
        </div>
      </div>
      ${withZone.length > 0 && withZone.length < 10 ? '<p class="alert alert-info">Muestra pequeña. Estos tiros describen el historial disponible y no permiten establecer una preferencia fiable.</p>' : ''}
      ${withZone.length === 0 ? `<div class="alert alert-info">Sin observaciones de zona en esta selección (0/${valid.length}).</div>` : `
        <div class="goal-frame-wrap">
          <div class="goal-out-strip">
            <span><strong>Fuera:</strong> ${offTarget}</span>
            <span><strong>Madera (poste/larguero):</strong> ${woodwork}</span>
            <span><strong>Total por lado:</strong> Izq ${sideOnly.left} · Cen ${sideOnly.center} · Der ${sideOnly.right}</span>
          </div>
          <div class="goal-posts">
            <div class="goal-grid">${gridHtml}</div>
          </div>
        </div>
        <details style="margin-top:0.5rem;">
          <summary class="note">Ver los mismos datos en tabla</summary>
          <div class="table-wrap" style="margin-top:0.4rem;">
            <table>
              <thead><tr><th>Altura</th><th>Izquierda</th><th>Centro</th><th>Derecha</th></tr></thead>
              <tbody>
                ${heights.map((h) => `<tr><th>${HEIGHT_ES[h]}</th>${sides.map((s) => {
                  const c = cells[`${h}_${s}`] || { total: 0, goals: 0 };
                  return `<td>${c.total} (${c.goals} goles)</td>`;
                }).join("")}</tr>`).join("")}
              </tbody>
            </table>
          </div>
        </details>
      `}
    </section>
  `;
}

function renderAttemptsTable(rows, limit = 100, caption = "Lanzamientos") {
  if (!rows.length) {
    return `<div class="alert alert-info"><strong>Sin resultados.</strong> Ningún lanzamiento coincide con los filtros actuales.</div>`;
  }
  const shown = rows.slice(0, limit);
  const person = (id, name, rol) => id
    ? `<a href="#persona/${encodeURIComponent(id)}${rol ? `?rol=${rol}` : ""}">${esc(name)}</a>`
    : esc(name || "—");
  return `
    <div class="table-wrap" role="region" aria-label="${esc(caption)}" tabindex="0">
      <table class="stackable">
        <caption class="visually-hidden">${esc(caption)}</caption>
        <thead>
          <tr>
            <th scope="col">Fecha</th><th scope="col">Partido</th><th scope="col">Minuto</th>
            <th scope="col">Lanzador</th><th scope="col">Portero</th><th scope="col">Resultado</th>
            <th scope="col">Zona</th><th scope="col"><span class="visually-hidden">Ficha</span></th>
          </tr>
        </thead>
        <tbody>
          ${shown.map((r) => `
            <tr>
              <td data-label="Fecha">${dateHtml(r.local_date)}<div class="muted small">${esc(r.competition)} ${esc(r.season)}</div></td>
              <td data-label="Partido"><a href="#partido/${encodeURIComponent(r.fixture_id)}">${esc(r.home)} ${r.home_goals}–${r.away_goals} ${esc(r.away)}</a></td>
              <td data-label="Minuto">${esc(clockText(r))}</td>
              <td data-label="Lanzador">${person(r.taker_person_id, r.taker, "taker")}<div class="muted small">${esc(r.team)}</div></td>
              <td data-label="Portero">${r.keeper_person_id ? person(r.keeper_person_id, r.keeper, "keeper") : `<span class="muted">No identificado</span>`}</td>
              <td data-label="Resultado">${outcomeBadge(r.outcome)}</td>
              <td data-label="Zona">${r.provider_side ? `${SIDE_ES[displaySide(r.provider_side, state.perspective)] || r.provider_side}${r.height ? " · " + (HEIGHT_ES[r.height] || r.height) : ""}` : `<span class="muted">—</span>`}</td>
              <td data-label="Ficha"><a href="#intento/${encodeURIComponent(r.event_key)}" aria-label="Ver ficha del penalti de ${esc(r.taker)} (${esc(fmtDate(r.local_date))})">Ver ficha</a></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
    ${rows.length > limit ? `<p class="note" style="margin-top:0.6rem;">Se muestran los primeros ${fmtN(limit)} de ${fmtN(rows.length)}. La descarga CSV incluye los ${fmtN(rows.length)}.</p>` : ""}
  `;
}

async function viewInicio() {
  const m = state.manifest;
  const ov = m.overall_metrics;
  const isPublic = m.mode === "public-release";
  const main = document.getElementById("main-content");
  const aggs = m.historical_aggregates || [];
  const leagues = leagueSummary(aggs);
  const seasonsCount = new Set(Object.values(m.editions).map((e) => `${e.competition}|${e.season}`)).size;
  const so = state.shootouts;
  const covNote = isPublic
    ? `<p>La temporada 2017/18 procede de Wyscout Open Data (<strong>CC BY 4.0</strong>). El histórico de las cinco ligas se basa en football-data de David Schoch (<strong>ODC-By 1.0</strong>). En LaLiga y Premier League 2018/19–2024/25, Open Penalty añade el portero y el desenlace documentados, con enlace a la fuente.</p>
       <p>En el resto de temporadas el lanzador aparece con el nombre que da la fuente y sin portero. En las temporadas más antiguas la fuente apenas anota los penaltis fallados: se publican, pero no cuentan en las tasas de conversión. Cuando el resultado aparece como «inferido» se ha deducido del marcador.</p>
       <p><a href="#datos">Ver fuentes, licencias y descargas</a></p>`
    : `<p>El archivo histórico español es parcial en 2000/01–2002/03 y sesgado hacia goles en 2003/04. Consulta la cobertura antes de comparar épocas en <a href="#datos">Datos</a>.</p>`;

  main.innerHTML = `
    <section class="hero">
      <h1>Archivo abierto de penaltis de fútbol</h1>
      <p class="lead">${fmtN(m.records_exported)} penaltis de las cinco grandes ligas y ${so ? fmtN(so.shootouts.length) : "108"} tandas de Mundiales, Eurocopas y Copas América. Busca a un jugador, compara ligas o abre cualquier lanzamiento para ver de dónde sale cada dato.</p>
    </section>

    <section class="card search-card" aria-labelledby="search-label">
      <label id="search-label" for="global-search">Busca un lanzador, un portero o un club</label>
      <div class="search-row">
        <input id="global-search" class="search-input" type="search" autocomplete="off" spellcheck="false"
               placeholder="Por ejemplo: Messi, Oblak, Sergio Ramos" aria-describedby="search-hint" aria-controls="global-search-results">
      </div>
      <p id="search-hint" class="search-hint">No hace falta escribir tildes. Escribe al menos dos letras.</p>
      <div id="global-search-results" class="search-results" role="region" aria-live="polite" aria-label="Resultados de búsqueda"></div>
    </section>

    <div class="grid grid-4 stack">
      <div class="kpi">
        <div class="kpi-label">Penaltis de liga</div>
        <div class="kpi-value">${fmtN(m.records_exported)}</div>
        <div class="kpi-sub">${fmtN(seasonsCount)} temporadas de 5 ligas</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Tandas de penaltis</div>
        <div class="kpi-value">${so ? fmtN(so.shootouts.length) : "108"}</div>
        <div class="kpi-sub">${so ? fmtN(so.kicks.length) : "1.054"} tiros · 1976–2026</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Con portero identificado</div>
        <div class="kpi-value">${fmtN(ov.coverage.keeper_identified.known)}</div>
        <div class="kpi-sub">LaLiga y Premier 2017/18–2024/25 y las otras ligas en 2017/18</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Personas con ficha</div>
        <div class="kpi-value">${fmtN(m.people_count)}</div>
        <div class="kpi-sub">Lanzadores y porteros</div>
      </div>
    </div>

    ${leagues.length ? `
    <section class="card" aria-labelledby="h-conv">
      <div class="card-head">
        <div>
          <h2 id="h-conv">¿En qué liga se marcan más penaltis?</h2>
          <p class="note" style="margin:0;">Porcentaje de penaltis convertidos en las temporadas con datos fiables de fallos. La línea gris es el intervalo de confianza del 95 %: si dos líneas se solapan, la diferencia puede deberse al azar.</p>
        </div>
        <a class="btn btn-sm" href="#rankings">Ver comparativa completa</a>
      </div>
      ${renderLeagueDotChart(leagues)}
      <details style="margin-top:0.5rem;">
        <summary class="note">Ver los mismos datos en tabla</summary>
        <div class="table-wrap" style="margin-top:0.5rem;">
          <table>
            <caption class="visually-hidden">Conversión por liga</caption>
            <thead><tr><th scope="col">Liga</th><th scope="col">Temporadas</th><th scope="col" class="num">Goles / tiros</th><th scope="col" class="num">Conversión</th><th scope="col" class="num">IC 95 %</th></tr></thead>
            <tbody>${leagues.map((r) => `<tr><th scope="row">${esc(r.c)}</th><td>${esc(r.first)}–${esc(r.last)}</td><td class="num">${fmtN(r.goals)} / ${fmtN(r.n)}</td><td class="num">${fmtPct(r.w.pct)}</td><td class="num">${fmtCi(r.w)}</td></tr>`).join("")}</tbody>
          </table>
        </div>
      </details>
    </section>` : ""}

    <h2>Qué puedes hacer</h2>
    <div class="feature-grid">
      <a class="feature" href="#explorar"><strong>Explorar lanzamientos</strong><span>Filtra por liga, temporada y resultado, y descarga la selección en CSV.</span><span class="go">Abrir el explorador</span></a>
      <a class="feature" href="#rankings"><strong>Rankings y ligas</strong><span>Mejores lanzadores y porteros, y conversión por liga y temporada.</span><span class="go">Ver rankings</span></a>
      <a class="feature" href="#tandas"><strong>Tandas de penaltis</strong><span>Sigue cada tanda tiro a tiro: Mundiales, Eurocopas y Copas América.</span><span class="go">Ver tandas</span></a>
      <a class="feature" href="#duelo"><strong>Cara a cara</strong><span>Enfrenta a un lanzador con un portero y mira sus duelos reales.</span><span class="go">Comparar</span></a>
    </div>

    <section class="card" aria-labelledby="h-ex">
      <h2 id="h-ex">Para empezar</h2>
      <ul class="example-list">
        <li><a href="#intento/es%3A2018%2F19%3A362%3A2"><span>Sergio Ramos contra Bounou · Girona 1–4 Real Madrid <small>(26 ago 2018)</small></span></a></li>
        <li><a href="#persona/OP00129"><span>Lionel Messi · todos sus penaltis en LaLiga</span></a></li>
        <li><a href="#persona/OP00175"><span>Cristiano Ronaldo · LaLiga y Premier League</span></a></li>
        <li><a href="#explorar?comp=Serie+A&season=2019%2F20"><span>Serie A 2019/20 · el récord de 187 penaltis</span></a></li>
        <li><a href="#intento/wy%3A178487325"><span>Un jugador de campo bajo palos en un penalti</span></a></li>
        <li><a href="#tandas?id=wc2018%3A2058004"><span>Tanda del Mundial 2018, tiro a tiro</span></a></li>
      </ul>
    </section>

    <details class="disclosure">
      <summary>Sobre los datos: fuentes, cobertura y licencias</summary>
      <div class="disclosure-body">${covNote}</div>
    </details>
  `;

  bindChartTips(main);
  const input = document.getElementById("global-search");
  const box = document.getElementById("global-search-results");
  input.addEventListener("input", () => {
    const q = normText(input.value);
    if (q.length < 2) {
      box.innerHTML = "";
      return;
    }
    const tokens = q.split(" ");
    const hits = state.people
      .filter((p) => {
        const hay = normText(`${p.name} ${p.person_id} ${p.clubs.join(" ")} ${p.roles.join(" ")}`);
        return tokens.every((t) => hay.includes(t));
      })
      .slice(0, 12);
    if (!hits.length) {
      box.innerHTML = `<p class="note" style="margin:0;">Sin coincidencias para «${esc(input.value)}». Prueba con el apellido o sin tildes.</p>`;
      return;
    }
    box.innerHTML = hits.map((p) => `
      <a class="search-hit" href="#persona/${encodeURIComponent(p.person_id)}">
        <div>
          <strong>${esc(p.name)}</strong>
          <div class="muted small">${esc(p.clubs.slice(0, 4).join(", "))}${p.clubs.length > 4 ? "…" : ""} · ${esc(p.seasons[0])}–${esc(p.seasons[p.seasons.length - 1])}</div>
        </div>
        <div class="btn-row">
          ${p.taker_records ? `<span class="badge badge-neutral">${fmtN(p.taker_records)} como lanzador</span>` : ""}
          ${p.keeper_records ? `<span class="badge badge-neutral">${fmtN(p.keeper_records)} como portero</span>` : ""}
        </div>
      </a>
    `).join("");
  });
}

async function viewExplorar(params) {
  const main = document.getElementById("main-content");
  main.innerHTML = `<div class="loading-box">Cargando lanzamientos…</div>`;

  const comp = params.get("comp") || "";
  const season = params.get("season") || "";
  const outcome = params.get("outcome") || "";
  const onlyZone = params.get("only_zone") === "1";
  const onlyKeeper = params.get("only_keeper") === "1";
  const q = params.get("q") || "";
  const cell = params.get("cell") || "";

  // Load only matching editions for performance
  const edKeys = Object.entries(state.manifest.editions)
    .filter(([, info]) => (!comp || info.competition === comp) && (!season || info.season === season))
    .map(([k]) => k);
  const rawRows = await loadEditions(edKeys);

  const qNorm = normText(q);
  const filtered = rawRows.filter((r) => {
    if (outcome && r.outcome !== outcome) return false;
    if (onlyZone && !r.provider_side) return false;
    if (onlyKeeper && !r.keeper_person_id) return false;
    if (cell) {
      const s = displaySide(r.provider_side, state.perspective);
      if (`${r.height}_${s}` !== cell || r.target === "post" || r.target === "out") return false;
    }
    if (qNorm) {
      const hay = normText(`${r.taker} ${r.keeper || ""} ${r.home} ${r.away} ${r.team} ${r.event_key}`);
      if (!qNorm.split(" ").every((t) => hay.includes(t))) return false;
    }
    return true;
  }).sort((a, b) => (a.local_date || "").localeCompare(b.local_date || "") || (a.event_key || "").localeCompare(b.event_key || ""));

  const stats = summarize(filtered);
  const allComps = [...new Set(Object.values(state.manifest.editions).map((e) => e.competition))].sort();
  const allSeasons = [...new Set(Object.values(state.manifest.editions).map((e) => e.season))].sort().reverse();

  main.innerHTML = `
    <h1>Explorador de lanzamientos</h1>
    <p class="lead">Elige liga, temporada o resultado. Cada fila enlaza a la ficha del penalti con su fuente.</p>
    <form id="explorer-form" class="card" aria-label="Filtros">
      <div class="filters-grid">
        <div class="filter-field">
          <label for="f-comp">Competición</label>
          <select id="f-comp" name="comp">
            <option value="">Todas</option>
            ${allComps.map((c) => `<option value="${esc(c)}" ${c === comp ? "selected" : ""}>${esc(c)}</option>`).join("")}
          </select>
        </div>
        <div class="filter-field">
          <label for="f-season">Temporada</label>
          <select id="f-season" name="season">
            <option value="">Todas</option>
            ${allSeasons.map((s) => `<option value="${esc(s)}" ${s === season ? "selected" : ""}>${esc(s)}</option>`).join("")}
          </select>
        </div>
        <div class="filter-field">
          <label for="f-outcome">Resultado</label>
          <select id="f-outcome" name="outcome">
            <option value="">Todos</option>
            ${Object.entries(OUTCOME_LABELS).map(([k, [lbl]]) => `<option value="${k}" ${k === outcome ? "selected" : ""}>${esc(lbl)}</option>`).join("")}
          </select>
        </div>
        <div class="filter-field">
          <label for="f-q">Buscar</label>
          <input id="f-q" name="q" type="search" value="${esc(q)}" placeholder="Jugador, portero o club">
        </div>
      </div>
      <div class="btn-row">
        <label class="check"><input type="checkbox" name="only_keeper" value="1" ${onlyKeeper ? "checked" : ""}> Solo con portero identificado</label>
        <label class="check"><input type="checkbox" name="only_zone" value="1" ${onlyZone ? "checked" : ""}> Solo con zona del balón</label>
      </div>
      <div class="btn-row" style="margin-top:0.5rem;">
        <button type="submit" class="btn btn-primary">Aplicar filtros</button>
        <a class="btn" href="#explorar">Quitar filtros</a>
        ${cell ? `<button type="button" class="btn" id="clear-cell">Quitar zona seleccionada</button>` : ""}
        <button type="button" class="btn" id="btn-download-csv">Descargar CSV (${fmtN(filtered.length)})</button>
      </div>
    </form>

    <div class="grid grid-4" style="margin-bottom:1rem;">
      <div class="kpi"><div class="kpi-label">Lanzamientos</div><div class="kpi-value">${fmtN(stats.physical)}</div><div class="kpi-sub">${fmtN(stats.valid)} tiros directos${stats.passes ? ` · ${stats.passes} pase(s) indirecto(s)` : ""}</div></div>
      <div class="kpi"><div class="kpi-label">Conversión</div><div class="kpi-value">${stats.conv ? fmtPct(stats.conv.pct) : "Sin datos"}</div><div class="kpi-sub">${fmtN(stats.goals)} goles de ${fmtN(stats.known)}${stats.conv ? ` · IC 95 % ${fmtCi(stats.conv)}` : ""}</div></div>
      <div class="kpi"><div class="kpi-label">Con portero identificado</div><div class="kpi-value">${fmtN(stats.withKeeper)}</div><div class="kpi-sub">de ${fmtN(stats.valid)} · ${fmtN(stats.savesConfirmed + stats.savesInferred)} paradas</div></div>
      <div class="kpi"><div class="kpi-label">Resultado desconocido</div><div class="kpi-value">${fmtN(stats.unknown)}</div><div class="kpi-sub">No cuentan en la conversión</div></div>
    </div>

    ${(() => {
      const flagged = (state.manifest.historical_aggregates || [])
        .filter((a) => a.misses_underrecorded && (!comp || a.competition === comp) && (!season || a.season === season));
      if (!flagged.length) return "";
      const label = season && comp ? `${esc(comp)} ${esc(season)}` : `${flagged.length} temporada(s) de la selección`;
      return `<div class="alert"><strong>Atención: faltan fallos.</strong> En ${label} la fuente apenas anota los penaltis fallados. Los lanzamientos son reales, pero la conversión sale inflada y no es comparable con otras temporadas.</div>`;
    })()}

    ${renderGoalMap(filtered, { cellFilter: cell })}

    <section class="card" aria-labelledby="h-results">
      <h2 id="h-results">Resultados (${fmtN(filtered.length)})</h2>
      ${renderAttemptsTable(filtered, 120, "Lanzamientos filtrados")}
    </section>
  `;

  const applyForm = (extraOverrides = {}) => {
    const fd = new FormData(document.getElementById("explorer-form"));
    const next = new URLSearchParams();
    for (const [k, v] of fd.entries()) {
      if (v) next.set(k, v);
    }
    for (const [k, v] of Object.entries(extraOverrides)) {
      if (v) next.set(k, v); else next.delete(k);
    }
    location.hash = `#explorar${next.toString() ? "?" + next.toString() : ""}`;
  };

  document.getElementById("explorer-form").addEventListener("submit", (e) => {
    e.preventDefault();
    applyForm({ cell: "" });
  });
  document.getElementById("clear-cell")?.addEventListener("click", () => applyForm({ cell: "" }));
  document.getElementById("btn-download-csv")?.addEventListener("click", () => {
    downloadFilteredCsv(filtered, `open-penalty-seleccion-${filtered.length}.csv`);
  });
  main.querySelectorAll("[data-goal-cell]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetCell = btn.dataset.goalCell;
      applyForm({ cell: targetCell === cell ? "" : targetCell });
    });
  });
  bindPerspectiveButtons();
}

async function viewPersona(personId, params) {
  const main = document.getElementById("main-content");
  const person = state.people.find((p) => p.person_id === personId);
  if (!person) {
    // Merged records keep their old ids as former_ids: send old links to the current record.
    const merged = state.people.find((p) => (p.former_ids || []).includes(personId));
    if (merged) {
      const qs = params.toString();
      location.replace(`#persona/${encodeURIComponent(merged.person_id)}${qs ? `?${qs}` : ""}`);
      return;
    }
    main.innerHTML = `<div class="alert">Persona no encontrada: <span class="mono">${esc(personId)}</span>. <a href="#inicio">Volver al inicio</a></div>`;
    return;
  }
  main.innerHTML = `<div class="loading-box">Cargando historial de ${esc(person.name)}…</div>`;
  const rows = await loadEditions(person.editions);
  const asTaker = rows.filter((r) => r.taker_person_id === personId);
  const asKeeper = rows.filter((r) => r.keeper_person_id === personId);
  const defaultTab = params.get("rol") || (asTaker.length ? "taker" : "keeper");
  const activeRows = defaultTab === "keeper" ? asKeeper : asTaker;
  const stats = summarize(activeRows);

  main.innerHTML = `
    <nav class="breadcrumb" aria-label="Migas de pan"><a href="#inicio">Inicio</a> › <a href="#explorar">Explorar</a></nav>
    <h1>${esc(person.name)}</h1>
    <p class="lead">
      ${esc(person.clubs.join(", "))} · ${esc(person.seasons[0])}–${esc(person.seasons[person.seasons.length - 1])} (${person.seasons.length} temporada${person.seasons.length === 1 ? "" : "s"})
      <span class="muted small" style="display:block;">ID ${esc(person.person_id)}</span>
    </p>

    <nav class="tabs" aria-label="Rol">
      ${asTaker.length ? `<a class="tab-btn" ${defaultTab === "taker" ? 'aria-current="page"' : ""} href="#persona/${encodeURIComponent(personId)}?rol=taker">Como lanzador (${asTaker.length})</a>` : ""}
      ${asKeeper.length ? `<a class="tab-btn" ${defaultTab === "keeper" ? 'aria-current="page"' : ""} href="#persona/${encodeURIComponent(personId)}?rol=keeper">Como portero (${asKeeper.length})</a>` : ""}
    </nav>

    ${(() => {
      const byName = asTaker.filter((r) => (r.evidence || []).some((ev) => ev.field === "taker" && NAME_BASED_IDENTITY.has(ev.method)));
      if (!byName.length) return "";
      const comps = [...new Set(byName.map((r) => r.competition))].join(", ");
      return `<div class="alert alert-info"><strong>Identidad por nombre en ${byName.length === asTaker.length ? "todo el historial" : `${fmtN(byName.length)} de ${fmtN(asTaker.length)} penaltis`}</strong> (${esc(comps)}).
        La fuente de esas temporadas no trae un identificador de jugador: se han unido por el nombre completo de la lista de goleadores y por el nombre abreviado dentro de cada liga.
        Puede haber algún error con jugadores homónimos; la ficha de cada penalti explica cómo se atribuyó.</div>`;
    })()}

    ${(() => {
      if (defaultTab !== "taker") return "";
      const flagged = new Set((state.manifest.historical_aggregates || []).filter((x) => x.misses_underrecorded).map((x) => `${x.competition}|${x.season}`));
      const old = asTaker.filter((r) => flagged.has(`${r.competition}|${r.season}`));
      if (!old.length) return "";
      const rel = summarize(asTaker.filter((r) => !flagged.has(`${r.competition}|${r.season}`)));
      return `<div class="alert"><strong>Atención: ${fmtN(old.length)} de ${fmtN(asTaker.length)} penaltis son de temporadas en que la fuente apenas registra fallos</strong>, así que la conversión de arriba puede estar inflada.
        ${rel.known ? `Contando solo temporadas fiables: ${fmtPct(rel.conv.pct)} (${rel.goals} de ${rel.known}${rel.known < 10 ? ", muestra pequeña" : ""}).` : "No tiene penaltis en temporadas fiables."}</div>`;
    })()}

    ${stats.known < 10 ? `<div class="alert"><strong>Muestra pequeña (n = ${stats.known} con resultado conocido):</strong> Se muestran recuentos exactos; evita inferir preferencias estables con menos de 10 observaciones.</div>` : ""}

    ${defaultTab === "keeper" ? `
      <div class="grid grid-4" style="margin-bottom:1rem;">
        <div class="kpi"><div class="kpi-label">Penaltis afrontados</div><div class="kpi-value">${stats.valid}</div><div class="kpi-sub">${stats.known} desenlaces conocidos</div></div>
        <div class="kpi"><div class="kpi-label">Paradas acreditadas</div><div class="kpi-value">${stats.saves}</div><div class="kpi-sub">${stats.savesConfirmed} confirmadas · ${stats.savesInferred} inferidas</div></div>
        <div class="kpi"><div class="kpi-label">Goles / Madera / Fuera</div><div class="kpi-value">${stats.goals} / ${stats.woodwork} / ${stats.offTarget}</div><div class="kpi-sub">Paradas sobre tiros a puerta: ${stats.saveVsGoal ? fmtPct(stats.saveVsGoal.pct) : "—"}</div></div>
        <div class="kpi"><div class="kpi-label">Movimiento del portero</div><div class="kpi-value">${stats.withKeeperDir}/${stats.valid}</div><div class="kpi-sub">Sin observaciones de estirada en este corte</div></div>
      </div>
      ${stats.withKeeperDir === 0 ? `<div class="alert alert-info"><strong>Cobertura de movimiento 0/${stats.valid}:</strong> Los datos actuales identifican la presencia bajo palos y, en 2017/18, la zona del balón, pero no registran hacia qué lado se lanzó el portero. La dirección del balón recibido nunca sustituye a la estirada.</div>` : ""}
    ` : `
      <div class="grid grid-4" style="margin-bottom:1rem;">
        <div class="kpi"><div class="kpi-label">Tiros directos válidos</div><div class="kpi-value">${stats.valid}</div><div class="kpi-sub">${stats.passes ? `${stats.passes} pase indirecto excluido · ` : ""}${stats.unknown} desconocido(s)</div></div>
        <div class="kpi"><div class="kpi-label">Goles registrados</div><div class="kpi-value">${stats.goals}</div><div class="kpi-sub">Conversión: ${stats.conv ? `${fmtPct(stats.conv.pct)} (IC 95 % ${fmtCi(stats.conv)})` : "sin datos"}</div></div>
        <div class="kpi"><div class="kpi-label">Con zona reportada</div><div class="kpi-value">${stats.withZone}/${stats.valid}</div><div class="kpi-sub">Solo 2017/18 dispone de zonas</div></div>
        <div class="kpi"><div class="kpi-label">Con portero identificado</div><div class="kpi-value">${stats.withKeeper}/${stats.valid}</div><div class="kpi-sub">Cobertura documental según temporada</div></div>
      </div>
    `}

    ${renderGoalMap(activeRows, { title: defaultTab === "keeper" ? "Zonas del balón recibido (no es la estirada del portero)" : "Zonas de lanzamiento reportadas" })}

    <section class="card">
      <div class="btn-row" style="justify-content:space-between; margin-bottom:0.5rem;">
        <h2 style="margin:0;">Historial (${fmtN(activeRows.length)})</h2>
        <button type="button" class="btn btn-sm" id="btn-dl-person">Descargar CSV</button>
      </div>
      ${renderAttemptsTable(activeRows, 250, `Penaltis de ${person.name}`)}
    </section>
  `;

  document.getElementById("btn-dl-person")?.addEventListener("click", () => {
    downloadFilteredCsv(activeRows, `open-penalty-${personId}-${defaultTab}.csv`);
  });
  bindPerspectiveButtons();
}

async function viewDuelo(params) {
  const main = document.getElementById("main-content");
  const takers = state.people.filter((p) => p.taker_records > 0).slice(0, 200);
  const keepers = state.people.filter((p) => p.keeper_records > 0).slice(0, 200);
  const tId = params.get("taker") || takers[0]?.person_id || "";
  const kId = params.get("keeper") || keepers[0]?.person_id || "";

  let comparisonHtml = "";
  if (tId && kId) {
    const tObj = state.people.find((p) => p.person_id === tId);
    const kObj = state.people.find((p) => p.person_id === kId);
    const eds = [...new Set([...(tObj?.editions || []), ...(kObj?.editions || [])])];
    const rows = await loadEditions(eds);
    const tRows = rows.filter((r) => r.taker_person_id === tId);
    const kRows = rows.filter((r) => r.keeper_person_id === kId);
    const direct = rows.filter((r) => r.taker_person_id === tId && r.keeper_person_id === kId);
    const ts = summarize(tRows);
    const ks = summarize(kRows);

    comparisonHtml = `
      <section class="card">
        <h2>Enfrentamientos reales: ${esc(tObj?.name)} vs ${esc(kObj?.name)}</h2>
        ${direct.length === 0
          ? `<div class="alert alert-info"><strong>Sin enfrentamientos registrados en la muestra disponible.</strong> Los números de abajo son de cada uno contra cualquier rival, no de un duelo entre ellos.</div>`
          : `<p><strong>${direct.length} enfrentamiento(s) directo(s) registrado(s):</strong></p>${renderAttemptsTable(direct, 50)}`
        }
      </section>
      <div class="grid grid-2">
        <div class="card">
          <h3>${esc(tObj?.name)} contra cualquier portero</h3>
          <p>${ts.valid} tiros directos válidos · ${ts.goals} goles (${ts.conv ? fmtPct(ts.conv.pct) : "—"}) · ${ts.withZone} con zona.</p>
          <a class="btn btn-sm" href="#persona/${encodeURIComponent(tId)}?rol=taker">Abrir ficha completa</a>
        </div>
        <div class="card">
          <h3>${esc(kObj?.name)} contra cualquier lanzador</h3>
          <p>${ks.valid} tiros afrontados · ${ks.saves} paradas (${ks.savesConfirmed} conf., ${ks.savesInferred} inf.) · Movimiento: ${ks.withKeeperDir}/${ks.valid}.</p>
          <a class="btn btn-sm" href="#persona/${encodeURIComponent(kId)}?rol=keeper">Abrir ficha completa</a>
        </div>
      </div>
    `;
  }

  main.innerHTML = `
    <h1>Comparador cara a cara</h1>
    <p class="lead">Elige un lanzador y un portero para ver los penaltis en que se enfrentaron de verdad. Debajo, por separado, los números de cada uno contra cualquier rival.</p>
    <form id="duelo-form" class="card">
      <div class="grid grid-2">
        <div class="filter-field">
          <label for="d-taker">Lanzador</label>
          <select id="d-taker" name="taker">
            ${takers.map((p) => `<option value="${esc(p.person_id)}" ${p.person_id === tId ? "selected" : ""}>${esc(p.name)} (${p.taker_records})</option>`).join("")}
          </select>
        </div>
        <div class="filter-field">
          <label for="d-keeper">Portero</label>
          <select id="d-keeper" name="keeper">
            ${keepers.map((p) => `<option value="${esc(p.person_id)}" ${p.person_id === kId ? "selected" : ""}>${esc(p.name)} (${p.keeper_records})</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="btn-row" style="margin-top:0.75rem;">
        <button type="submit" class="btn btn-primary btn-sm">Comparar</button>
      </div>
    </form>
    ${comparisonHtml}
  `;
  document.getElementById("duelo-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    location.hash = `#duelo?taker=${encodeURIComponent(fd.get("taker"))}&keeper=${encodeURIComponent(fd.get("keeper"))}`;
  });
}

async function viewPartido(fixtureId) {
  const main = document.getElementById("main-content");
  main.innerHTML = `<div class="loading-box">Buscando partido…</div>`;
  const all = await loadAllRecords();
  const rows = all.filter((r) => r.fixture_id === fixtureId);
  if (!rows.length) {
    main.innerHTML = `<div class="alert">Partido no encontrado: <span class="mono">${esc(fixtureId)}</span>.</div>`;
    return;
  }
  const f = rows[0];
  main.innerHTML = `
    <nav class="breadcrumb" aria-label="Migas de pan"><a href="#explorar?comp=${encodeURIComponent(f.competition)}&season=${encodeURIComponent(f.season)}">${esc(f.competition)} ${esc(f.season)}</a></nav>
    <h1>${esc(f.home)} ${f.home_goals}–${f.away_goals} ${esc(f.away)}</h1>
    <p class="lead">${esc(f.competition)} ${esc(f.season)} · ${dateHtml(f.local_date)} · ${rows.length} penalti${rows.length === 1 ? "" : "s"}</p>
    <section class="card">
      <h2>Penaltis del partido</h2>
      ${renderAttemptsTable(rows, 50, "Penaltis del partido")}
    </section>
  `;
}

async function viewIntento(eventKey) {
  const main = document.getElementById("main-content");
  main.innerHTML = `<div class="loading-box">Cargando ficha del lanzamiento…</div>`;
  const all = await loadAllRecords();
  const r = all.find((x) => x.event_key === eventKey || x.execution_id === eventKey);
  if (!r) {
    main.innerHTML = `<div class="alert">Lanzamiento no encontrado: <span class="mono">${esc(eventKey)}</span>.</div>`;
    return;
  }

  const keeperCell = r.keeper_person_id
    ? `<a href="#persona/${encodeURIComponent(r.keeper_person_id)}?rol=keeper">${esc(r.keeper)}</a> <span class="muted">(${esc(r.defending_team)})</span>`
    : `<span class="muted">No identificado</span> <span class="muted">(${esc(r.defending_team)})</span>`;
  const zoneCell = r.provider_side
    ? `${SIDE_ES[displaySide(r.provider_side, state.perspective)] || r.provider_side} · altura ${(HEIGHT_ES[r.height] || r.height || "—").toLowerCase()}${r.target ? ` · ${esc(TARGET_ES[r.target] || r.target)}` : ""}`
    : `<span class="muted">Sin datos</span>`;
  main.innerHTML = `
    <nav class="breadcrumb" aria-label="Migas de pan">
      <a href="#partido/${encodeURIComponent(r.fixture_id)}">${esc(r.home)} ${r.home_goals}–${r.away_goals} ${esc(r.away)}</a>
    </nav>
    <p class="eyebrow">${esc(r.competition)} ${esc(r.season)} · ${dateHtml(r.local_date)}</p>
    <h1>${esc(r.taker)} · ${esc(String(r.clock || "").replace("'", "′"))}</h1>
    <p class="lead">${outcomeBadge(r.outcome)} <span style="margin-left:0.35rem;">${esc(human(OUTCOME_METHOD_ES, r.outcome_method))}</span></p>

    <div class="grid grid-2">
      <section class="card" aria-labelledby="h-shot">
        <h2 id="h-shot">El lanzamiento</h2>
        <table class="kv">
          <tbody>
            <tr><th scope="row">Lanzador</th><td>${r.taker_person_id ? `<a href="#persona/${encodeURIComponent(r.taker_person_id)}?rol=taker">${esc(r.taker)}</a>` : esc(r.taker)} <span class="muted">(${esc(r.team)})</span></td></tr>
            <tr><th scope="row">Portero</th><td>${keeperCell}</td></tr>
            <tr><th scope="row">Minuto</th><td>${esc(clockText(r))}</td></tr>
            <tr><th scope="row">Resultado</th><td>${outcomeBadge(r.outcome)}</td></tr>
            <tr><th scope="row">Cómo se sabe el portero</th><td>${esc(human(KEEPER_METHOD_ES, r.keeper_method))}</td></tr>
            <tr><th scope="row">Pie</th><td>${r.foot ? (r.foot === "left" ? "Izquierdo" : "Derecho") : `<span class="muted">Sin datos</span>`}</td></tr>
            <tr><th scope="row">Zona del balón</th><td>${zoneCell}</td></tr>
            <tr><th scope="row">Movimiento portero</th><td>${r.keeper_direction ? esc(r.keeper_direction) : `<span class="muted">Sin datos (ninguna fuente lo registra aún)</span>`}</td></tr>
          </tbody>
        </table>
      </section>

      <section class="card" aria-labelledby="h-ev">
        <h2 id="h-ev">De dónde sale cada dato</h2>
        ${(r.evidence && r.evidence.length) ? `
          <ul class="evidence-list">
            ${r.evidence.map((ev) => `
              <li>
                <strong>${esc(human(FIELD_ES, ev.field))}</strong>
                <div class="small">${esc(human(EVIDENCE_METHOD_ES, human(OUTCOME_METHOD_ES, human(KEEPER_METHOD_ES, ev.method))))}</div>
                <div class="muted small mono">${esc(ev.source_id)}</div>
                ${ev.url && ev.url.startsWith("https://") ? `<a class="small" href="${esc(ev.url)}" target="_blank" rel="noopener noreferrer">Abrir la fuente <span aria-hidden="true">↗</span><span class="visually-hidden">(se abre en otra pestaña)</span></a>` : ""}
              </li>`).join("")}
          </ul>
        ` : `<p class="muted">Sin evidencias detalladas adjuntas.</p>`}
        ${(r.reviews && r.reviews.length) ? `
          <div class="alert" style="margin-top:0.75rem;margin-bottom:0;">
            <strong>Pendiente de revisión:</strong>
            ${r.reviews.map((rv) => `<span class="badge badge-warn">${esc(rv.category)}: ${esc(rv.reason)}</span>`).join(" ")}
          </div>
        ` : ""}
      </section>
    </div>

    ${renderGoalMap([r], { title: "Zona del balón" })}

    <details class="disclosure">
      <summary>Datos técnicos</summary>
      <div class="disclosure-body">
        <table class="kv"><tbody>
          <tr><th scope="row">Clave del evento</th><td class="mono">${esc(r.event_key)}</td></tr>
          <tr><th scope="row">ID canónico</th><td class="mono">${esc(r.execution_id)}</td></tr>
          <tr><th scope="row">Periodo / reloj</th><td class="num-inline">${esc(r.period)} ${esc(r.clock)}</td></tr>
          <tr><th scope="row">Método del resultado</th><td class="mono">${esc(r.outcome_method)}</td></tr>
          <tr><th scope="row">Portero (método · estado · rol)</th><td class="mono">${esc(r.keeper_method)} · ${esc(r.keeper_status)} · ${esc(r.keeper_role)}</td></tr>
          ${r.taker_person_id ? `<tr><th scope="row">ID del lanzador</th><td class="mono">${esc(r.taker_person_id)}</td></tr>` : ""}
          ${r.keeper_person_id ? `<tr><th scope="row">ID del portero</th><td class="mono">${esc(r.keeper_person_id)}</td></tr>` : ""}
        </tbody></table>
      </div>
    </details>

    <section class="card">
      <h2>¿Algún dato está mal?</h2>
      <p class="note">Propón una corrección con una fuente pública. Se revisa a mano en GitHub antes de cambiar nada.</p>
      <form id="corr-form" class="grid grid-2">
        <div class="filter-field">
          <label for="c-field">Campo a corregir</label>
          <select id="c-field" name="field_name">
            <option value="keeper">Portero efectivo</option>
            <option value="taker">Lanzador</option>
            <option value="outcome">Desenlace</option>
            <option value="clock">Minuto / reloj</option>
            <option value="ball_zone">Zona / dirección</option>
          </select>
        </div>
        <div class="filter-field">
          <label for="c-val">Valor propuesto</label>
          <input id="c-val" name="proposed_value" type="text" required placeholder="p. ej. Yassine Bounou">
        </div>
        <div class="filter-field">
          <label for="c-url">Enlace a la fuente (acta, crónica o vídeo)</label>
          <input id="c-url" name="evidence_url" type="url" required placeholder="https://…" inputmode="url">
        </div>
        <div class="filter-field">
          <label for="c-exp">Explicación breve</label>
          <input id="c-exp" name="explanation" type="text" required placeholder="Motivo verificable de la corrección">
        </div>
        <div class="btn-row" style="grid-column:1 / -1;">
          <button type="button" id="corr-gh-btn" class="btn btn-primary">Enviar en GitHub <span aria-hidden="true">↗</span></button>
          <button type="submit" class="btn">Descargar como JSON</button>
        </div>
      </form>
    </section>
  `;

  function buildCorrectionPayload() {
    const form = document.getElementById("corr-form");
    const fd = new FormData(form);
    return {
      event_key: r.event_key,
      execution_id: r.execution_id,
      dataset_version: state.manifest.version,
      field_name: String(fd.get("field_name") || ""),
      proposed_value: String(fd.get("proposed_value") || "").trim(),
      evidence_url: String(fd.get("evidence_url") || "").trim(),
      explanation: String(fd.get("explanation") || "").trim(),
      state: "recibida_local",
    };
  }

  document.getElementById("corr-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const payload = buildCorrectionPayload();
    const blob = new Blob([JSON.stringify(payload, null, 2) + "\n"], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `correccion-${r.event_key.replaceAll(":", "_")}.json`;
    a.click();
    URL.revokeObjectURL(url);
  });

  document.getElementById("corr-gh-btn").addEventListener("click", () => {
    const form = document.getElementById("corr-form");
    if (!form.reportValidity()) return;
    const p = buildCorrectionPayload();
    const title = `[Corrección] ${p.event_key} · ${p.field_name}`;
    const body = [
      `### Propuesta de corrección · Open Penalty`,
      `- **Clave de evento:** \`${p.event_key}\``,
      `- **ID canónico:** \`${p.execution_id}\``,
      `- **Partido:** ${r.competition} ${r.season} · ${r.local_date} · ${r.home} ${r.home_goals}–${r.away_goals} ${r.away}`,
      `- **Versión del paquete:** \`${p.dataset_version}\``,
      `- **Campo a corregir:** \`${p.field_name}\``,
      `- **Valor propuesto:** ${p.proposed_value}`,
      `- **Evidencia pública:** ${p.evidence_url}`,
      `- **Explicación:** ${p.explanation}`,
    ].join("\n");
    const ghUrl = `${GITHUB_REPO}/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`;
    window.open(ghUrl, "_blank", "noopener,noreferrer");
  });
  bindPerspectiveButtons();
}

async function viewRankings(params) {
  const main = document.getElementById("main-content");
  main.innerHTML = `<div class="loading-box">Calculando rankings y comparativa…</div>`;
  const all = await loadAllRecords();

  const tab = params.get("tab") || "comparativa";
  const compFilter = params.get("comp") || "";
  const minN = Math.max(1, Number(params.get("min") || 8));
  const comps = [...new Set(all.map((r) => r.competition))].sort();
  const aggs = state.manifest.historical_aggregates || [];

  // 1. LaLiga vs Premier League 2017/18–2024/25 parallel comparison (from permitted numeric aggregates)
  const parallelSeasons = ["2017/18", "2018/19", "2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25"];
  const aggMap = new Map(aggs.map((a) => [`${a.competition}|${a.season}`, a]));
  const compRows = parallelSeasons.map((s) => ({
    season: s,
    ll: aggMap.get(`LaLiga|${s}`) || null,
    pl: aggMap.get(`Premier League|${s}`) || null,
  })).filter((x) => x.ll || x.pl);

  function sumAgg(list) {
    const tot = { direct_valid: 0, goals: 0, saves: 0, woodwork: 0, off_target: 0, unclass: 0, with_keeper: 0 };
    for (const x of list) {
      if (!x) continue;
      tot.direct_valid += x.direct_valid;
      tot.goals += x.goals;
      tot.saves += (x.saves_confirmed || 0) + (x.saves_inferred || 0);
      tot.woodwork += x.woodwork || 0;
      tot.off_target += x.off_target || 0;
      tot.unclass += x.not_scored_unclassified || 0;
      tot.with_keeper += x.with_keeper || 0;
    }
    return tot;
  }
  const leagueRows = [...new Set(aggs.map((a) => a.competition))].sort().map((c) => {
    const list = aggs.filter((a) => a.competition === c && !a.misses_underrecorded);
    const flagged = aggs.filter((a) => a.competition === c && a.misses_underrecorded);
    const tot = sumAgg(list);
    const seasons = list.map((a) => a.season).sort();
    return { c, tot, w: wilson(tot.goals, tot.direct_valid), first: seasons[0], last: seasons[seasons.length - 1], n: seasons.length,
             flagged: flagged.length, flaggedRows: flagged.reduce((s, a) => s + a.direct_valid, 0) };
  }).sort((a, b) => b.tot.direct_valid - a.tot.direct_valid);
  const llTot = sumAgg(compRows.map((x) => x.ll));
  const plTot = sumAgg(compRows.map((x) => x.pl));
  const llW = wilson(llTot.goals, llTot.direct_valid);
  const plW = wilson(plTot.goals, plTot.direct_valid);

  // 2. Player rankings computed strictly from currently loaded direct valid records
  // Seasons whose source barely logs misses would inflate conversion: they stay out of the rankings.
  const underrecorded = new Set(aggs.filter((a) => a.misses_underrecorded).map((a) => `${a.competition}|${a.season}`));
  const filtered = all.filter((r) => isDirectValid(r) && (!compFilter || r.competition === compFilter)
    && !underrecorded.has(`${r.competition}|${r.season}`));
  const takerMap = new Map();
  const keeperMap = new Map();

  for (const r of filtered) {
    if (!r.outcome || r.outcome === "unknown") continue;
    const isGoal = r.outcome === "goal" || r.outcome === "goal_inferred";
    const isSave = r.outcome === "save_confirmed" || r.outcome === "save_inferred";
    const isWood = r.outcome === "woodwork";
    const isOff = r.outcome === "off_target";
    const isUnclass = r.outcome === "not_scored" || r.outcome === "not_scored_inferred";

    if (r.taker_person_id) {
      const t = takerMap.get(r.taker_person_id) || { id: r.taker_person_id, name: r.taker, n: 0, goals: 0, misses: 0, comps: new Set() };
      t.n++;
      if (isGoal) t.goals++;
      else t.misses++;
      t.comps.add(r.competition);
      takerMap.set(r.taker_person_id, t);
    }
    if (r.keeper_person_id) {
      const k = keeperMap.get(r.keeper_person_id) || {
        id: r.keeper_person_id, name: r.keeper, n: 0, goals: 0, saves: 0, woodwork: 0, off_target: 0, unclass: 0, comps: new Set(),
      };
      k.n++;
      if (isGoal) k.goals++;
      else if (isSave) k.saves++;
      else if (isWood) k.woodwork++;
      else if (isOff) k.off_target++;
      else if (isUnclass) k.unclass++;
      k.comps.add(r.competition);
      keeperMap.set(r.keeper_person_id, k);
    }
  }

  const topTakers = [...takerMap.values()]
    .filter((t) => t.n >= minN)
    .map((t) => ({ ...t, w: wilson(t.goals, t.n), pct: (100 * t.goals) / t.n }))
    .sort((a, b) => b.pct - a.pct || b.goals - a.goals || a.name.localeCompare(b.name))
    .slice(0, 40);

  const topKeepers = [...keeperMap.values()]
    .filter((k) => k.n >= minN)
    .map((k) => ({
      ...k,
      classifiedMisses: k.saves + k.woodwork + k.off_target,
      totalMisses: k.saves + k.woodwork + k.off_target + k.unclass,
      wSave: wilson(k.saves, k.n),
      wSaveOnTarget: wilson(k.saves, k.goals + k.saves),
      savePct: (100 * k.saves) / k.n,
      stopPct: (100 * (k.n - k.goals)) / k.n,
    }))
    .sort((a, b) => b.savePct - a.savePct || b.saves - a.saves || b.stopPct - a.stopPct || a.name.localeCompare(b.name))
    .slice(0, 40);

  const tabUrl = (t) => `#rankings?tab=${t}&comp=${encodeURIComponent(compFilter)}&min=${minN}`;

  main.innerHTML = `
    <h1>Rankings y comparativa entre ligas</h1>
    <p class="lead">
      ${fmtN(all.length)} penaltis de las cinco grandes ligas. Cada porcentaje lleva su número de tiros y su intervalo de confianza del 95 %.
      Los rankings de jugadores solo incluyen a quienes tienen ficha de persona.
    </p>

    <nav class="tabs" aria-label="Secciones de rankings">
      <a class="tab-btn" ${tab === "comparativa" ? 'aria-current="page"' : ""} href="${tabUrl("comparativa")}">Ligas</a>
      <a class="tab-btn" ${tab === "porteros" ? 'aria-current="page"' : ""} href="${tabUrl("porteros")}">Top porteros (${topKeepers.length})</a>
      <a class="tab-btn" ${tab === "lanzadores" ? 'aria-current="page"' : ""} href="${tabUrl("lanzadores")}">Top lanzadores (${topTakers.length})</a>
    </nav>

    ${tab === "comparativa" ? `
      <section class="card" aria-labelledby="h-five">
        <h2 id="h-five">Las cinco grandes ligas</h2>
        <p class="note">
          Porcentaje de penaltis convertidos, con su intervalo de confianza del 95 %. Solo cuentan las temporadas en que la fuente registra también los fallos;
          las anteriores («Excluidas») inflarían la conversión, aunque sus lanzamientos siguen en el explorador y en las descargas.
        </p>
        ${renderLeagueDotChart(leagueSummary(aggs), { caption: "Conversión de penaltis por liga" })}
        <div class="table-wrap" role="region" aria-label="Tabla de conversión por liga" tabindex="0" style="margin-top:1rem;">
          <table class="stackable">
            <caption class="visually-hidden">Conversión por liga, temporadas fiables</caption>
            <thead><tr><th scope="col">Liga</th><th scope="col">Temporadas fiables</th><th scope="col" class="num">Goles / tiros</th><th scope="col" class="num">Conversión</th><th scope="col" class="num">IC 95 %</th><th scope="col" class="num">Con portero</th><th scope="col">Excluidas</th></tr></thead>
            <tbody>
              ${leagueRows.map(({ c, tot, w, first, last, n, flagged, flaggedRows }) => `
                <tr>
                  <th scope="row"><a href="#explorar?comp=${encodeURIComponent(c)}">${esc(c)}</a></th>
                  <td data-label="Temporadas fiables">${esc(first)}–${esc(last)} <span class="muted">(${n})</span></td>
                  <td class="num" data-label="Goles / tiros">${fmtN(tot.goals)} / ${fmtN(tot.direct_valid)}</td>
                  <td class="num" data-label="Conversión"><strong>${w ? fmtPct(w.pct) : "—"}</strong></td>
                  <td class="num" data-label="IC 95 %">${fmtCi(w)}</td>
                  <td class="num" data-label="Con portero">${fmtN(tot.with_keeper)}</td>
                  <td class="muted" data-label="Excluidas">${flagged ? `${flagged} temporadas (${fmtN(flaggedRows)} tiros)` : "—"}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </section>

      <section class="card" aria-labelledby="h-evo">
        <h2 id="h-evo">LaLiga y Premier League, temporada a temporada</h2>
        <p class="note">
          De 2017/18 a 2024/25 las dos ligas tienen portero identificado en todos los tiros.
          LaLiga ${fmtPct(llW?.pct)} (IC 95 % ${fmtCi(llW)}, ${fmtN(llTot.direct_valid)} tiros) · Premier League ${fmtPct(plW?.pct)} (IC 95 % ${fmtCi(plW)}, ${fmtN(plTot.direct_valid)} tiros).
        </p>
        ${renderSeasonLineChart(compRows.map(({ season, ll, pl }) => ({
          season,
          values: [ll ? Number(ll.conversion_pct) : null, pl ? Number(pl.conversion_pct) : null],
          extra: [ll ? `${ll.goals}/${ll.direct_valid}` : "", pl ? `${pl.goals}/${pl.direct_valid}` : ""],
        })), [{ name: "LaLiga", cls: "s1", shape: "circle" }, { name: "Premier League", cls: "s2", shape: "square" }])}
        <details style="margin-top:0.75rem;">
          <summary class="note">Ver la tabla por temporada (paradas, madera y fuera)</summary>
        <div class="table-wrap" role="region" aria-label="Tabla por temporada" tabindex="0" style="margin-top:0.5rem;">
          <table>
            <thead>
              <tr>
                <th>Temporada</th>        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Temporada</th>
                <th class="num">LaLiga goles / tiros</th>
                <th class="num">LaLiga</th>
                <th>Paradas / madera / fuera</th>
                <th class="num">Premier goles / tiros</th>
                <th class="num">Premier</th>
                <th>Paradas / madera / fuera</th>
              </tr>
            </thead>
            <tbody>
              ${compRows.map(({ season, ll, pl }) => {
                const llSaves = ll ? (ll.saves_confirmed || 0) + (ll.saves_inferred || 0) : 0;
                const plSaves = pl ? (pl.saves_confirmed || 0) + (pl.saves_inferred || 0) : 0;
                return `
                  <tr>
                    <th scope="row">${esc(season)}</th>
                    <td class="num">${ll ? `${ll.goals}/${ll.direct_valid}` : "—"}</td>
                    <td class="num"><strong>${ll ? fmtPct(ll.conversion_pct) : "—"}</strong></td>
                    <td class="num-inline">${ll ? `${llSaves}/${ll.woodwork}/${ll.off_target}${ll.not_scored_unclassified ? ` <span class="muted">(+${ll.not_scored_unclassified} sin clasificar)</span>` : ""}` : "—"}</td>
                    <td class="num">${pl ? `${pl.goals}/${pl.direct_valid}` : "—"}</td>
                    <td class="num"><strong>${pl ? fmtPct(pl.conversion_pct) : "—"}</strong></td>
                    <td class="num-inline">${pl ? `${plSaves}/${pl.woodwork}/${pl.off_target}${pl.not_scored_unclassified ? ` <span class="muted">(+${pl.not_scored_unclassified} sin clasificar)</span>` : ""}` : "—"}</td>
                  </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
        </details>
      </section>
    ` : `
      <section class="card">
        <form id="rank-filters" class="filters-grid">
          <div class="filter-field">
            <label for="rf-comp">Competición</label>
            <select id="rf-comp" name="comp">
              <option value="">Todas las cargadas</option>
              ${comps.map((c) => `<option value="${esc(c)}" ${compFilter === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
            </select>
          </div>
          <div class="filter-field">
            <label for="rf-min">Mínimo de penaltis (n)</label>
            <select id="rf-min" name="min">
              ${[3, 5, 8, 10, 15, 20, 30].map((v) => `<option value="${v}" ${minN === v ? "selected" : ""}>n ≥ ${v}</option>`).join("")}
            </select>
          </div>
          <div class="filter-field" style="display:flex;align-items:flex-end;">
            <button type="submit" class="btn btn-primary">Aplicar</button>
          </div>
        </form>

        ${tab === "porteros" ? `
          <h2>Top porteros por % de paradas confirmadas o inferidas (n ≥ ${minN})</h2>
          <p class="muted" style="font-size:0.86rem;margin-top:0;">
            Se suman paradas confirmadas e inferidas. Con menos de 10 tiros, el orden puede cambiar mucho con un solo resultado.
            Si un portero tiene fallos aún marcados como <code>not_scored_inferred</code> (columna <em>Sin desglose</em>, p. ej. LaLiga 2018–2023), nunca se suman como parada.
          </p>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>#</th><th>Portero</th><th>Tiros (n)</th><th>Paradas</th><th>% Paradas (IC 95 %)</th>
                  <th>% vs Goles+Par.</th><th>Mad/Fue</th><th>Sin desglose</th><th>Ligas</th>
                </tr>
              </thead>
              <tbody>
                ${topKeepers.map((k, idx) => `
                  <tr>
                    <td class="rank-num">${idx + 1}</td>
                    <td><a href="#persona/${encodeURIComponent(k.id)}?rol=keeper">${esc(k.name)}</a></td>
                    <td>${k.n}</td>
                    <td><strong>${k.saves}</strong></td>
                    <td class="num"><strong>${fmtPct(k.wSave.pct)}</strong> <span class="muted">(${fmtCi(k.wSave)})</span></td>
                    <td class="num">${k.wSaveOnTarget ? fmtPct(k.wSaveOnTarget.pct) : "—"}</td>
                    <td class="num-inline">${k.woodwork}/${k.off_target}</td>
                    <td>${k.unclass ? `<span class="badge badge-warn">${k.unclass}</span>` : `<span class="muted">0</span>`}</td>
                    <td class="muted">${esc([...k.comps].sort().join(", "))}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        ` : `
          <h2>Top lanzadores por % de conversión (n ≥ ${minN})</h2>
          <p class="note">Solo cuentan las temporadas en que la fuente registra también los fallos (${underrecorded.size} temporadas antiguas excluidas). Las fichas de Premier League 2002–2017, Bundesliga, Serie A y Ligue 1 se han unido por nombre.</p>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>#</th><th>Lanzador</th><th>Tiros (n)</th><th>Goles</th><th>Fallos</th><th>% Conversión (IC 95 %)</th><th>Ligas</th></tr>
              </thead>
              <tbody>
                ${topTakers.map((t, idx) => `
                  <tr>
                    <td class="rank-num">${idx + 1}</td>
                    <td><a href="#persona/${encodeURIComponent(t.id)}?rol=taker">${esc(t.name)}</a></td>
                    <td>${t.n}</td>
                    <td><strong>${t.goals}</strong></td>
                    <td>${t.misses}</td>
                    <td class="num"><strong>${fmtPct(t.w.pct)}</strong> <span class="muted">(${fmtCi(t.w)})</span></td>
                    <td class="muted">${esc([...t.comps].sort().join(", "))}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        `}
      </section>
    `}
  `;

  bindChartTips(main);
  const rf = document.getElementById("rank-filters");
  if (rf) {
    rf.addEventListener("submit", (e) => {
      e.preventDefault();
      const fd = new FormData(rf);
      location.hash = `#rankings?tab=${encodeURIComponent(tab)}&comp=${encodeURIComponent(fd.get("comp") || "")}&min=${encodeURIComponent(fd.get("min") || minN)}`;
    });
  }
}

async function viewTorneos(params) {
  const main = document.getElementById("main-content");
  if (!state.tournamentPenalties) {
    try {
      state.tournamentPenalties = await fetchJson(`${DATA_ROOT}/tournament_penalties.json`);
    } catch {
      main.innerHTML = `<div class="alert">Colección de penaltis en juego de torneos no disponible en este paquete.</div>`;
      return;
    }
  }
  const data = state.tournamentPenalties;
  const all = data.kicks || [];
  const comp = params.get("comp") || "";
  const phase = params.get("fase") || "";
  const rows = all.filter((k) =>
    (!comp || k.competition === comp) &&
    (!phase || (phase === "grupos" ? k.stage.startsWith("Fase de grupos") : k.stage === "Fase eliminatoria"))
  );
  const goals = rows.filter((k) => k.outcome === "goal").length;
  const saves = rows.filter((k) => k.outcome === "save_confirmed" || k.outcome === "save_inferred").length;
  const wood = rows.filter((k) => k.outcome === "woodwork").length;
  const off = rows.filter((k) => k.outcome === "off_target").length;
  const byEvent = rows.filter((k) => k.keeper_method === "lineup+event").length;
  const w = wilson(goals, rows.length);
  const qs = (c, f) => {
    const p = new URLSearchParams();
    if (c) p.set("comp", c);
    if (f) p.set("fase", f);
    const s = p.toString();
    return `#torneos${s ? "?" + s : ""}`;
  };
  const btn = (href, active, label) => `<a class="btn btn-sm ${active ? "btn-primary" : ""}" href="${href}">${esc(label)}</a>`;

  main.innerHTML = `
    <h1>Penaltis en juego · Euro 2016 y Mundial 2018</h1>
    <p class="lead">
      Colección separada de las tandas: <strong>${data.total_kicks} penaltis · ${data.total_goals} goles</strong> durante el tiempo reglamentario y la prórroga,
      extraídos de Wyscout Open Data (CC BY 4.0). Los goles de cada partido se concilian con el marcador oficial del archivo de partidos.
      Las paradas son <em>inferidas</em> por el evento del portero que sigue al tiro.
    </p>

    <div class="btn-row" style="margin-bottom:0.5rem;">
      ${btn(qs("", phase), !comp, `Todos (${all.length})`)}
      ${(data.competitions || []).map((c) => btn(qs(c, phase), comp === c, `${c} (${all.filter((k) => k.competition === c).length})`)).join("")}
      <a class="btn btn-sm" href="${DATA_ROOT}/tournament_penalties.csv" download style="margin-left:auto;">Descargar CSV (${data.total_kicks} penaltis)</a>
    </div>
    <div class="btn-row" style="margin-bottom:0.85rem;">
      ${btn(qs(comp, ""), !phase, "Todas las fases")}
      ${btn(qs(comp, "grupos"), phase === "grupos", "Fase de grupos")}
      ${btn(qs(comp, "eliminatoria"), phase === "eliminatoria", "Fase eliminatoria")}
      <a class="btn btn-sm" href="#tandas">Ver tandas →</a>
    </div>

    <div class="grid grid-4" style="margin-bottom:1rem;">
      <div class="kpi">
        <div class="kpi-label">Penaltis en selección</div>
        <div class="kpi-value">${rows.length}</div>
        <div class="kpi-sub">${new Set(rows.map((k) => k.match_id)).size} partidos</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Conversión en juego</div>
        <div class="kpi-value">${w ? fmtPct(w.pct) : "—"}</div>
        <div class="kpi-sub">${goals}/${rows.length} · IC 95 % ${w ? `${fmtCi(w)}` : "—"}${rows.length && rows.length < 10 ? " · muestra pequeña" : ""}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Paradas / Madera / Fuera</div>
        <div class="kpi-value">${saves} / ${wood} / ${off}</div>
        <div class="kpi-sub">Sobre ${rows.length - goals} fallos</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Portero confirmado por evento</div>
        <div class="kpi-value">${byEvent}/${rows.length}</div>
        <div class="kpi-sub">Resto: portero activo según alineación</div>
      </div>
    </div>

    ${renderGoalMap(rows, { title: "Zonas reportadas por el proveedor" })}

    <section class="card" style="margin-top:1rem;">
      <h2 style="margin-top:0;">Lanzamientos</h2>
      ${rows.length ? `
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Fecha</th><th>Torneo y fase</th><th>Partido</th><th>Reloj</th><th>Lanzador</th><th>Portero</th><th>Resultado</th><th>Zona</th></tr>
          </thead>
          <tbody>
            ${rows.map((k) => `
              <tr>
                <td>${dateHtml(k.local_date)}</td>
                <td>${esc(k.competition)} <span class="muted">${esc(k.stage)}</span></td>
                <td>${esc(k.match_label)}</td>
                <td>${esc(clockText(k))}</td>
                <td>${esc(k.taker)} <span class="muted">(${esc(k.team)})</span></td>
                <td>${esc(k.keeper)} <span class="muted" title="${esc(k.keeper_method)}">${k.keeper_method === "lineup+event" ? "· evento" : "· alineación"}</span></td>
                <td>${outcomeBadge(k.outcome)}</td>
                <td>${k.provider_side ? `${SIDE_ES[displaySide(k.provider_side, state.perspective)] || k.provider_side}${k.height ? " · " + (HEIGHT_ES[k.height] || k.height) : ""}` : `<span class="muted">—</span>`}</td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>` : `<div class="alert alert-info">Sin penaltis para los filtros actuales.</div>`}
      <p class="muted" style="margin-top:0.5rem;">Fuente: Pappalardo &amp; Massucco (2019), Wyscout Open Data · <a href="https://doi.org/10.6084/m9.figshare.7770599.v1">CC BY 4.0</a>.</p>
    </section>
  `;
  bindPerspectiveButtons();
}

async function viewTandas(params) {
  const main = document.getElementById("main-content");
  if (!state.shootouts) {
    try {
      state.shootouts = await fetchJson(`${DATA_ROOT}/shootouts_all.json`);
    } catch {
      try {
        state.shootouts = await fetchJson(`${DATA_ROOT}/shootouts_wc2018.json`);
      } catch {
        main.innerHTML = `<div class="alert">Colección de tandas no disponible en este paquete.</div>`;
        return;
      }
    }
  }
  const allList = state.shootouts.shootouts || [];
  const compOf = (x) => x.competition || "Mundial 2018";
  const famOf = (x) => compOf(x).replace(/ (Centenario )?\d{4}$/, "").replace(/^UEFA Euro$/, "Eurocopa");
  const famParam = params.get("torneo") || "";
  const compParam = params.get("comp") || "";
  const famList = famParam ? allList.filter((x) => famOf(x) === famParam) : allList;
  const list = compParam ? famList.filter((x) => compOf(x) === compParam) : famList;
  if (!list.length) {
    main.innerHTML = `<div class="alert">No hay tandas para este filtro. <a href="#tandas">Ver todas</a>.</div>`;
    return;
  }
  const selectedId = params.get("id") || list[list.length - 1].shootout_id;
  const s = list.find((x) => x.shootout_id === selectedId) || list[list.length - 1];
  const turnNum = Math.max(1, Math.min(s.kicks.length, Number(params.get("turn") || 1)));
  const kick = s.kicks[turnNum - 1];

  const filteredKicks = list.flatMap((x) => x.kicks || []);
  const totK = filteredKicks.length;
  const totG = filteredKicks.filter((k) => k.outcome === "goal").length;
  const totSaves = filteredKicks.filter((k) => k.outcome === "save_confirmed" || k.outcome === "save_inferred").length;
  const totWood = filteredKicks.filter((k) => k.outcome === "woodwork").length;
  const totOff = filteredKicks.filter((k) => k.outcome === "off_target").length;
  const totUnclass = totK - totG - totSaves - totWood - totOff;
  const firstWins = list.filter((x) => x.winner === x.first_team).length;
  const wConv = wilson(totG, totK);
  const csvPath = String(state.shootouts.collection || "").startsWith("international_tournaments")
    ? `${DATA_ROOT}/shootouts_all.csv`
    : `${DATA_ROOT}/shootouts_wc2018.csv`;
  const qsOf = (fam, comp) => {
    const q = new URLSearchParams();
    if (fam) q.set("torneo", fam);
    if (comp) q.set("comp", comp);
    return q.toString();
  };
  const filterQs = qsOf(famParam, compParam);
  const compQs = filterQs ? `${filterQs}&` : "";
  const families = [...new Set(allList.map(famOf))].sort();
  const editions = [...new Set(famList.map(compOf))];
  const familyStats = families.map((f) => {
    const sh = allList.filter((x) => famOf(x) === f);
    const ks = sh.flatMap((x) => x.kicks || []);
    const g = ks.filter((k) => k.outcome === "goal").length;
    const fw = sh.filter((x) => x.winner === x.first_team).length;
    const years = sh.map((x) => String(x.local_date).slice(0, 4)).sort();
    return { f, n: sh.length, k: ks.length, g, w: wilson(g, ks.length), fw, from: years[0], to: years[years.length - 1] };
  });

  main.innerHTML = `
    <h1>Tandas de penaltis · Grandes torneos (1976–2026)</h1>
    <p class="lead">
      Colección separada verificada turno a turno con la máquina de estados IFAB: <strong>${allList.length} tandas · ${state.shootouts.total_kicks} tiros · ${state.shootouts.total_goals} goles</strong>
      en Mundiales masculinos (1982–2026) y femeninos (1995–2023), Eurocopas (1976–2024) y Copas América (1993–2024).
      Se mantiene siempre separada de los penaltis en tiempo reglamentario.
    </p>

    <section class="card">
      <h2 style="margin-top:0;">Comparativa por torneo</h2>
      <div class="table-wrap" role="region" aria-label="Comparativa por torneo" tabindex="0">
        <table class="stackable">
          <thead><tr><th scope="col">Torneo</th><th scope="col">Periodo</th><th scope="col" class="num">Tandas</th><th scope="col" class="num">Tiros</th><th scope="col" class="num">Conversión</th><th scope="col" class="num">IC 95 %</th><th scope="col" class="num">Gana quien lanza 1º</th></tr></thead>
          <tbody>
            ${familyStats.map((r) => `
              <tr${r.f === famParam ? ' class="row-selected" aria-current="true"' : ""}>
                <th scope="row"><a href="#tandas?${qsOf(r.f, "")}">${esc(r.f)}</a></th>
                <td data-label="Periodo">${esc(r.from)}–${esc(r.to)}</td>
                <td class="num" data-label="Tandas">${r.n}</td>
                <td class="num" data-label="Tiros">${fmtN(r.k)}</td>
                <td class="num" data-label="Conversión"><strong>${r.w ? fmtPct(r.w.pct) : "—"}</strong> <span class="muted">(${r.g}/${r.k})</span></td>
                <td class="num" data-label="IC 95 %">${r.w ? fmtCi(r.w) : "—"}</td>
                <td class="num" data-label="Gana quien lanza 1º">${r.fw}/${r.n} <span class="muted">(${r.n ? Math.round((100 * r.fw) / r.n) : 0} %)</span></td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </section>

    <form id="tandas-form" class="card">
      <div class="filters-grid">
        <div class="filter-field">
          <label for="t-torneo">Torneo</label>
          <select id="t-torneo" name="torneo">
            <option value="">Todos (${allList.length})</option>
            ${families.map((f) => `<option value="${esc(f)}" ${f === famParam ? "selected" : ""}>${esc(f)} (${allList.filter((x) => famOf(x) === f).length})</option>`).join("")}
          </select>
        </div>
        <div class="filter-field">
          <label for="t-comp">Edición</label>
          <select id="t-comp" name="comp">
            <option value="">Todas (${famList.length})</option>
            ${editions.map((c) => `<option value="${esc(c)}" ${c === compParam ? "selected" : ""}>${esc(c)} (${famList.filter((x) => compOf(x) === c).length})</option>`).join("")}
          </select>
        </div>
        <div class="filter-field">
          <label for="t-id">Tanda</label>
          <select id="t-id" name="id">
            ${[...list].reverse().map((item) => `<option value="${esc(item.shootout_id)}" ${item.shootout_id === s.shootout_id ? "selected" : ""}>${esc(item.local_date)} · ${esc(compOf(item))} · ${esc(item.home)}–${esc(item.away)} (${item.final_shootout_score[item.home]}–${item.final_shootout_score[item.away]})</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="btn-row" style="margin-top:0.6rem;">
        <a class="btn btn-sm" href="#tandas">Quitar filtros</a>
        <a class="btn btn-sm" href="${csvPath}" download style="margin-left:auto;">Descargar CSV (${state.shootouts.total_kicks} tiros)</a>
      </div>
    </form>

    <div class="grid grid-4" style="margin-bottom:1rem;">
      <div class="kpi">
        <div class="kpi-label">Tandas en selección</div>
        <div class="kpi-value">${list.length}</div>
        <div class="kpi-sub">${totK} tiros totales</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Conversión en tanda</div>
        <div class="kpi-value">${wConv ? fmtPct(wConv.pct) : "—"}</div>
        <div class="kpi-sub">${totG}/${totK} · IC 95 % ${wConv ? `${fmtCi(wConv)}` : "—"}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Paradas / Madera / Fuera</div>
        <div class="kpi-value">${totSaves} / ${totWood} / ${totOff}</div>
        <div class="kpi-sub">Sobre ${totK - totG} fallos${totUnclass ? ` · ${totUnclass} sin clasificar (la fuente no lo distingue)` : ""}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Gana quien lanza 1º</div>
        <div class="kpi-value">${firstWins}/${list.length}</div>
        <div class="kpi-sub">${list.length ? `${Math.round((100 * firstWins) / list.length)} %` : "—"} en esta muestra</div>
      </div>
    </div>

    <div class="grid grid-2">
      <section class="card">
        <div class="btn-row" style="justify-content:space-between;margin-bottom:0.5rem;">
          <h2 style="margin:0;">Turno ${kick.global_turn} de ${s.kicks.length} · Ronda ${kick.series_round}</h2>
          <div class="btn-row">
            <a class="btn btn-sm" id="tanda-prev" href="#tandas?${compQs}id=${encodeURIComponent(s.shootout_id)}&turn=${Math.max(1, turnNum - 1)}" ${turnNum === 1 ? 'aria-disabled="true"' : ""}>← Anterior</a>
            <a class="btn btn-sm" id="tanda-next" href="#tandas?${compQs}id=${encodeURIComponent(s.shootout_id)}&turn=${Math.min(s.kicks.length, turnNum + 1)}" ${turnNum === s.kicks.length ? 'aria-disabled="true"' : ""}>Siguiente →</a>
          </div>
        </div>
        <p class="muted" style="font-size:0.84rem;margin-top:0;">Atajo de teclado: flechas <strong>←</strong> y <strong>→</strong>. Empieza lanzando: <strong>${esc(s.first_team)}</strong> · Ganador: <strong>${esc(s.winner)}</strong>.</p>
        <table>
          <tbody>
            <tr><th>Torneo y fase</th><td><strong>${esc(s.competition || "Mundial 2018")}</strong> · ${esc(s.stage || "Eliminatoria")} · ${dateHtml(s.local_date)}</td></tr>
            <tr><th>Partido</th><td>${esc(s.match_label)} ${s.reference_url ? `· <a href="${esc(s.reference_url)}" target="_blank" rel="noopener noreferrer">Referencia ↗</a>` : ""}</td></tr>
            <tr><th>Lanzador</th><td><strong>${esc(kick.taker)}</strong> (${esc(kick.team)}, tiro #${kick.team_ordinal} de su equipo)</td></tr>
            <tr><th>Portero</th><td><strong>${esc(kick.keeper || "Desconocido")}</strong> (${esc(kick.defending_team)}) <span class="muted">· ${esc(human(KEEPER_METHOD_ES, kick.keeper_method))}</span></td></tr>
            <tr><th>Marcador tanda</th><td>Antes: <span class="num-inline">${esc(kick.score_before)}</span> → después: <strong class="num-inline">${esc(kick.score_after)}</strong> ${kick.decided_here ? `<span class="badge badge-info">Decide la tanda</span>` : ""}</td></tr>
            <tr><th>Desenlace</th><td>${outcomeBadge(kick.outcome)}${kick.note ? ` · <span class="muted">${esc(kick.note)}</span>` : ""}${kick.foot ? ` · Pie: ${kick.foot === "left" ? "Izquierdo" : "Derecho"}` : ""}</td></tr>
            <tr><th>Zona reportada</th><td>${kick.provider_side ? `${SIDE_ES[displaySide(kick.provider_side, state.perspective)] || kick.provider_side} · Altura: ${HEIGHT_ES[kick.height] || kick.height} · Destino: ${esc(kick.target || "—")}` : `<span class="muted">Sin datos de zona (disponible en Euro 2016 y Mundial 2018 CC BY 4.0)</span>`}</td></tr>
          </tbody>
        </table>
      </section>

      ${renderGoalMap([kick], { title: `Zona del turno ${kick.global_turn} (${kick.taker})` })}
    </div>

    <section class="card">
      <div class="btn-row" style="justify-content:space-between;margin-bottom:0.5rem;">
        <h2 style="margin:0;">Cronología completa · ${esc(s.home)} vs ${esc(s.away)} (${esc(s.competition || "Mundial 2018")})</h2>
        <a class="btn btn-sm" href="${csvPath}" download>Descargar CSV</a>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Turno</th><th>Ronda</th><th>Equipo</th><th>Lanzador</th><th>Portero</th><th>Antes → Después</th><th>Resultado</th><th>Detalle / Zona</th></tr></thead>
          <tbody>
            ${s.kicks.map((k) => `
              <tr style="${k.global_turn === turnNum ? "background:var(--accent-soft);font-weight:600;" : ""}">
                <td><a href="#tandas?${compQs}id=${encodeURIComponent(s.shootout_id)}&turn=${k.global_turn}">#${k.global_turn}</a></td>
                <td>${k.series_round}${k.sudden_death ? " (MS)" : ""}</td>
                <td>${esc(k.team)}</td>
                <td>${esc(k.taker)}</td>
                <td>${esc(k.keeper || "—")}</td>
                <td class="num-inline">${esc(k.score_before)} → ${esc(k.score_after)}</td>
                <td>${outcomeBadge(k.outcome)} ${k.decided_here ? `<span class="badge badge-info">Fin</span>` : ""}</td>
                <td>${k.provider_side ? `${SIDE_ES[displaySide(k.provider_side, state.perspective)] || k.provider_side} · ${HEIGHT_ES[k.height] || k.height}` : (k.note ? `<span class="muted">${esc(k.note)}</span>` : `<span class="muted">—</span>`)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </section>
  `;
  const tf = document.getElementById("tandas-form");
  const go = (q) => { location.hash = `#tandas${q ? "?" + q : ""}`; };
  tf.addEventListener("submit", (e) => e.preventDefault());
  document.getElementById("t-torneo").addEventListener("change", (e) => go(qsOf(e.target.value, "")));
  document.getElementById("t-comp").addEventListener("change", (e) => go(qsOf(famParam, e.target.value)));
  document.getElementById("t-id").addEventListener("change", (e) => go(`${compQs}id=${encodeURIComponent(e.target.value)}&turn=1`));
  bindPerspectiveButtons();
}

function viewDatos() {
  const m = state.manifest;
  const main = document.getElementById("main-content");
  main.innerHTML = `
    <h1>Datos abiertos, cobertura y metodología</h1>
    <p class="lead">
      Versión <span class="mono">${esc(m.version)}</span> · Modo <strong>${esc(m.mode)}</strong> · Presupuesto <strong>0 €</strong>.
      Todas las descargas corresponden exactamente al mismo corte que muestran las pantallas.
    </p>

    <section class="card">
      <h2>Descargas directas sin registro</h2>
      <div class="btn-row">
        <a class="btn btn-primary" href="${DATA_ROOT}/attempts.csv" download>attempts.csv (${m.records_exported} filas)</a>
        <a class="btn" href="${DATA_ROOT}/coverage.csv" download>coverage.csv</a>
        <a class="btn" href="${DATA_ROOT}/data_dictionary.csv" download>data_dictionary.csv</a>
        <a class="btn" href="${DATA_ROOT}/manifest.json" download>manifest.json (SHA-256)</a>
        <a class="btn" href="${DATA_ROOT}/CREDITS_AND_LICENSES.md" download>CREDITS_AND_LICENSES.md</a>
      </div>
    </section>

    <section class="card">
      <h2>Definiciones estadísticas</h2>
      <ul>
        <li><strong>Conversión registrada:</strong> goles directos válidos / tiros directos válidos con desenlace conocido. Excluye pases indirectos y desconocidos.</li>
        <li><strong>Paradas por intento:</strong> paradas acreditadas / tiros directos válidos con portero y resultado clasificable (incluye madera y fuera). Nunca se calcula como <code>100% − conversión</code>.</li>
        <li><strong>Paradas entre goles y paradas:</strong> paradas / (goles + paradas).</li>
        <li><strong>Incertidumbre:</strong> se acompaña del intervalo de Wilson al 95 % y advertencia cuando <code>n &lt; 10</code>.</li>
        <li><strong>Perspectiva:</strong> las zonas 2017/18 proceden de Wyscout y conservan etiqueta de proveedor hasta completar la validación visual asimétrica.</li>
      </ul>
    </section>

    <section class="card">
      <h2>Cobertura por competición y temporada</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Competición</th><th>Temporada</th><th>Partidos</th><th>Con eventos</th>
              <th>Marcador completo</th><th>Penaltis</th><th>Goles (incl. inf.)</th><th>Con portero</th><th>Con zona</th>
            </tr>
          </thead>
          <tbody>
            ${state.coverage.map((c) => `
              <tr>
                <td>${esc(c.competition)}</td>
                <td><a href="#explorar?comp=${encodeURIComponent(c.competition)}&season=${encodeURIComponent(c.season)}">${esc(c.season)}</a></td>
                <td>${c.matches_total}</td>
                <td>${c.matches_with_events}${c.matches_with_events < c.matches_total ? ` <span class="badge badge-warn">Parcial</span>` : ""}</td>
                <td>${c.matches_score_complete}</td>
                <td>${c.attempts}</td>
                <td>${c.goals_including_inferred}${c.attempts > 0 && c.goals_including_inferred === c.attempts && c.season === "2003/04" ? ` <span class="badge badge-warn">Solo goles</span>` : ""}</td>
                <td>${c.with_keeper}</td>
                <td>${c.with_zone}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </section>
  `;
}

function bindPerspectiveButtons() {
  document.querySelectorAll("[data-toggle-perspective]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = btn.dataset.togglePerspective;
      if (next !== state.perspective) {
        state.perspective = next;
        router();
      }
    });
  });
}

let lastRoute = null;
async function router() {
  const { route, arg, params } = parseHash();
  const navRoute = { persona: "explorar", partido: "explorar", intento: "explorar", metodologia: "datos" }[route] || route;
  document.querySelectorAll(".main-nav a").forEach((a) => {
    if (a.dataset.nav === navRoute) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  try {
    if (route === "explorar") await viewExplorar(params);
    else if (route === "rankings") await viewRankings(params);
    else if (route === "tandas") await viewTandas(params);
    else if (route === "torneos") await viewTorneos(params);
    else if (route === "persona") await viewPersona(arg, params);
    else if (route === "duelo") await viewDuelo(params);
    else if (route === "partido") await viewPartido(arg);
    else if (route === "intento") await viewIntento(arg);
    else if (route === "datos" || route === "metodologia") viewDatos();
    else await viewInicio();
    afterRender(route);
  } catch (err) {
    document.getElementById("main-content").innerHTML = `
      <div class="alert">
        <strong>Error al cargar la vista:</strong> ${esc(err.message)}
        <div style="margin-top:0.5rem;"><a class="btn btn-sm" href="#inicio">Volver al inicio</a></div>
      </div>
    `;
  }
}

function afterRender(route) {
  const main = document.getElementById("main-content");
  const h1 = main.querySelector("h1");
  const heading = h1 ? h1.textContent.trim().replace(/\s+/g, " ") : "Open Penalty";
  document.title = route === "inicio" || !h1 ? "Open Penalty · Archivo abierto de penaltis de fútbol" : `${heading} · Open Penalty`;
  const routeChanged = lastRoute !== null && lastRoute !== location.hash.split("?")[0];
  if (lastRoute !== null) {
    document.getElementById("route-announcer").textContent = heading;
    if (routeChanged) {
      window.scrollTo(0, 0);
      if (h1) { h1.setAttribute("tabindex", "-1"); h1.focus({ preventScroll: true }); }
    }
  }
  lastRoute = location.hash.split("?")[0];
}

function setupThemeToggle() {
  const btn = document.getElementById("theme-toggle");
  if (!btn) return;
  const effective = () => document.documentElement.dataset.theme
    || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const sync = () => {
    const dark = effective() === "dark";
    btn.setAttribute("aria-label", dark ? "Cambiar a modo claro" : "Cambiar a modo oscuro");
    btn.setAttribute("aria-pressed", String(dark));
    document.getElementById("theme-icon").textContent = dark ? "☀" : "☾";
  };
  btn.addEventListener("click", () => {
    const next = effective() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("op-theme", next); } catch (e) { /* private mode */ }
    sync();
  });
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", sync);
  sync();
}

async function boot() {
  setupThemeToggle();
  try {
    const [manifest, people, coverage] = await Promise.all([
      fetchJson(`${DATA_ROOT}/manifest.json`),
      fetchJson(`${DATA_ROOT}/people_index.json`),
      fetchJson(`${DATA_ROOT}/coverage.json`),
    ]);
    state.manifest = manifest;
    state.people = people;
    state.coverage = coverage;

    const banner = document.getElementById("mode-banner");
    if (manifest.mode === "demo-local") {
      banner.textContent = `Demo local · Corte ${manifest.version} · Incluye fuentes de trabajo pendientes de autorización para redistribución masiva (usar dist/public-v1/ para difusión pública).`;
    } else {
      banner.classList.add("public-mode");
      banner.textContent = `Datos abiertos y descargables · ${fmtN(manifest.records_exported)} penaltis de liga · versión ${manifest.version}`;
    }
    document.getElementById("footer-version").textContent = `Versión ${manifest.version}`;

    window.addEventListener("hashchange", router);
    window.addEventListener("keydown", (e) => {
      if (parseHash().route !== "tandas") return;
      if (e.target && ["INPUT", "SELECT", "TEXTAREA"].includes(e.target.tagName)) return;
      if (e.key === "ArrowLeft") document.getElementById("tanda-prev")?.click();
      if (e.key === "ArrowRight") document.getElementById("tanda-next")?.click();
    });
    await router();
  } catch (err) {
    document.getElementById("main-content").innerHTML = `
      <div class="alert">
        <strong>No se pudo cargar el paquete estático (${esc(DATA_ROOT)}):</strong> ${esc(err.message)}.
        Asegúrate de servir la carpeta <code>web/</code> por HTTP local (<code>python3 -m http.server -d web 8080</code>) y de haber ejecutado <code>python3 -m pipeline.export_static --mode demo-local</code>.
      </div>
    `;
  }
}

boot();
