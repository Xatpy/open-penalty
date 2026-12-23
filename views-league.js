// Home, explorer, person, head to head, match and shot.
import {
  state, SIDE_ES, HEIGHT_ES, TARGET_ES, EVIDENCE_METHOD_ES, NAME_BASED_IDENTITY, OUTCOME_LABELS, GITHUB_REPO,
  esc, normText, outcomeBadge, fmtN, fmtPct, fmtCi, dateHtml, clockText, OUTCOME_METHOD_ES, KEEPER_METHOD_ES,
  FIELD_ES, human, displaySide, summarize, downloadFilteredCsv, whileCurrent, renderNotFound, loadEdition,
  loadEditions, loadAllRecords, editionsOfEvent, matchHref,
} from "./core.js";
import {
  leagueSummary, renderLeagueDotChart, bindChartTips, renderGoalMap, renderAttemptsTable, bindPerspectiveButtons,
} from "./components.js";

export async function viewInicio() {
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
       <p>En el resto de temporadas la ficha del lanzador se deduce de su nombre y no se conoce el portero. En las temporadas más antiguas la fuente apenas anota los penaltis fallados: se publican, pero no cuentan en las tasas de conversión. Cuando el resultado aparece como «inferido» se ha deducido del marcador.</p>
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
        <div class="table-wrap" role="region" aria-label="Conversión por liga" tabindex="0" style="margin-top:0.5rem;">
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
        <li><a href="#persona/OP00175"><span>Cristiano Ronaldo · LaLiga, Premier League y Serie A</span></a></li>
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

export async function viewExplorar(params) {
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
  const rawRows = await whileCurrent(loadEditions(edKeys));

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

export async function viewPersona(personId, params) {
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
    renderNotFound("Persona no encontrada", `No hay ninguna ficha con el identificador <span class="mono">${esc(personId)}</span>.`);
    return;
  }
  main.innerHTML = `<div class="loading-box">Cargando historial de ${esc(person.name)}…</div>`;
  const rows = await whileCurrent(loadEditions(person.editions));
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
        <div class="kpi"><div class="kpi-label">Goles / Madera / Fuera</div><div class="kpi-value">${stats.goals} / ${stats.woodwork} / ${stats.offTarget}</div><div class="kpi-sub">${stats.unclassified ? `${stats.unclassified} fallos sin desglose · ` : ""}Paradas sobre tiros a puerta: ${stats.saveVsGoal ? fmtPct(stats.saveVsGoal.pct) : "—"}</div></div>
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

export async function viewDuelo(params) {
  const main = document.getElementById("main-content");
  const takers = state.people.filter((p) => p.taker_records > 0);
  const keepers = state.people.filter((p) => p.keeper_records > 0);
  const pick = (list, wanted) => (wanted ? list.find((p) => p.person_id === wanted || (p.former_ids || []).includes(wanted)) : list[0]);
  const tObj = pick(takers, params.get("taker"));
  const kObj = pick(keepers, params.get("keeper"));
  const tId = tObj?.person_id || "";
  const kId = kObj?.person_id || "";
  const byName = (list) => [...list].sort((a, b) => a.name.localeCompare(b.name, "es"));
  const missing = [!tObj && `lanzador <span class="mono">${esc(params.get("taker"))}</span>`, !kObj && `portero <span class="mono">${esc(params.get("keeper"))}</span>`].filter(Boolean);

  let comparisonHtml = missing.length
    ? `<div class="alert"><strong>No se puede comparar.</strong> No existe el ${missing.join(" ni el ")}. Elige a alguien de la lista.</div>` : "";
  if (tId && kId) {
    main.innerHTML = `<div class="loading-box">Cargando los penaltis de ${esc(tObj.name)} y ${esc(kObj.name)}…</div>`;
    const rows = await whileCurrent(loadEditions([...tObj.editions, ...kObj.editions]));
    const tRows = rows.filter((r) => r.taker_person_id === tId);
    const kRows = rows.filter((r) => r.keeper_person_id === kId);
    const direct = rows.filter((r) => r.taker_person_id === tId && r.keeper_person_id === kId);
    const ts = summarize(tRows);
    const ks = summarize(kRows);

    comparisonHtml = `
      <section class="card">
        <h2>Enfrentamientos reales: ${esc(tObj.name)} vs ${esc(kObj.name)}</h2>
        ${direct.length === 0
          ? `<div class="alert alert-info"><strong>Sin enfrentamientos registrados en la muestra disponible.</strong> Los números de abajo son de cada uno contra cualquier rival, no de un duelo entre ellos.</div>`
          : `<p><strong>${direct.length} enfrentamiento(s) directo(s) registrado(s):</strong></p>${renderAttemptsTable(direct, 50)}`
        }
      </section>
      <div class="grid grid-2">
        <div class="card">
          <h3>${esc(tObj.name)} contra cualquier portero</h3>
          <p>${ts.valid} tiros directos válidos · ${ts.goals} goles (${ts.conv ? fmtPct(ts.conv.pct) : "—"}) · ${ts.withZone} con zona.</p>
          <a class="btn btn-sm" href="#persona/${encodeURIComponent(tId)}?rol=taker">Abrir ficha completa</a>
        </div>
        <div class="card">
          <h3>${esc(kObj.name)} contra cualquier lanzador</h3>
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
          <select id="d-taker" name="taker" required>
            ${tObj ? "" : `<option value="">Elige un lanzador</option>`}${byName(takers).map((p) => `<option value="${esc(p.person_id)}" ${p.person_id === tId ? "selected" : ""}>${esc(p.name)} (${p.taker_records})</option>`).join("")}
          </select>
        </div>
        <div class="filter-field">
          <label for="d-keeper">Portero</label>
          <select id="d-keeper" name="keeper" required>
            ${kObj ? "" : `<option value="">Elige un portero</option>`}${byName(keepers).map((p) => `<option value="${esc(p.person_id)}" ${p.person_id === kId ? "selected" : ""}>${esc(p.name)} (${p.keeper_records})</option>`).join("")}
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

export async function viewPartido(fixtureId, params) {
  const main = document.getElementById("main-content");
  main.innerHTML = `<div class="loading-box">Buscando partido…</div>`;
  const inMatch = (r) => r.fixture_id === fixtureId;
  let rows = (await whileCurrent(loadEdition(params.get("ed")))).filter(inMatch);
  if (!rows.length) rows = (await whileCurrent(loadAllRecords())).filter(inMatch); // links without the season
  if (!rows.length) {
    renderNotFound("Partido no encontrado", `No hay ningún partido con el identificador <span class="mono">${esc(fixtureId)}</span>.`);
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

export async function viewIntento(eventKey) {
  const main = document.getElementById("main-content");
  main.innerHTML = `<div class="loading-box">Cargando ficha del lanzamiento…</div>`;
  const candidates = await whileCurrent(loadEditions(editionsOfEvent(eventKey)));
  const r = candidates.find((x) => x.event_key === eventKey || x.execution_id === eventKey);
  if (!r) {
    renderNotFound("Lanzamiento no encontrado", `No hay ningún penalti con la clave <span class="mono">${esc(eventKey)}</span>.`);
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
      <a href="${matchHref(r)}">${esc(r.home)} ${r.home_goals}–${r.away_goals} ${esc(r.away)}</a>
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
