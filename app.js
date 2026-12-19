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

function outcomeBadge(outcome) {
  const [label, cls] = OUTCOME_LABELS[outcome] || [outcome || "—", "badge-neutral"];
  return `<span class="badge ${cls}">${esc(label)}</span>`;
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
      const pct = c.total ? `${Math.round((100 * c.goals) / c.total)}% gol` : "0 tiros";
      const activeCls = cellFilter === key ? "active-cell" : "";
      return `
        <button type="button" class="goal-cell ${activeCls}" data-goal-cell="${key}"
                style="background: rgba(20, 90, 58, ${alpha});"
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
          <small class="muted">Cobertura con zona: <strong>${withZone.length}/${valid.length}</strong> tiros directos válidos · Perspectiva visual: <strong>${perspLabel}</strong> (etiquetas del proveedor pendientes de validación geométrica independiente).</small>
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
          <summary class="muted" style="cursor:pointer;font-size:0.86rem;">Ver alternativa tabular accesible (3×3 y totales por lado)</summary>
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

function renderAttemptsTable(rows, limit = 100) {
  if (!rows.length) {
    return `<div class="alert alert-info">Sin coincidencias para los filtros actuales.</div>`;
  }
  const shown = rows.slice(0, limit);
  return `
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Fecha</th><th>Competición</th><th>Partido</th><th>Reloj</th>
            <th>Lanzador</th><th>Portero</th><th>Resultado</th><th>Zona</th><th>Evidencia</th>
          </tr>
        </thead>
        <tbody>
          ${shown.map((r) => `
            <tr>
              <td class="mono">${esc(r.local_date)}</td>
              <td>${esc(r.competition)} <span class="muted">${esc(r.season)}</span></td>
              <td><a href="#partido/${encodeURIComponent(r.fixture_id)}">${esc(r.home)} ${r.home_goals}–${r.away_goals} ${esc(r.away)}</a></td>
              <td class="mono">${esc(r.period)} ${esc(r.clock)}</td>
              <td>${r.taker_person_id ? `<a href="#persona/${encodeURIComponent(r.taker_person_id)}">${esc(r.taker)}</a>` : esc(r.taker)} <span class="muted">(${esc(r.team)})</span></td>
              <td>${r.keeper_person_id ? `<a href="#persona/${encodeURIComponent(r.keeper_person_id)}">${esc(r.keeper)}</a>` : `<span class="muted">Pendiente</span>`}</td>
              <td>${outcomeBadge(r.outcome)}</td>
              <td>${r.provider_side ? `${SIDE_ES[displaySide(r.provider_side, state.perspective)] || r.provider_side}${r.height ? " · " + (HEIGHT_ES[r.height] || r.height) : ""}` : `<span class="muted">—</span>`}</td>
              <td><a href="#intento/${encodeURIComponent(r.event_key)}">Ficha</a></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
    ${rows.length > limit ? `<p class="muted" style="margin-top:0.5rem;">Mostrando los primeros ${limit} de ${rows.length} lanzamientos. La descarga CSV incluye los ${rows.length} registros completos.</p>` : ""}
  `;
}

async function viewInicio() {
  const m = state.manifest;
  const ov = m.overall_metrics;
  const isPublic = m.mode === "public-release";
  const main = document.getElementById("main-content");
  const leadScope = "Archivo público: <strong>10.600 penaltis de liga</strong> de las cinco grandes ligas (LaLiga 2000/01–2024/25, Premier League 2002/03–2024/25, Bundesliga y Serie A 2003/04–2024/25, Ligue 1 2004/05–2024/25), <strong>108 tandas (1.054 tiros)</strong> de Mundiales masculinos y femeninos, Eurocopas y Copas América (1976–2026) y <strong>41 penaltis en juego</strong> de la Euro 2016 y el Mundial 2018.";
  const keeperSub = "5 ligas 2017/18 y LaLiga y Premier 2018/19–2024/25 al 100 %";
  const featuredCard = `
      <section class="card">
        <h2>Demostración destacada · LaLiga 2018/19 (100 % porteros)</h2>
        <p>Sigue los dos penaltis del <strong>Girona 1–4 Real Madrid (26/08/2018)</strong> desde el partido hasta la ficha de cada lanzador y del portero <strong>Yassine Bounou</strong>, con evidencia documental y continuidad de sustituciones:</p>
        <div class="btn-row">
          <a class="btn btn-primary" href="#intento/es%3A2018%2F19%3A362%3A2">Penalti 1 · Ramos (39')</a>
          <a class="btn btn-primary" href="#intento/es%3A2018%2F19%3A362%3A3">Penalti 2 · Benzema (52')</a>
          <a class="btn" href="#persona/OP00517">Ficha Yassine Bounou</a>
          <a class="btn" href="#intento/wy%3A247586643">Parada Pacheco (71')</a>
          <a class="btn" href="#intento/wy%3A178487325">Portero emergencia (82')</a>
        </div>
      </section>
      <section class="card">
        <h2>Accesos rápidos verificables</h2>
        <div class="btn-row">
          <a class="btn btn-primary" href="#tandas">108 tandas (1976–2026)</a>
          <a class="btn btn-primary" href="#rankings">LaLiga vs Premier</a>
          <a class="btn" href="#explorar?comp=LaLiga&season=2024%2F25">LaLiga 2024/25 (130/130)</a>
          <a class="btn" href="#explorar?comp=Premier+League&season=2024%2F25">Premier 2024/25 (83/83)</a>
          <a class="btn" href="#explorar?comp=Serie+A&season=2019%2F20">Serie A 2019/20 (187, récord)</a>
          <a class="btn" href="#explorar?comp=Bundesliga&season=2024%2F25">Bundesliga 2024/25</a>
          <a class="btn" href="#explorar?comp=Ligue+1&season=2024%2F25">Ligue 1 2024/25</a>
          <a class="btn" href="#persona/OP00129">Lionel Messi (OP00129)</a>
          <a class="btn" href="#persona/OP00175">Cristiano Ronaldo (LaLiga + Premier)</a>
          <a class="btn" href="#persona/wy%3Aplayer%3A120353">Mohamed Salah</a>
          <a class="btn" href="#persona/OP00425">Marko Dmitrović (lanzador y portero)</a>
          <a class="btn" href="#duelo">Comparar cara a cara</a>
        </div>
      </section>`;
  const covNote = isPublic
    ? `<strong>Nota de cobertura y licencia:</strong> 2017/18 procede de Wyscout Open Data (<strong>CC BY 4.0</strong>); el histórico de las cinco ligas se basa en football-data de David Schoch (<strong>ODC-By 1.0</strong>); en LaLiga y Premier 2018/19–2024/25 Open Penalty añade porteros y desenlaces documentados y enlazados. En Premier League antes de 2018/19, Bundesliga, Serie A y Ligue 1 (salvo 2017/18) el lanzador lleva el nombre de la fuente, sin ficha de persona ni portero. El archivo español es parcial en 2000/01–2002/03 y sesgado hacia goles en 2003/04; las temporadas de las otras ligas sin incidencias en la fuente se han excluido. Los resultados «inferidos» se deducen del marcador. Consulta atribución, hashes SHA-256 y descargas en <a href="#datos">Datos y metodología</a>.`
    : `<strong>Nota de cobertura:</strong> El archivo histórico español es parcial en 2000/01–2002/03 (837 partidos sin incidencias) y sesgado hacia goles en 2003/04. Consulta siempre los denominadores y la cobertura antes de comparar épocas en <a href="#datos">Datos y metodología</a>.`;

  main.innerHTML = `
    <h1>Archivo abierto y verificable de penaltis de fútbol</h1>
    <p class="lead">
      Consulta tendencias, inspecciona cada lanzamiento individual y rastrea la fuente exacta detrás de cada cifra.
      ${leadScope}
    </p>

    <section class="card">
      <h2 style="margin-bottom:0.35rem;">Buscar lanzador, portero o club</h2>
      <p class="muted" style="margin:0 0 0.5rem;font-size:0.88rem;">Búsqueda sin tildes con desambiguación explícita de homónimos (prueba «Suarez», «Messi», «Oblak», «Pacheco» o «Ramos»).</p>
      <div class="search-wrap">
        <label for="global-search" class="skip-link">Buscar persona</label>
        <input id="global-search" class="search-input" type="text" placeholder="Escribe un nombre (p. ej. Messi, Oblak, Sergio Ramos, Pacheco)…">
        <div id="global-search-results" class="search-results" aria-live="polite"></div>
      </div>
    </section>

    <div class="grid grid-4" style="margin-bottom:1.1rem;">
      <div class="kpi">
        <div class="kpi-label">Registros únicos</div>
        <div class="kpi-value">${m.records_exported.toLocaleString("es-ES")}</div>
        <div class="kpi-sub">${m.editions_count} ediciones cargadas</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Personas indexadas</div>
        <div class="kpi-value">${m.people_count.toLocaleString("es-ES")}</div>
        <div class="kpi-sub">Lanzadores y porteros compartidos</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Con portero identificado</div>
        <div class="kpi-value">${ov.coverage.keeper_identified.known}/${ov.coverage.keeper_identified.eligible}</div>
        <div class="kpi-sub">${keeperSub}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Movimiento de portero</div>
        <div class="kpi-value">0/${ov.coverage.keeper_direction.eligible}</div>
        <div class="kpi-sub">Pendiente de evidencia audiovisual (E7)</div>
      </div>
    </div>

    <div class="grid grid-2">
      ${featuredCard}
    </div>

    <div class="alert">
      ${covNote}
    </div>
  `;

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
      box.innerHTML = `<div class="muted" style="padding:0.4rem;">Sin coincidencias para «${esc(input.value)}».</div>`;
      return;
    }
    box.innerHTML = hits.map((p) => `
      <a class="search-hit" href="#persona/${encodeURIComponent(p.person_id)}">
        <div>
          <strong>${esc(p.name)}</strong> <span class="mono muted">${esc(p.person_id)}</span>
          <div class="muted" style="font-size:0.82rem;">${esc(p.clubs.slice(0, 4).join(", "))}${p.clubs.length > 4 ? "…" : ""} · ${esc(p.seasons[0])}–${esc(p.seasons[p.seasons.length - 1])}</div>
        </div>
        <div class="btn-row">
          ${p.taker_records ? `<span class="badge badge-goal">Lanzador: ${p.taker_records}</span>` : ""}
          ${p.keeper_records ? `<span class="badge badge-info">Portero: ${p.keeper_records}</span>` : ""}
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
    <form id="explorer-form" class="card">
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
          <label for="f-outcome">Desenlace</label>
          <select id="f-outcome" name="outcome">
            <option value="">Todos</option>
            ${Object.entries(OUTCOME_LABELS).map(([k, [lbl]]) => `<option value="${k}" ${k === outcome ? "selected" : ""}>${esc(lbl)}</option>`).join("")}
          </select>
        </div>
        <div class="filter-field">
          <label for="f-q">Texto libre</label>
          <input id="f-q" name="q" type="text" value="${esc(q)}" placeholder="Jugador, portero, club o ID…">
        </div>
      </div>
      <div class="btn-row">
        <label style="font-size:0.88rem;"><input type="checkbox" name="only_zone" value="1" ${onlyZone ? "checked" : ""}> Solo con zona</label>
        <label style="font-size:0.88rem;"><input type="checkbox" name="only_keeper" value="1" ${onlyKeeper ? "checked" : ""}> Solo con portero</label>
        <button type="submit" class="btn btn-primary btn-sm">Aplicar filtros</button>
        <a class="btn btn-sm" href="#explorar">Limpiar</a>
        ${cell ? `<button type="button" class="btn btn-sm" id="clear-cell">Quitar celda (${esc(cell)})</button>` : ""}
        <button type="button" class="btn btn-sm" id="btn-download-csv">Descargar CSV (${filtered.length})</button>
      </div>
    </form>

    <div class="grid grid-4" style="margin-bottom:1rem;">
      <div class="kpi"><div class="kpi-label">Registros filtrados</div><div class="kpi-value">${stats.physical}</div><div class="kpi-sub">${stats.valid} directos válidos · ${stats.passes} pase(s)</div></div>
      <div class="kpi"><div class="kpi-label">Conversión registrada</div><div class="kpi-value">${stats.conv ? stats.conv.pct + "%" : "Sin datos"}</div><div class="kpi-sub">${stats.goals}/${stats.known} conocidos ${stats.conv ? `(IC95 ${stats.conv.low}–${stats.conv.high}%)` : ""}</div></div>
      <div class="kpi"><div class="kpi-label">Con portero</div><div class="kpi-value">${stats.withKeeper}/${stats.valid}</div><div class="kpi-sub">Paradas: ${stats.savesConfirmed} conf. · ${stats.savesInferred} inf.</div></div>
      <div class="kpi"><div class="kpi-label">Desconocidos</div><div class="kpi-value">${stats.unknown}</div><div class="kpi-sub">Excluidos del denominador</div></div>
    </div>

    ${(() => {
      const flagged = (state.manifest.historical_aggregates || [])
        .filter((a) => a.misses_underrecorded && (!comp || a.competition === comp) && (!season || a.season === season));
      if (!flagged.length) return "";
      const label = season && comp ? `${esc(comp)} ${esc(season)}` : `${flagged.length} temporada(s) de la selección`;
      return `<div class="alert alert-info"><strong>Fallos infrarregistrados:</strong> en ${label} la fuente apenas anota penaltis fallados. Los lanzamientos son reales, pero la conversión aparece inflada y no es comparable con otras temporadas.</div>`;
    })()}

    ${renderGoalMap(filtered, { cellFilter: cell })}

    <section class="card">
      <h2>Lanzamientos (${filtered.length})</h2>
      ${renderAttemptsTable(filtered, 120)}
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
    <div style="margin-bottom:0.6rem;"><a href="#inicio">← Inicio</a> · <a href="#explorar">Explorar</a></div>
    <h1>${esc(person.name)} <span class="mono muted" style="font-size:1rem;">${esc(person.person_id)}</span></h1>
    <p class="lead">
      Equipos registrados: <strong>${esc(person.clubs.join(", "))}</strong> ·
      Temporadas con registro: <strong>${esc(person.seasons[0])}–${esc(person.seasons[person.seasons.length - 1])}</strong> (${person.seasons.length} campaña/s).
    </p>

    <div class="tabs" role="tablist">
      ${asTaker.length ? `<a class="tab-btn ${defaultTab === "taker" ? "active" : ""}" href="#persona/${encodeURIComponent(personId)}?rol=taker">Como lanzador (${asTaker.length})</a>` : ""}
      ${asKeeper.length ? `<a class="tab-btn ${defaultTab === "keeper" ? "active" : ""}" href="#persona/${encodeURIComponent(personId)}?rol=keeper">Como portero (${asKeeper.length})</a>` : ""}
    </div>

    ${stats.known < 10 ? `<div class="alert"><strong>Muestra pequeña (n = ${stats.known} con resultado conocido):</strong> Se muestran recuentos exactos; evita inferir preferencias estables con menos de 10 observaciones.</div>` : ""}

    ${defaultTab === "keeper" ? `
      <div class="grid grid-4" style="margin-bottom:1rem;">
        <div class="kpi"><div class="kpi-label">Penaltis afrontados</div><div class="kpi-value">${stats.valid}</div><div class="kpi-sub">${stats.known} desenlaces conocidos</div></div>
        <div class="kpi"><div class="kpi-label">Paradas acreditadas</div><div class="kpi-value">${stats.saves}</div><div class="kpi-sub">${stats.savesConfirmed} confirmadas · ${stats.savesInferred} inferidas</div></div>
        <div class="kpi"><div class="kpi-label">Goles / Madera / Fuera</div><div class="kpi-value">${stats.goals} / ${stats.woodwork} / ${stats.offTarget}</div><div class="kpi-sub">Parada/(Gol+Parada): ${stats.saveVsGoal ? stats.saveVsGoal.pct + "%" : "—"}</div></div>
        <div class="kpi"><div class="kpi-label">Movimiento del portero</div><div class="kpi-value">${stats.withKeeperDir}/${stats.valid}</div><div class="kpi-sub">Sin observaciones de estirada en este corte</div></div>
      </div>
      ${stats.withKeeperDir === 0 ? `<div class="alert alert-info"><strong>Cobertura de movimiento 0/${stats.valid}:</strong> Los datos actuales identifican la presencia bajo palos y, en 2017/18, la zona del balón, pero no registran hacia qué lado se lanzó el portero. La dirección del balón recibido nunca sustituye a la estirada.</div>` : ""}
    ` : `
      <div class="grid grid-4" style="margin-bottom:1rem;">
        <div class="kpi"><div class="kpi-label">Tiros directos válidos</div><div class="kpi-value">${stats.valid}</div><div class="kpi-sub">${stats.passes ? `${stats.passes} pase indirecto excluido · ` : ""}${stats.unknown} desconocido(s)</div></div>
        <div class="kpi"><div class="kpi-label">Goles registrados</div><div class="kpi-value">${stats.goals}</div><div class="kpi-sub">Conversión: ${stats.conv ? `${stats.conv.pct}% (IC95 ${stats.conv.low}–${stats.conv.high}%)` : "Sin datos"}</div></div>
        <div class="kpi"><div class="kpi-label">Con zona reportada</div><div class="kpi-value">${stats.withZone}/${stats.valid}</div><div class="kpi-sub">Solo 2017/18 dispone de zonas</div></div>
        <div class="kpi"><div class="kpi-label">Con portero identificado</div><div class="kpi-value">${stats.withKeeper}/${stats.valid}</div><div class="kpi-sub">Cobertura documental según temporada</div></div>
      </div>
    `}

    ${renderGoalMap(activeRows, { title: defaultTab === "keeper" ? "Zonas del balón recibido (no es la estirada del portero)" : "Zonas de lanzamiento reportadas" })}

    <section class="card">
      <div class="btn-row" style="justify-content:space-between; margin-bottom:0.5rem;">
        <h2 style="margin:0;">Historial cronológico (${activeRows.length})</h2>
        <button type="button" class="btn btn-sm" id="btn-dl-person">Descargar CSV</button>
      </div>
      ${renderAttemptsTable(activeRows, 250)}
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
          ? `<div class="alert alert-info"><strong>Sin enfrentamientos registrados en la muestra disponible.</strong> Las distribuciones individuales de abajo son marginales y no representan un duelo directo.</div>`
          : `<p><strong>${direct.length} enfrentamiento(s) directo(s) registrado(s):</strong></p>${renderAttemptsTable(direct, 50)}`
        }
      </section>
      <div class="grid grid-2">
        <div class="card">
          <h3>Perfil marginal · ${esc(tObj?.name)}</h3>
          <p>${ts.valid} tiros directos válidos · ${ts.goals} goles (${ts.conv ? ts.conv.pct + "%" : "—"}) · ${ts.withZone} con zona.</p>
          <a class="btn btn-sm" href="#persona/${encodeURIComponent(tId)}?rol=taker">Abrir ficha completa</a>
        </div>
        <div class="card">
          <h3>Perfil marginal · ${esc(kObj?.name)}</h3>
          <p>${ks.valid} tiros afrontados · ${ks.saves} paradas (${ks.savesConfirmed} conf., ${ks.savesInferred} inf.) · Movimiento: ${ks.withKeeperDir}/${ks.valid}.</p>
          <a class="btn btn-sm" href="#persona/${encodeURIComponent(kId)}?rol=keeper">Abrir ficha completa</a>
        </div>
      </div>
    `;
  }

  main.innerHTML = `
    <h1>Comparador cara a cara (Head-to-Head)</h1>
    <p class="lead">Separa estrictamente los enfrentamientos directos registrados de las estadísticas marginales individuales.</p>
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
    <div style="margin-bottom:0.6rem;"><a href="#explorar?comp=${encodeURIComponent(f.competition)}&season=${encodeURIComponent(f.season)}">← ${esc(f.competition)} ${esc(f.season)}</a></div>
    <h1>${esc(f.home)} ${f.home_goals}–${f.away_goals} ${esc(f.away)}</h1>
    <p class="lead">${esc(f.competition)} · Temporada ${esc(f.season)} · Fecha local <span class="mono">${esc(f.local_date)}</span> · ${rows.length} lanzamiento(s) registrado(s).</p>
    <section class="card">
      <h2>Cronología de penaltis del encuentro</h2>
      ${renderAttemptsTable(rows, 50)}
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

  main.innerHTML = `
    <div style="margin-bottom:0.6rem;">
      <a href="#partido/${encodeURIComponent(r.fixture_id)}">← Ver partido (${esc(r.home)} ${r.home_goals}–${r.away_goals} ${esc(r.away)})</a>
    </div>
    <h1>${esc(r.taker)} · ${esc(r.period)} ${esc(r.clock)}</h1>
    <p class="lead">
      ${esc(r.competition)} ${esc(r.season)} · <span class="mono">${esc(r.local_date)}</span> ·
      Clave <span class="mono">${esc(r.event_key)}</span> · ID canónico <span class="mono">${esc(r.execution_id)}</span>
    </p>

    <div class="grid grid-2">
      <section class="card">
        <h2>Datos del lanzamiento</h2>
        <table>
          <tbody>
            <tr><th>Desenlace</th><td>${outcomeBadge(r.outcome)} <span class="muted">(método: ${esc(r.outcome_method)})</span></td></tr>
            <tr><th>Lanzador</th><td>${r.taker_person_id ? `<a href="#persona/${encodeURIComponent(r.taker_person_id)}?rol=taker">${esc(r.taker)}</a> <span class="mono muted">${esc(r.taker_person_id)}</span>` : esc(r.taker)} · Equipo: ${esc(r.team)}</td></tr>
            <tr><th>Portero efectivo</th><td>${r.keeper_person_id ? `<a href="#persona/${encodeURIComponent(r.keeper_person_id)}?rol=keeper">${esc(r.keeper)}</a> <span class="mono muted">${esc(r.keeper_person_id)}</span>` : `<span class="muted">Pendiente / desconocido</span>`} · Equipo: ${esc(r.defending_team)}</td></tr>
            <tr><th>Método portero</th><td><span class="mono">${esc(r.keeper_method)}</span> · Estado: <span class="badge badge-neutral">${esc(r.keeper_status)}</span> · Rol: ${esc(r.keeper_role)}</td></tr>
            <tr><th>Pie utilizado</th><td>${r.foot ? (r.foot === "left" ? "Izquierdo" : "Derecho") : `<span class="muted">Desconocido</span>`}</td></tr>
            <tr><th>Zona del proveedor</th><td>${r.provider_side ? `${SIDE_ES[displaySide(r.provider_side, state.perspective)] || r.provider_side} · Altura: ${HEIGHT_ES[r.height] || r.height || "—"} · Destino: ${esc(r.target || "—")}` : `<span class="muted">Sin observación de zona</span>`}</td></tr>
            <tr><th>Movimiento portero</th><td>${r.keeper_direction ? esc(r.keeper_direction) : `<span class="muted">No observado (0/N en este corte)</span>`}</td></tr>
          </tbody>
        </table>
      </section>

      <section class="card">
        <h2>Trazabilidad y evidencias</h2>
        ${(r.evidence && r.evidence.length) ? `
          <div class="table-wrap"><table>
            <thead><tr><th>Campo</th><th>Fuente</th><th>Método</th><th>Referencia</th></tr></thead>
            <tbody>
              ${r.evidence.map((ev) => `
                <tr>
                  <td class="mono">${esc(ev.field)}</td>
                  <td class="mono" style="word-break:break-all;">${esc(ev.source_id)}</td>
                  <td>${esc(ev.method)}</td>
                  <td>${ev.url && ev.url.startsWith("https://") ? `<a href="${esc(ev.url)}" target="_blank" rel="noopener noreferrer">Enlace externo</a>` : `<span class="muted">—</span>`}</td>
                </tr>
              `).join("")}
            </tbody>
          </table></div>
        ` : `<p class="muted">Sin evidencias detalladas adjuntas.</p>`}
        ${(r.reviews && r.reviews.length) ? `
          <div class="alert" style="margin-top:0.75rem;margin-bottom:0;">
            <strong>Avisos de revisión abiertos:</strong>
            ${r.reviews.map((rv) => `<span class="badge badge-warn">${esc(rv.category)}: ${esc(rv.reason)}</span>`).join(" ")}
          </div>
        ` : ""}
      </section>
    </div>

    ${renderGoalMap([r], { title: "Visualización de zona del intento" })}

    <section class="card">
      <h2>Proponer una corrección (GitHub Issues o JSON local)</h2>
      <p class="muted" style="font-size:0.88rem;">Puedes abrir una propuesta moderada directamente en <strong>GitHub Issues</strong> (sin servidor propio, 0 €) o descargar un fichero JSON local versionado. No se modifica automáticamente la base.</p>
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
          <label for="c-url">URL de evidencia pública (acta, crónica o vídeo autorizado)</label>
          <input id="c-url" name="evidence_url" type="text" required placeholder="https://...">
        </div>
        <div class="filter-field">
          <label for="c-exp">Explicación breve</label>
          <input id="c-exp" name="explanation" type="text" required placeholder="Motivo verificable de la corrección">
        </div>
        <div class="btn-row" style="grid-column:1 / -1;">
          <button type="submit" class="btn btn-primary btn-sm">Descargar propuesta JSON</button>
          <button type="button" id="corr-gh-btn" class="btn btn-sm">Abrir en GitHub Issues ↗</button>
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
  const filtered = all.filter((r) => isDirectValid(r) && (!compFilter || r.competition === compFilter));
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
      Estadísticas calculadas con denominadores explícitos e intervalos de confianza de Wilson al 95 %.
      ${state.manifest.mode === "public-release"
        ? `Edición pública completa: ${all.length.toLocaleString("es-ES")} lanzamientos de liga de las cinco grandes ligas. Los rankings individuales solo cuentan lanzadores y porteros con ficha de persona.`
        : `Edición local completa: ${all.length.toLocaleString("es-ES")} registros de trabajo de las cinco grandes ligas.`}
    </p>

    <div class="tabs" role="tablist">
      <a class="tab-btn ${tab === "comparativa" ? "active" : ""}" href="${tabUrl("comparativa")}">LaLiga vs Premier (2017–25)</a>
      <a class="tab-btn ${tab === "porteros" ? "active" : ""}" href="${tabUrl("porteros")}">Top porteros (${topKeepers.length})</a>
      <a class="tab-btn ${tab === "lanzadores" ? "active" : ""}" href="${tabUrl("lanzadores")}">Top lanzadores (${topTakers.length})</a>
    </div>

    ${tab === "comparativa" ? `
      <section class="card">
        <h2>Las cinco grandes ligas · todas las temporadas publicadas</h2>
        <p class="muted" style="font-size:0.86rem;margin-top:0;">
          Conversión = goles (incluidos los inferidos por el marcador) / lanzamientos directos válidos, con IC de Wilson al 95 %.
          Solo cuentan las temporadas en que la fuente registra también los fallos. En las anteriores (columna «Excluidas»)
          la fuente apenas anota penaltis fallados, así que su conversión superaría el 90 % de forma artificial; sus lanzamientos siguen en el explorador y en las descargas.
        </p>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Liga</th><th>Temporadas fiables</th><th>Goles/Tiros</th><th>Conversión</th><th>IC 95 %</th><th>Con portero</th><th>Excluidas</th></tr></thead>
            <tbody>
              ${leagueRows.map(({ c, tot, w, first, last, n, flagged, flaggedRows }) => `
                <tr>
                  <td><a href="#explorar?comp=${encodeURIComponent(c)}">${esc(c)}</a></td>
                  <td class="mono">${esc(first)}–${esc(last)} <span class="muted">(${n})</span></td>
                  <td>${tot.goals}/${tot.direct_valid}</td>
                  <td style="min-width:130px;">${w ? `<strong>${w.pct}%</strong><div class="bar-track"><div class="bar-fill" style="width:${w.pct}%"></div></div>` : "—"}</td>
                  <td class="mono">${w ? `[${w.low}%, ${w.high}%]` : "—"}</td>
                  <td>${tot.with_keeper}/${tot.direct_valid}</td>
                  <td class="muted">${flagged ? `${flagged} temp. (${flaggedRows} tiros)` : "—"}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </section>

      <div class="grid grid-2" style="margin-bottom:1rem;">
        <section class="kpi">
          <div class="kpi-label">LaLiga · 2017/18–2024/25 (8 campañas)</div>
          <div class="kpi-value">${llW ? `${llW.pct}%` : "—"} <span class="muted" style="font-size:0.95rem;font-weight:400;">(${llTot.goals}/${llTot.direct_valid})</span></div>
          <div class="kpi-sub">IC 95 %: ${llW ? `[${llW.low}%, ${llW.high}%]` : "—"} · Portero identificado: ${llTot.with_keeper}/${llTot.direct_valid} · Paradas confirmadas: ${llTot.saves}</div>
        </section>
        <section class="kpi">
          <div class="kpi-label">Premier League · 2017/18–2024/25 (8 campañas)</div>
          <div class="kpi-value">${plW ? `${plW.pct}%` : "—"} <span class="muted" style="font-size:0.95rem;font-weight:400;">(${plTot.goals}/${plTot.direct_valid})</span></div>
          <div class="kpi-sub">IC 95 %: ${plW ? `[${plW.low}%, ${plW.high}%]` : "—"} · Portero identificado: ${plTot.with_keeper}/${plTot.direct_valid} · Paradas confirmadas: ${plTot.saves} (100 % desglosado)</div>
        </section>
      </div>

      <section class="card">
        <h2>Evolución temporada a temporada · LaLiga vs Premier League (2017/18–2024/25)</h2>
        <p class="muted" style="font-size:0.86rem;margin-top:0;">
          Barras verdes: <strong>LaLiga</strong> · Barras azules: <strong>Premier League</strong>. Incluye solo agregados numéricos (sin filas restringidas).
          El desglose incluye paradas inferidas. La identificación del portero mide cobertura documental. La precisión independiente de 2018–2025 sigue pendiente.
        </p>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Temporada</th>
                <th>LaLiga (Goles/Tiros)</th>
                <th>Conv. LaLiga</th>
                <th>LaLiga Par/Mad/Fue</th>
                <th>Premier (Goles/Tiros)</th>
                <th>Conv. Premier</th>
                <th>Premier Par/Mad/Fue</th>
              </tr>
            </thead>
            <tbody>
              ${compRows.map(({ season, ll, pl }) => {
                const llSaves = ll ? (ll.saves_confirmed || 0) + (ll.saves_inferred || 0) : 0;
                const plSaves = pl ? (pl.saves_confirmed || 0) + (pl.saves_inferred || 0) : 0;
                return `
                  <tr>
                    <td class="mono"><strong>${esc(season)}</strong></td>
                    <td>${ll ? `${ll.goals}/${ll.direct_valid}` : "—"}</td>
                    <td style="min-width:130px;">
                      ${ll ? `<strong>${ll.conversion_pct}%</strong><div class="bar-track"><div class="bar-fill" style="width:${ll.conversion_pct}%"></div></div>` : "—"}
                    </td>
                    <td class="mono">${ll ? `${llSaves}/${ll.woodwork}/${ll.off_target}${ll.not_scored_unclassified ? ` <span class="muted">(+${ll.not_scored_unclassified} s/d)</span>` : ""}` : "—"}</td>
                    <td>${pl ? `${pl.goals}/${pl.direct_valid}` : "—"}</td>
                    <td style="min-width:130px;">
                      ${pl ? `<strong>${pl.conversion_pct}%</strong><div class="bar-track"><div class="bar-fill-alt" style="width:${pl.conversion_pct}%"></div></div>` : "—"}
                    </td>
                    <td class="mono">${pl ? `${plSaves}/${pl.woodwork}/${pl.off_target}${pl.not_scored_unclassified ? ` <span class="muted">(+${pl.not_scored_unclassified} s/d)</span>` : ""}` : "—"}</td>
                  </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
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
            <button type="submit" class="btn btn-primary btn-sm">Aplicar</button>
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
                    <td><strong>${k.wSave.pct}%</strong> <span class="muted">[${k.wSave.low}–${k.wSave.high}%]</span></td>
                    <td>${k.wSaveOnTarget ? `${k.wSaveOnTarget.pct}%` : "—"}</td>
                    <td class="mono">${k.woodwork}/${k.off_target}</td>
                    <td>${k.unclass ? `<span class="badge badge-warn">${k.unclass}</span>` : `<span class="muted">0</span>`}</td>
                    <td class="muted">${esc([...k.comps].sort().join(", "))}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        ` : `
          <h2>Top lanzadores por % de conversión (n ≥ ${minN})</h2>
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
                    <td><strong>${t.w.pct}%</strong> <span class="muted">[${t.w.low}–${t.w.high}%]</span></td>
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
        <div class="kpi-value">${w ? `${w.pct}%` : "—"}</div>
        <div class="kpi-sub">${goals}/${rows.length} · IC 95 % ${w ? `[${w.low}–${w.high}%]` : "—"}${rows.length && rows.length < 10 ? " · muestra pequeña" : ""}</div>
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
                <td class="mono">${esc(k.local_date)}</td>
                <td>${esc(k.competition)} <span class="muted">${esc(k.stage)}</span></td>
                <td>${esc(k.match_label)}</td>
                <td class="mono">${esc(k.period)} ${esc(k.clock)}</td>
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
      <div class="table-wrap">
        <table>
          <thead><tr><th>Torneo</th><th>Periodo</th><th>Tandas</th><th>Tiros</th><th>Conversión</th><th>IC 95 %</th><th>Gana quien lanza 1º</th></tr></thead>
          <tbody>
            ${familyStats.map((r) => `
              <tr style="${r.f === famParam ? "background:var(--accent-soft);font-weight:600;" : ""}">
                <td><a href="#tandas?${qsOf(r.f, "")}">${esc(r.f)}</a></td>
                <td class="mono">${esc(r.from)}–${esc(r.to)}</td>
                <td class="mono">${r.n}</td>
                <td class="mono">${r.k}</td>
                <td class="mono">${r.w ? `${r.w.pct}%` : "—"} <span class="muted">(${r.g}/${r.k})</span></td>
                <td class="mono">${r.w ? `${r.w.low}–${r.w.high}%` : "—"}</td>
                <td class="mono">${r.fw}/${r.n} <span class="muted">(${r.n ? Math.round((100 * r.fw) / r.n) : 0}%)</span></td>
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
        <div class="kpi-value">${wConv ? `${wConv.pct}%` : "—"}</div>
        <div class="kpi-sub">${totG}/${totK} · IC 95 % ${wConv ? `[${wConv.low}–${wConv.high}%]` : "—"}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Paradas / Madera / Fuera</div>
        <div class="kpi-value">${totSaves} / ${totWood} / ${totOff}</div>
        <div class="kpi-sub">Sobre ${totK - totG} fallos${totUnclass ? ` · ${totUnclass} sin clasificar (la fuente no lo distingue)` : ""}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Gana quien lanza 1º</div>
        <div class="kpi-value">${firstWins}/${list.length}</div>
        <div class="kpi-sub">${list.length ? `${Math.round((100 * firstWins) / list.length)}%` : "—"} en esta muestra</div>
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
            <tr><th>Torneo y fase</th><td><strong>${esc(s.competition || "Mundial 2018")}</strong> · ${esc(s.stage || "Eliminatoria")} · <span class="mono">${esc(s.local_date)}</span></td></tr>
            <tr><th>Partido</th><td>${esc(s.match_label)} ${s.reference_url ? `· <a href="${esc(s.reference_url)}" target="_blank" rel="noopener noreferrer">Referencia ↗</a>` : ""}</td></tr>
            <tr><th>Lanzador</th><td><strong>${esc(kick.taker)}</strong> (${esc(kick.team)}, tiro #${kick.team_ordinal} de su equipo)</td></tr>
            <tr><th>Portero</th><td><strong>${esc(kick.keeper || "Desconocido")}</strong> (${esc(kick.defending_team)}) · <span class="mono">${esc(kick.keeper_method)}</span></td></tr>
            <tr><th>Marcador tanda</th><td>Antes: <span class="mono">${esc(kick.score_before)}</span> → Después: <strong class="mono">${esc(kick.score_after)}</strong> ${kick.decided_here ? `<span class="badge badge-info">Decide la tanda</span>` : ""}</td></tr>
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
                <td class="mono">${esc(k.score_before)} → ${esc(k.score_after)}</td>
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

async function router() {
  const { route, arg, params } = parseHash();
  document.querySelectorAll(".main-nav a").forEach((a) => {
    a.classList.toggle("active", a.dataset.nav === route);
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
  } catch (err) {
    document.getElementById("main-content").innerHTML = `
      <div class="alert">
        <strong>Error al cargar la vista:</strong> ${esc(err.message)}
        <div style="margin-top:0.5rem;"><a class="btn btn-sm" href="#inicio">Volver al inicio</a></div>
      </div>
    `;
  }
}

async function boot() {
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
      banner.textContent = `Proyección pública autorizada · Corte ${manifest.version} · ${manifest.records_exported} registros redistribuibles.`;
    }
    document.getElementById("footer-version").textContent = `v${manifest.version} · ${manifest.mode}`;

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
