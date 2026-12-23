// Shoot-outs and in-match tournament penalties.
import {
  DATA_ROOT, state, SIDE_ES, HEIGHT_ES, esc, outcomeBadge, fmtN, fmtPct, fmtCi, dateHtml, clockText,
  KEEPER_METHOD_ES, human, wilson, displaySide, fetchOptional, whileCurrent, renderNotFound,
} from "./core.js";
import { renderGoalMap, bindPerspectiveButtons } from "./components.js";

export async function viewTorneos(params) {
  const main = document.getElementById("main-content");
  state.tournamentPenalties ||= await whileCurrent(fetchOptional(`${DATA_ROOT}/tournament_penalties.json`));
  if (!state.tournamentPenalties) {
    renderNotFound("Penaltis de torneos no disponibles", "Este paquete no incluye la colección de penaltis en juego de torneos.");
    return;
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
      <div class="table-wrap" role="region" aria-label="Penaltis en juego de torneos" tabindex="0">
        <table>
          <thead>
            <tr><th scope="col">Fecha</th><th scope="col">Torneo y fase</th><th scope="col">Partido</th><th scope="col">Reloj</th><th scope="col">Lanzador</th><th scope="col">Portero</th><th scope="col">Resultado</th><th scope="col">Zona</th></tr>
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

export async function viewTandas(params) {
  const main = document.getElementById("main-content");
  state.shootouts ||= await whileCurrent(fetchOptional(`${DATA_ROOT}/shootouts_all.json`));
  state.shootouts ||= await whileCurrent(fetchOptional(`${DATA_ROOT}/shootouts_wc2018.json`));
  if (!state.shootouts) {
    renderNotFound("Tandas no disponibles", "Este paquete no incluye la colección de tandas.");
    return;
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
                <td class="num" data-label="Gana el 1.º">${r.fw}/${r.n} <span class="muted">(${r.n ? Math.round((100 * r.fw) / r.n) : 0} %)</span></td>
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
            <tr><th scope="row">Torneo y fase</th><td><strong>${esc(s.competition || "Mundial 2018")}</strong> · ${esc(s.stage || "Eliminatoria")} · ${dateHtml(s.local_date)}</td></tr>
            <tr><th scope="row">Partido</th><td>${esc(s.match_label)} ${s.reference_url ? `· <a href="${esc(s.reference_url)}" target="_blank" rel="noopener noreferrer">Referencia ↗</a>` : ""}</td></tr>
            <tr><th scope="row">Lanzador</th><td><strong>${esc(kick.taker)}</strong> (${esc(kick.team)}, tiro #${kick.team_ordinal} de su equipo)</td></tr>
            <tr><th scope="row">Portero</th><td><strong>${esc(kick.keeper || "Desconocido")}</strong> (${esc(kick.defending_team)}) <span class="muted">· ${esc(human(KEEPER_METHOD_ES, kick.keeper_method))}</span></td></tr>
            <tr><th scope="row">Marcador tanda</th><td>Antes: <span class="num-inline">${esc(kick.score_before)}</span> → después: <strong class="num-inline">${esc(kick.score_after)}</strong> ${kick.decided_here ? `<span class="badge badge-info">Decide la tanda</span>` : ""}</td></tr>
            <tr><th scope="row">Desenlace</th><td>${outcomeBadge(kick.outcome)}${kick.note ? ` · <span class="muted">${esc(kick.note)}</span>` : ""}${kick.foot ? ` · Pie: ${kick.foot === "left" ? "Izquierdo" : "Derecho"}` : ""}</td></tr>
            <tr><th scope="row">Zona reportada</th><td>${kick.provider_side ? `${SIDE_ES[displaySide(kick.provider_side, state.perspective)] || kick.provider_side} · Altura: ${HEIGHT_ES[kick.height] || kick.height} · Destino: ${esc(kick.target || "—")}` : `<span class="muted">Sin datos de zona (disponible en Euro 2016 y Mundial 2018 CC BY 4.0)</span>`}</td></tr>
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
      <div class="table-wrap" role="region" aria-label="Tiros de la tanda" tabindex="0">
        <table>
          <thead><tr><th scope="col">Turno</th><th scope="col">Ronda</th><th scope="col">Equipo</th><th scope="col">Lanzador</th><th scope="col">Portero</th><th scope="col">Antes → Después</th><th scope="col">Resultado</th><th scope="col">Detalle / Zona</th></tr></thead>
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
