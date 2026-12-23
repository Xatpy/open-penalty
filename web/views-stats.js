// Rankings and data page.
import {
  DATA_ROOT, state, esc, fmtN, fmtPct, fmtCi, wilson, isDirectValid, whileCurrent, loadAllRecords,
} from "./core.js";
import { leagueSummary, renderLeagueDotChart, renderSeasonLineChart, bindChartTips } from "./components.js";

export async function viewRankings(params) {
  const main = document.getElementById("main-content");
  main.innerHTML = `<div class="loading-box">Calculando rankings y comparativa…</div>`;
  const all = await whileCurrent(loadAllRecords());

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
    // A miss that may or may not have been a save cannot count against the keeper: it stays out of n.
    .map((k) => ({ ...k, faced: k.n, n: k.n - k.unclass }))
    .filter((k) => k.n >= minN)
    .map((k) => ({
      ...k,
      wSave: wilson(k.saves, k.n),
      wSaveOnTarget: wilson(k.saves, k.goals + k.saves),
      savePct: (100 * k.saves) / k.n,
      // What it would be if none, or all, of the unclassified misses were saves.
      low: (100 * k.saves) / k.faced,
      high: (100 * (k.saves + k.unclass)) / k.faced,
    }))
    .sort((a, b) => b.savePct - a.savePct || b.saves - a.saves || a.name.localeCompare(b.name))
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
                <th scope="col">Temporada</th>
                <th scope="col" class="num">LaLiga goles / tiros</th>
                <th scope="col" class="num">LaLiga</th>
                <th scope="col">Paradas / madera / fuera</th>
                <th scope="col" class="num">Premier goles / tiros</th>
                <th scope="col" class="num">Premier</th>
                <th scope="col">Paradas / madera / fuera</th>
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
            Paradas, confirmadas o inferidas, entre los tiros cuyo desenlace se conoce con detalle: gol, parada, palo o fuera.
            En LaLiga 2018–2023 hay fallos que no se sabe si fueron parada, palo o fuera. No entran en el porcentaje: están en «Sin desglose», y al lado se indica entre qué valores quedaría si ninguno o todos fueran paradas.
            Con menos de 10 tiros, el orden puede cambiar mucho con un solo resultado.
          </p>
          <div class="table-wrap" role="region" aria-label="Ranking de porteros" tabindex="0">
            <table>
              <thead>
                <tr>
                  <th scope="col">#</th><th scope="col">Portero</th><th scope="col">Tiros (n)</th><th scope="col">Paradas</th><th scope="col">% Paradas (IC 95 %)</th>
                  <th scope="col">% vs Goles+Par.</th><th scope="col">Mad/Fue</th><th scope="col">Sin desglose</th><th scope="col">Ligas</th>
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
                    <td>${k.unclass ? `<span class="badge badge-warn">${k.unclass}</span> <span class="muted num-inline">${fmtCi({ low: k.low.toFixed(1), high: k.high.toFixed(1) })}</span>` : `<span class="muted">0</span>`}</td>
                    <td class="muted">${esc([...k.comps].sort().join(", "))}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        ` : `
          <h2>Top lanzadores por % de conversión (n ≥ ${minN})</h2>
          <p class="note">Solo cuentan las temporadas en que la fuente registra también los fallos (${underrecorded.size} temporadas antiguas excluidas). Las fichas de Premier League 2002–2017, Bundesliga, Serie A y Ligue 1 se han unido por nombre.</p>
          <div class="table-wrap" role="region" aria-label="Ranking de lanzadores" tabindex="0">
            <table>
              <thead>
                <tr><th scope="col">#</th><th scope="col">Lanzador</th><th scope="col">Tiros (n)</th><th scope="col">Goles</th><th scope="col">Fallos</th><th scope="col">% Conversión (IC 95 %)</th><th scope="col">Ligas</th></tr>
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

export function viewDatos() {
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
      <div class="table-wrap" role="region" aria-label="Cobertura por competición y temporada" tabindex="0">
        <table>
          <thead>
            <tr>
              <th scope="col">Competición</th><th scope="col">Temporada</th><th scope="col">Partidos</th><th scope="col">Con eventos</th>
              <th scope="col">Marcador completo</th><th scope="col">Penaltis</th><th scope="col">Goles (incl. inf.)</th><th scope="col">Con portero</th><th scope="col">Con zona</th>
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
