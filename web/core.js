// Shared by every view: state, labels, formats, statistics, downloads, data loading and addresses.

export const DATA_ROOT = window.OPEN_PENALTY_DATA_ROOT || "./data/demo";
export const state = {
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
export const SIDE_ES = { left: "Izquierda", center: "Centro", right: "Derecha" };
export const HEIGHT_ES = { high: "Alta", center: "Media", low: "Baja" };
export const TARGET_ES = { goal: "a puerta", post: "al palo", out: "fuera" };
export const EVIDENCE_METHOD_ES = {
  wyscout: "Dato de Wyscout", goal_log: "Nombre según el registro de goles", provider_tag: "Etiqueta del proveedor",
  match_commentary: "Narración minuto a minuto del partido", manual_video: "Anotado a mano viendo el vídeo", match_report: "Leído en una crónica del partido",
  event_list: "Lista de incidencias del partido", shot_coordinates: "Punto de la portería medido en metros", "11footy_fixture": "Fecha, equipos y marcador del partido",
  shortName: "Nombre corto del proveedor", record_name: "Nombre de la ficha en Open Penalty", name: "Nombre del proveedor",
  goals_csv_fullname: "Nombre completo según la lista de goleadores de la misma fuente",
  goals_csv_club_season: "Único goleador de ese club y temporada con ese apellido e inicial",
  schoch_fullname: "Nombre completo tal como lo da la fuente",
  schoch_name_league: "Mismo nombre abreviado en la misma liga",
  schoch_name_only: "Solo el nombre abreviado de la fuente",
  schoch_name: "Nombre abreviado de la fuente",
  ambiguous_name: "Nombre compartido por varios jugadores: sin ficha de persona",
  schoch_fixture: "Fecha, equipos y marcador del partido",
  commentary_club_season: "Nombre en la narración: único lanzador de ese club y esa época que se llama así",
  commentary_full_name: "Nombre en la narración: única ficha con ese nombre completo",
  commentary_confirmed: "Nombre en la narración: ficha elegida a mano, con el motivo anotado",
  commentary_new_record: "Nombre tal como lo da la narración",
  "11footy_same_id": "Identificador de 11footy: el mismo que en los demás penaltis de esta ficha",
  "11footy_club_season": "Nombre en 11footy: único lanzador de ese club y esa época que se llama así",
  "11footy_full_name": "Nombre en 11footy: única ficha con ese nombre completo",
  "11footy_confirmed": "Nombre en 11footy: ficha elegida a mano, con el motivo anotado",
  "11footy_new_record": "Nombre tal como lo da 11footy",
  correction: "Lanzador corregido con una fuente enlazada",
  confirmation: "Lanzador confirmado con una fuente enlazada",
  club_season: "Nombre, club y temporada",
  bdfutbol_squad: "Plantilla del club en BDFutbol",
  disputed: "En disputa: sin ficha de persona",
};
export const NAME_BASED_IDENTITY = new Set(["goals_csv_fullname", "goals_csv_club_season", "schoch_fullname", "schoch_name_league", "schoch_name_only",
  "commentary_club_season", "commentary_full_name", "commentary_confirmed", "commentary_new_record",
  "11footy_same_id", "11footy_club_season", "11footy_full_name", "11footy_confirmed", "11footy_new_record"]);
export const OUTCOME_LABELS = {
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
export const GITHUB_REPO = "https://github.com/Xatpy/open-penalty";
const FORMULA_PREFIXES = ["=", "+", "-", "@", "\t", "\r"];

export function esc(val) {
  return String(val ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function normText(s) {
  return String(s ?? "")
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replaceAll("-", " ")
    .replace(/\s+/g, " ")
    .trim();
}

const BADGE_ICON = { "badge-goal": "✓", "badge-miss": "✕", "badge-warn": "?", "badge-info": "•", "badge-neutral": "•" };

export function outcomeBadge(outcome) {
  const [label, cls] = OUTCOME_LABELS[outcome] || [outcome || "—", "badge-neutral"];
  const m = /^(.*?) \((inferid[oa]|confirmad[oa])\)$/.exec(label);
  const main = m ? m[1] : label;
  const qual = m ? ` <small>${esc(m[2])}</small>` : "";
  const title = m && m[2].startsWith("inferid") ? ' title="Deducido del marcador, no observado directamente"' : "";
  return `<span class="badge ${cls}"${title}><span class="ico" aria-hidden="true">${BADGE_ICON[cls] || "•"}</span>${esc(main)}${qual}</span>`;
}

// ---------- Spanish formatting ----------
const NF = new Intl.NumberFormat("es-ES");
export function fmtN(n) {
  return n === null || n === undefined || n === "" ? "—" : NF.format(Number(n));
}
export function fmtPct(p, digits = 1) {
  if (p === null || p === undefined || p === "" || Number.isNaN(Number(p))) return "—";
  return `${Number(p).toLocaleString("es-ES", { minimumFractionDigits: digits, maximumFractionDigits: digits })}\u00a0%`; // no line break before the sign
}
export function fmtCi(w) {
  return w ? `${Number(w.low).toLocaleString("es-ES", { minimumFractionDigits: 1 })}–${fmtPct(w.high)}` : "—";
}
const MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"];
export function fmtDate(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
  return m ? `${Number(m[3])} ${MONTHS_ES[Number(m[2]) - 1]} ${m[1]}` : (iso || "—");
}
export function dateHtml(iso) {
  return iso ? `<time datetime="${esc(iso)}">${esc(fmtDate(iso))}</time>` : "—";
}
const PERIOD_ES = { "1H": "1.ª parte", "2H": "2.ª parte", ET1: "prórroga", ET2: "prórroga", P: "tanda", HT: "descanso" };
export function clockText(r) {
  const c = String(r.clock || "").replace("'", "′");
  return PERIOD_ES[r.period] ? `${c} (${PERIOD_ES[r.period]})` : c;
}
export const OUTCOME_METHOD_ES = {
  paired: "Evento registrado por Wyscout",
  score_event: "Deducido: el marcador cambia con el penalti",
  score_balance: "Deducido: el marcador final no lo incluye",
  goals_csv: "Deducido: aparece en el registro de goles",
  documented_outcome: "Documentado con referencia",
  match_commentary: "Según la narración minuto a minuto del partido",
  commentary_only: "Penalti que solo consta en la narración o el registro minuto a minuto del partido",
  shot_coordinates: "Según el registro de coordenadas del tiro",
  event_list: "Según la lista de incidencias del partido de 11footy",
  event_list_only: "Penalti que solo consta en la lista de incidencias del partido de 11footy",
  pass: "Pase indirecto",
  unknown: "Sin evidencia suficiente",
};
export const KEEPER_METHOD_ES = {
  "lineup+event": "Alineación y evento del partido",
  lineup: "Alineación del partido",
  "emergency+event": "Jugador de campo en portería (evento)",
  "documented_starter+schoch_subs": "Titular documentado, sin cambio de portero antes del tiro",
  "documented_sub+schoch_subs": "Suplente documentado que ya había entrado",
  "lineup+schoch_subs": "Titular según la alineación publicada, sin cambio de portero antes del tiro",
  "lineup_sub+schoch_subs": "Suplente de la alineación publicada que ya había entrado",
  documented_report: "Portero según la crónica o ficha del partido",
  "emergency+documented": "Jugador de campo en portería (crónica del partido)",
  documented_lineup: "Según la alineación del partido", documented_list: "Lista documentada de la tanda",
  unknown: "Sin portero identificado",
};
export const FIELD_ES = { fixture: "Partido", outcome: "Resultado", taker: "Lanzador", keeper: "Portero", ball_zone: "Zona del balón", keeper_direction: "Movimiento del portero", names: "Nombres", review: "Revisión" };
export function human(map, code) {
  return map[code] || code || "—";
}

// ---------- Charts (accessible SVG: focusable marks, tooltip, table view elsewhere) ----------
export function svgEsc(v) {
  return esc(v);
}

export function wilson(k, n) {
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

export function isDirectValid(r) {
  return r.is_valid !== 0 && r.is_valid !== false && r.outcome !== "pass" && r.execution_type !== "indirect_pass";
}

// Whether the shot counts in a cell of the goal: not the ones that hit the frame or went wide, whichever source says so.
export function onTarget(r) {
  return isDirectValid(r) && r.target !== "post" && r.target !== "out" && r.outcome !== "woodwork" && r.outcome !== "off_target";
}

export function displaySide(rawSide, perspective) {
  if (!rawSide || !SIDE_FLIP[rawSide]) return null;
  return perspective === "keeper" ? SIDE_FLIP[rawSide] : rawSide;
}

export function summarize(rows) {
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
    unclassified: known.length - goals - saves - woodwork - offTarget,
    saveVsGoal: wilson(saves, goals + saves),
  };
}

function sanitizeCsvCell(v) {
  if (v === null || v === undefined) return "";
  const s = String(v);
  const safe = FORMULA_PREFIXES.includes(s[0]) ? "'" + s : s;
  return /[",\n\r]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}

export function downloadFilteredCsv(rows, filename) {
  const cols = [
    "event_key", "competition", "season", "local_date", "home", "away", "team",
    "defending_team", "period", "clock", "taker_person_id", "taker",
    "keeper_person_id", "keeper", "keeper_method", "foot", "provider_side",
    "height", "target", "keeper_direction", "outcome", "outcome_method",
    "fixture_id", "taker_identity_basis", "misses_underrecorded",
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

export async function fetchJson(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`Error ${res.status} al cargar ${path}`);
  return res.json();
}

// Photo credits are only needed on the pages that show a face: loaded once, and never fatal.
let photosRequest = null;
export function loadPhotos() {
  photosRequest ||= fetchOptional(`${DATA_ROOT}/people_photos.json`).then((p) => p || {});
  return photosRequest;
}

export async function fetchOptional(path) {
  try {
    return await fetchJson(path);
  } catch {
    return null;
  }
}

// A slow view must not paint over the page the reader has opened meanwhile.
export class StaleView extends Error {}
let renderId = 0;
export function startRender() {
  return ++renderId;
}
export function isCurrent(id) {
  return id === renderId;
}
export async function whileCurrent(promise) {
  const id = renderId;
  const value = await promise;
  if (!isCurrent(id)) throw new StaleView();
  return value;
}

export function renderNotFound(title, detail) {
  document.getElementById("main-content").innerHTML = `
    <h1>${esc(title)}</h1>
    <div class="alert">${detail}
      <div class="btn-row" style="margin-top:0.6rem;"><a class="btn btn-sm" href="#inicio">Volver al inicio</a> <a class="btn btn-sm" href="#explorar">Abrir el explorador</a></div>
    </div>`;
}

export async function loadEdition(edKey) {
  if (state.editionCache.has(edKey)) return state.editionCache.get(edKey);
  const info = state.manifest.editions[edKey];
  if (!info) return [];
  const data = await fetchJson(`${DATA_ROOT}/${info.path}`);
  state.editionCache.set(edKey, data);
  return data;
}

export async function loadEditions(edKeys) {
  const unique = [...new Set(edKeys)];
  const chunks = await Promise.all(unique.map(loadEdition));
  return chunks.flat();
}

export async function loadAllRecords() {
  if (state.allLoaded) return state.allLoaded;
  const all = await loadEditions(Object.keys(state.manifest.editions));
  all.sort((a, b) =>
    (a.local_date || "").localeCompare(b.local_date || "") ||
    (a.event_key || "").localeCompare(b.event_key || "")
  );
  state.allLoaded = all;
  return all;
}

const LEAGUE_OF_KEY = { es: "LaLiga", en: "Premier League", de: "Bundesliga", it: "Serie A", fr: "Ligue 1" };

function editionsWhere(test) {
  return Object.entries(state.manifest.editions).filter(([, e]) => test(e)).map(([key]) => key);
}

// The key says which season file holds the shot; an unknown kind of key means looking in all of them.
export function editionsOfEvent(eventKey) {
  const [prefix, season] = eventKey.split(":");
  if (prefix === "wy") return editionsWhere((e) => e.season === "2017/18");
  if (LEAGUE_OF_KEY[prefix]) return editionsWhere((e) => e.competition === LEAGUE_OF_KEY[prefix] && e.season === season);
  return Object.keys(state.manifest.editions);
}

export function matchHref(r) {
  const [edition] = editionsWhere((e) => e.competition === r.competition && e.season === r.season);
  return `#partido/${encodeURIComponent(r.fixture_id)}${edition ? `?ed=${edition}` : ""}`;
}

function decodeSegment(s) {
  try {
    return decodeURIComponent(s);
  } catch {
    return s; // malformed escape ("%"): keep it as typed so the view can say it does not exist
  }
}

export function parseHash() {
  const raw = (location.hash || "#inicio").slice(1);
  const [pathPart, queryPart] = raw.split("?");
  const segments = pathPart.split("/").map(decodeSegment).filter(Boolean);
  const params = new URLSearchParams(queryPart || "");
  return { route: segments[0] || "inicio", arg: segments.slice(1).join("/"), params };
}
