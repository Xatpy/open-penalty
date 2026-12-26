// Home, explorer, person, head to head, match and shot.
import {
  DATA_ROOT, state, fetchOptional, SIDE_ES, HEIGHT_ES, TARGET_ES, EVIDENCE_METHOD_ES, NAME_BASED_IDENTITY, OUTCOME_LABELS, GITHUB_REPO,
  esc, normText, outcomeBadge, fmtN, fmtPct, fmtCi, dateHtml, clockText, OUTCOME_METHOD_ES, KEEPER_METHOD_ES,
  FIELD_ES, human, displaySide, summarize, downloadFilteredCsv, whileCurrent, renderNotFound, loadEdition,
  onTarget, loadEditions, loadAllRecords, loadPhotos, editionsOfEvent, matchHref,
} from "./core.js";
import {
  leagueSummary, renderLeagueDotChart, bindChartTips, renderGoalMap, sideCounts, renderAttemptsTable, renderPhoto, renderFace,
  renderDotHistory, renderShootoutBoard, bindPerspectiveButtons,
} from "./components.js";

export async function viewInicio() {
  const m = state.manifest;
  const isPublic = m.mode === "public-release";
  const main = document.getElementById("main-content");
  const aggs = m.historical_aggregates || [];
  const leagues = leagueSummary(aggs);
  const [so, photos] = await whileCurrent(Promise.all([
    state.shootouts || fetchOptional(`${DATA_ROOT}/shootouts_all.json`), loadPhotos(),
  ]));
  state.shootouts ||= so;
  const last = so && [...so.shootouts].sort((a, b) => a.local_date.localeCompare(b.local_date)).at(-1);
  const faces = state.people.filter((p) => p.taker_records && photos[p.person_id])
    .sort((a, b) => b.taker_records - a.taker_records).slice(0, 12);
  const covNote = isPublic
    ? `<p>La temporada 2017/18 procede de Wyscout Open Data (<strong>CC BY 4.0</strong>). El histórico de las cinco ligas se basa en football-data de David Schoch (<strong>ODC-By 1.0</strong>). En LaLiga y Premier League 2018/19–2024/25, Open Penalty añade el portero y el desenlace documentados, con enlace a la fuente. Los penaltis que esa base no anota, casi todos fallados, salen de la narración y de las incidencias de cada partido. La temporada 2025/26 procede de 11footy (<strong>CC BY-NC 4.0</strong>).</p>
       <p>En el resto de temporadas la ficha del lanzador se deduce de su nombre, y el portero sale de la alineación del partido y de los cambios anotados antes del tiro. Donde eso no basta, sale de una crónica del partido, enlazada en la ficha del tiro. Falta solo donde ninguna fuente lo dice. En las temporadas más antiguas la fuente apenas anota los penaltis fallados: se publican, pero no cuentan en las tasas de conversión. Cuando el resultado aparece como «inferido» se ha deducido del marcador.</p>
       <p><a href="#datos">Ver fuentes, licencias y descargas</a></p>`
    : `<p>El archivo histórico español es parcial en 2000/01–2002/03 y sesgado hacia goles en 2003/04. Consulta la cobertura antes de comparar épocas en <a href="#datos">Datos</a>.</p>`;

  main.innerHTML = `
    <section class="hero"${faces.length ? "" : ' style="padding-bottom:3rem;margin-bottom:3rem;"'}>
      <h1><span>${fmtN(m.records_exported)} penaltis,</span> <span>uno a uno</span></h1>
      <div class="search-box">
        <label for="global-search">Busca un lanzador, un portero o un club</label>
        <input id="global-search" class="search-input" type="search" autocomplete="off" spellcheck="false"
               placeholder="Messi, Oblak, Athletic…" aria-controls="global-search-results">
        <div id="global-search-results" class="search-results" role="region" aria-live="polite" aria-label="Resultados de búsqueda"></div>
      </div>
    </section>

    ${faces.length ? `
    <ul class="faces" aria-label="Jugadores con más penaltis lanzados">
      ${faces.map((p) => `<li><a href="#persona/${encodeURIComponent(p.person_id)}">
        <img src="${DATA_ROOT}/photos/${encodeURIComponent(photos[p.person_id].file)}" width="${photos[p.person_id].width}" height="${photos[p.person_id].height}" alt="" decoding="async">
        <b>${fmtN(p.taker_records)}</b> <span>${esc(p.name)}</span></a></li>`).join("")}
    </ul>
    <div class="faces-title">
      <p>Los que más penaltis han lanzado en las cinco grandes ligas, según este archivo. <a href="#rankings?tab=lanzadores">Quién los mete mejor</a></p>
      <p class="muted small">Autor y licencia de cada foto, en la ficha del jugador.</p>
    </div>` : ""}

    ${last ? `
    <section class="card" aria-labelledby="h-last">
      <div class="card-head">
        <h2 id="h-last">La última tanda: ${esc(last.competition)}, ${esc(last.stage.toLowerCase())}</h2>
        <a href="#tandas">Ver las ${fmtN(so.shootouts.length)} tandas</a>
      </div>
      ${renderShootoutBoard(last, (k) => `#tandas?id=${encodeURIComponent(last.shootout_id)}&turn=${k.global_turn}`)}
      <p class="note">${dateHtml(last.local_date)}. Pulsa un tiro para ver quién lo lanzó y quién estaba en la portería.</p>
    </section>` : ""}

    ${leagues.length ? `
    <section class="card" aria-labelledby="h-conv">
      <div class="card-head">
        <h2 id="h-conv">¿En qué liga se marcan más?</h2>
        <a href="#rankings">Comparar temporada a temporada</a>
      </div>
      <p class="note">Porcentaje de penaltis que acaban en gol. La línea gris es el margen de error (intervalo del 95 %): si dos se solapan, la diferencia puede ser azar.</p>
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

    <section class="card" aria-labelledby="h-ex">
      <h2 id="h-ex">Para curiosear</h2>
      <ul class="link-list">
        <li><a href="#intento/wy%3A178487325">Un jugador de campo bajo palos <span>Penalti de liga, 2017/18</span></a></li>
        <li><a href="#explorar?comp=Serie+A&season=2019%2F20">La temporada de los 187 penaltis <span>Serie A 2019/20</span></a></li>
        <li><a href="#intento/es%3A2018%2F19%3A362%3A2">Sergio Ramos contra Bounou <span>Girona 1–4 Real Madrid, 2018</span></a></li>
        <li><a href="#duelo">Enfrenta a un lanzador con un portero <span>Cara a cara</span></a></li>
      </ul>
    </section>

    <details class="disclosure">
      <summary>De dónde salen los datos</summary>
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
      box.innerHTML = `<p>Sin coincidencias para «${esc(input.value)}». Prueba con el apellido o sin tildes.</p>`;
      return;
    }
    box.innerHTML = hits.map((p) => `
      <a class="search-hit" href="#persona/${encodeURIComponent(p.person_id)}">
        ${renderFace(photos[p.person_id])}
        <span><strong>${esc(p.name)}</strong><br><span class="muted small">${esc(p.clubs.slice(0, 3).join(", "))}${p.clubs.length > 3 ? "…" : ""}</span></span>
        <span class="muted small">${[p.taker_records && `${fmtN(p.taker_records)} lanzados`, p.keeper_records && `${fmtN(p.keeper_records)} bajo palos`].filter(Boolean).join("<br>")}</span>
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
      if (`${r.height || "none"}_${s}` !== cell || !onTarget(r)) return false;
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
    <h1>${esc([comp, season].filter(Boolean).join(" ")) || "Todos los lanzamientos"}</h1>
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

    <div class="grid grid-4">
      <div class="kpi"><div class="kpi-label">${stats.physical === 1 ? "Lanzamiento" : "Lanzamientos"}</div><div class="kpi-value">${fmtN(stats.physical)}</div><div class="kpi-sub">${fmtN(stats.valid)} tiros directos${stats.passes ? ` · ${stats.passes} pase(s) indirecto(s)` : ""}</div></div>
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
      <h2 id="h-results">${filtered.length === 1 ? "1 resultado" : `${fmtN(filtered.length)} resultados`}</h2>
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
  const [rows, photos] = await whileCurrent(Promise.all([loadEditions(person.editions), loadPhotos()]));
  const asTaker = rows.filter((r) => r.taker_person_id === personId);
  const asKeeper = rows.filter((r) => r.keeper_person_id === personId);
  const defaultTab = params.get("rol") || (asTaker.length ? "taker" : "keeper");
  const activeRows = defaultTab === "keeper" ? asKeeper : asTaker;
  const stats = summarize(activeRows);

  main.innerHTML = `
    <div class="person-head">
    <div>
    <h1>${esc(person.name)}</h1>
    <p class="lead">
      ${esc(person.clubs.join(", "))}<br>${person.seasons.length === 1 ? esc(person.seasons[0]) : `${esc(person.seasons[0])}–${esc(person.seasons[person.seasons.length - 1])}, ${person.seasons.length} temporadas`}
    </p>
    <nav class="tabs" aria-label="Rol">
      ${asTaker.length ? `<a class="tab-btn" ${defaultTab === "taker" ? 'aria-current="page"' : ""} href="#persona/${encodeURIComponent(personId)}?rol=taker">Como lanzador (${asTaker.length})</a>` : ""}
      ${asKeeper.length ? `<a class="tab-btn" ${defaultTab === "keeper" ? 'aria-current="page"' : ""} href="#persona/${encodeURIComponent(personId)}?rol=keeper">Como portero (${asKeeper.length})</a>` : ""}
    </nav>

    ${defaultTab === "keeper" ? `
      <div class="grid grid-4">
        <div class="kpi"><div class="kpi-label">Paradas acreditadas</div><div class="kpi-value">${stats.saves}</div><div class="kpi-sub">${stats.savesConfirmed} confirmadas · ${stats.savesInferred} inferidas</div></div>
        <div class="kpi"><div class="kpi-label">Penaltis afrontados</div><div class="kpi-value">${stats.valid}</div><div class="kpi-sub">${stats.known} con desenlace conocido</div></div>
        <div class="kpi"><div class="kpi-label">Paradas entre goles y paradas</div><div class="kpi-value">${stats.saveVsGoal ? fmtPct(stats.saveVsGoal.pct) : "—"}</div><div class="kpi-sub">${stats.saveVsGoal ? `IC 95 % ${fmtCi(stats.saveVsGoal)}` : "Sin datos"}</div></div>
        <div class="kpi"><div class="kpi-label">Goles, madera y fuera</div><div class="kpi-value">${stats.goals}/${stats.woodwork}/${stats.offTarget}</div><div class="kpi-sub">${stats.unclassified ? `${stats.unclassified} fallos sin desglose` : "Todos los fallos clasificados"}</div></div>
      </div>
    ` : `
      <div class="grid grid-4">
        <div class="kpi"><div class="kpi-label">Conversión</div><div class="kpi-value">${stats.conv ? fmtPct(stats.conv.pct) : "—"}</div><div class="kpi-sub">${stats.conv ? `IC 95 % ${fmtCi(stats.conv)}` : "Sin datos"}</div></div>
        <div class="kpi"><div class="kpi-label">Goles</div><div class="kpi-value">${stats.goals}</div><div class="kpi-sub">${stats.known - stats.goals === 1 ? "1 fallo" : `${stats.known - stats.goals} fallos`}${stats.unknown ? ` · ${stats.unknown} sin resultado` : ""}</div></div>
        <div class="kpi"><div class="kpi-label">Tiros directos</div><div class="kpi-value">${stats.valid}</div><div class="kpi-sub">${stats.passes ? `${stats.passes} pase indirecto aparte` : "Tandas aparte"}</div></div>
        ${(() => {
          const n = sideCounts(asTaker);
          if (!n.total) return `<div class="kpi"><div class="kpi-label">Con portero identificado</div><div class="kpi-value">${stats.withKeeper}</div><div class="kpi-sub">de ${stats.valid}</div></div>`;
          const best = Math.max(n.left, n.center, n.right);
          const tied = ["left", "center", "right"].filter((s) => n[s] === best);
          return `<div class="kpi"><div class="kpi-label">${tied.map((s) => ({ left: "A la izquierda", center: "Al centro", right: "A la derecha" }[s])).join(" / ")}</div><div class="kpi-value">${Math.round((100 * best) / n.total)}&nbsp;%</div><div class="kpi-sub">Donde más tira: ${best} de ${n.total}${state.perspective === "keeper" ? ", visto por el portero" : ""}</div></div>`;
        })()}
      </div>
    `}
    </div>
    ${renderPhoto(person, photos[personId], { report: true })}
    </div>

    ${(() => {
      const flagged = new Set((state.manifest.historical_aggregates || []).filter((x) => x.misses_underrecorded).map((x) => `${x.competition}|${x.season}`));
      const old = activeRows.filter((r) => flagged.has(`${r.competition}|${r.season}`));
      if (!old.length) return "";
      const rel = summarize(activeRows.filter((r) => !flagged.has(`${r.competition}|${r.season}`)));
      if (defaultTab === "keeper") {
        return `<div class="alert"><strong>Atención: ${fmtN(old.length)} de ${fmtN(asKeeper.length)} penaltis son de temporadas en que la fuente apenas registra fallos</strong>, así que faltan paradas y el porcentaje de arriba puede quedarse corto.
        ${rel.saveVsGoal ? `Contando solo temporadas fiables: ${fmtPct(rel.saveVsGoal.pct)} (${rel.saves} de ${rel.saves + rel.goals}${rel.saves + rel.goals < 10 ? ", muestra pequeña" : ""}).` : "No tiene goles ni paradas en temporadas fiables."}</div>`;
      }
      return `<div class="alert"><strong>Atención: ${fmtN(old.length)} de ${fmtN(asTaker.length)} penaltis son de temporadas en que la fuente apenas registra fallos</strong>, así que la conversión de arriba puede estar inflada.
        ${rel.known ? `Contando solo temporadas fiables: ${fmtPct(rel.conv.pct)} (${rel.goals} de ${rel.known}${rel.known < 10 ? ", muestra pequeña" : ""}).` : "No tiene penaltis en temporadas fiables."}</div>`;
    })()}

    ${stats.known < 10 ? `<div class="alert"><strong>Muestra pequeña:</strong> ${stats.known} con resultado conocido. Con menos de 10, el porcentaje dice poco.</div>` : ""}

    ${renderGoalMap(activeRows, { title: defaultTab === "keeper" ? "Dónde le tiran (no hacia dónde se lanza)" : "Dónde los tira" })}

    ${renderDotHistory(activeRows, (r) => (defaultTab === "keeper" ? r.taker : `${r.home} ${r.home_goals}–${r.away_goals} ${r.away}`))}

    <section class="card">
      <div class="btn-row" style="justify-content:space-between; margin-bottom:0.5rem;">
        <h2 style="margin:0;">Historial (${fmtN(activeRows.length)})</h2>
        <button type="button" class="btn btn-sm" id="btn-dl-person">Descargar CSV</button>
      </div>
      ${renderAttemptsTable(activeRows, 250, `Penaltis de ${person.name}`)}
    </section>

    ${defaultTab === "keeper" ? `<p class="note">${stats.withKeeperDir ? `<strong>Hacia dónde se lanzó el portero</strong> consta en ${fmtN(stats.withKeeperDir)} de ${fmtN(stats.valid)} tiros; está en la página de cada uno.` : `<strong>Hacia dónde se lanzó el portero no consta</strong> en estos tiros.`} La zona del balón no equivale a la estirada.</p>` : ""}
    ${(() => {
      const byName = asTaker.filter((r) => (r.evidence || []).some((ev) => ev.field === "taker" && NAME_BASED_IDENTITY.has(ev.method)));
      if (!byName.length) return "";
      const comps = [...new Set(byName.map((r) => r.competition))].join(", ");
      return `<p class="note"><strong>Identidad por nombre en ${byName.length === asTaker.length ? "todo el historial" : `${fmtN(byName.length)} de ${fmtN(asTaker.length)} penaltis`}</strong> (${esc(comps)}).
        Las fuentes no comparten un identificador de jugador: sus penaltis se han unido por el identificador de una de ellas, por el nombre completo o por el abreviado dentro de cada liga.
        Puede haber algún error con jugadores homónimos; la ficha de cada penalti explica cómo se atribuyó.</p>`;
    })()}
    <p class="note">Identificador de la ficha: <span class="mono">${esc(person.person_id)}</span></p>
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
  // Opens on a pair that did meet: Benzema and Dituro, four times.
  const pick = (list, wanted, usual) => (wanted ? list.find((p) => p.person_id === wanted || (p.former_ids || []).includes(wanted)) : list.find((p) => p.person_id === usual) || list[0]);
  const tObj = pick(takers, params.get("taker"), "OP00361");
  const kObj = pick(keepers, params.get("keeper"), "OP00587");
  const tId = tObj?.person_id || "";
  const kId = kObj?.person_id || "";
  const byName = (list) => [...list].sort((a, b) => a.name.localeCompare(b.name, "es"));
  const missing = [!tObj && `lanzador <span class="mono">${esc(params.get("taker"))}</span>`, !kObj && `portero <span class="mono">${esc(params.get("keeper"))}</span>`].filter(Boolean);

  let comparisonHtml = missing.length
    ? `<div class="alert"><strong>No se puede comparar.</strong> No existe el ${missing.join(" ni el ")}. Elige a alguien de la lista.</div>` : "";
  if (tId && kId) {
    main.innerHTML = `<div class="loading-box">Cargando los penaltis de ${esc(tObj.name)} y ${esc(kObj.name)}…</div>`;
    const [rows, photos] = await whileCurrent(Promise.all([loadEditions([...tObj.editions, ...kObj.editions]), loadPhotos()]));
    const tRows = rows.filter((r) => r.taker_person_id === tId);
    const kRows = rows.filter((r) => r.keeper_person_id === kId);
    const direct = rows.filter((r) => r.taker_person_id === tId && r.keeper_person_id === kId);
    const ts = summarize(tRows);
    const ks = summarize(kRows);

    comparisonHtml = `
      <section class="card">
        <h2>${esc(tObj.name)} contra ${esc(kObj.name)}</h2>
        ${direct.length === 0
          ? `<div class="alert alert-info"><strong>No consta ningún penalti entre ellos.</strong> Los números de abajo son de cada uno contra cualquier rival, no de un duelo entre ellos.</div>`
          : `<p>${direct.length === 1 ? "Un penalti registrado" : `${direct.length} penaltis registrados`} entre ellos.</p>${renderAttemptsTable(direct, 50)}`
        }
      </section>
      <div class="grid grid-2">
        <div class="card">
          ${renderPhoto(tObj, photos[tId])}
          <h3>${esc(tObj.name)} contra cualquier portero</h3>
          <p>${ts.valid} tiros directos válidos · ${ts.goals} goles (${ts.conv ? fmtPct(ts.conv.pct) : "—"}).</p>
          <a class="btn btn-sm" href="#persona/${encodeURIComponent(tId)}?rol=taker">Abrir ficha completa</a>
        </div>
        <div class="card">
          ${renderPhoto(kObj, photos[kId])}
          <h3>${esc(kObj.name)} contra cualquier lanzador</h3>
          <p>${ks.valid} tiros afrontados · ${ks.saves} paradas (${ks.savesConfirmed} conf., ${ks.savesInferred} inf.).</p>
          <a class="btn btn-sm" href="#persona/${encodeURIComponent(kId)}?rol=keeper">Abrir ficha completa</a>
        </div>
      </div>
    `;
  }

  main.innerHTML = `
    <h1>Cara a cara</h1>
    <p class="lead">Elige un lanzador y un portero para ver los penaltis en que se enfrentaron de verdad.</p>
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
  const [candidates, photos] = await whileCurrent(Promise.all([loadEditions(editionsOfEvent(eventKey)), loadPhotos()]));
  const r = candidates.find((x) => x.event_key === eventKey || x.execution_id === eventKey);
  if (!r) {
    renderNotFound("Lanzamiento no encontrado", `No hay ningún penalti con la clave <span class="mono">${esc(eventKey)}</span>.`);
    return;
  }

  const keeperCell = `<span class="with-face">${renderFace(photos[r.keeper_person_id])}<span>${r.keeper_person_id
    ? `<a href="#persona/${encodeURIComponent(r.keeper_person_id)}?rol=keeper">${esc(r.keeper)}</a>`
    : '<span class="muted">No identificado</span>'}<br><span class="muted">${esc(r.defending_team)}</span></span></span>`;
  const zoneCell = r.provider_side
    ? `${SIDE_ES[displaySide(r.provider_side, state.perspective)] || r.provider_side} ${r.height ? `· altura ${(HEIGHT_ES[r.height] || r.height).toLowerCase()}` : ""}${r.target ? ` · ${esc(TARGET_ES[r.target] || r.target)}` : ""}`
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
            <tr><th scope="row">Lanzador</th><td><span class="with-face">${renderFace(photos[r.taker_person_id])}<span>${r.taker_person_id ? `<a href="#persona/${encodeURIComponent(r.taker_person_id)}?rol=taker">${esc(r.taker)}</a>` : esc(r.taker)}<br><span class="muted">${esc(r.team)}</span></span></span></td></tr>
            <tr><th scope="row">Portero</th><td>${keeperCell}</td></tr>
            <tr><th scope="row">Minuto</th><td>${esc(clockText(r))}</td></tr>
            <tr><th scope="row">Resultado</th><td>${outcomeBadge(r.outcome)}</td></tr>
            <tr><th scope="row">Cómo se sabe el portero</th><td>${esc(human(KEEPER_METHOD_ES, r.keeper_method))}</td></tr>
            <tr><th scope="row">Pie</th><td>${r.foot ? (r.foot === "left" ? "Izquierdo" : "Derecho") : `<span class="muted">Sin datos</span>`}</td></tr>
            <tr><th scope="row">Zona del balón</th><td>${zoneCell}</td></tr>
            <tr><th scope="row">Movimiento del portero</th><td>${r.keeper_direction ? `${SIDE_ES[displaySide(r.keeper_direction, state.perspective)]} <span class="muted">(vista del ${state.perspective === "keeper" ? "portero" : "lanzador"})</span>` : `<span class="muted">Sin datos</span>`}</td></tr>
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
