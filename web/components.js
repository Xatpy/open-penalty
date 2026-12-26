// Pieces of page used by several views: charts, goal map, table of shots, menus.
import {
  DATA_ROOT, GITHUB_REPO, state, SIDE_ES, HEIGHT_ES, TARGET_ES, OUTCOME_LABELS, esc, outcomeBadge, fmtN, fmtPct, fmtCi, fmtDate, dateHtml, clockText, svgEsc,
  wilson, isDirectValid, displaySide, matchHref, onTarget,
} from "./core.js";

export function leagueSummary(aggs) {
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
  const w = (main?.clientWidth || 720) - 8;
  return Math.round(Math.max(300, Math.min(max, w)));
}

export function renderLeagueDotChart(rows, { caption = "Conversión por liga" } = {}) {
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

export function renderSeasonLineChart(rows, series) {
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

export function bindChartTips(root = document) {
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

// Sides the shots go to, as the current view sees them.
export function sideCounts(rows) {
  const n = { left: 0, center: 0, right: 0, total: 0 };
  for (const r of rows.filter(isDirectValid)) {
    const s = displaySide(r.provider_side, state.perspective);
    if (s) { n[s]++; n.total++; }
  }
  return n;
}

export function renderGoalMap(rows, { title = "Dónde van los tiros", cellFilter = null } = {}) {
  const valid = rows.filter(isDirectValid);
  const n = sideCounts(rows);
  const filterable = cellFilter !== null;
  if (!n.total) {
    // No zone data at all: a short note instead of an empty widget.
    return `<p class="note stack">Ninguna fuente dice a dónde ${valid.length === 1 ? "fue este tiro" : "fueron estos tiros"}. <a href="#datos">Qué temporadas tienen la dirección</a>.</p>`;
  }
  const cells = {};
  let woodwork = 0;
  let offTarget = 0;
  for (const r of valid) {
    if (r.target === "post" || r.outcome === "woodwork") { woodwork++; continue; }
    if (r.target === "out" || r.outcome === "off_target") { offTarget++; continue; }
    const s = displaySide(r.provider_side, state.perspective);
    if (!s || !onTarget(r)) continue;
    const c = (cells[`${r.height || "none"}_${s}`] ||= { total: 0, goals: 0 });
    c.total++;
    if (r.outcome === "goal" || r.outcome === "goal_inferred") c.goals++;
  }

  const sides = ["left", "center", "right"];
  const label = { ...HEIGHT_ES, none: "Altura sin dato" };
  const used = (h) => sides.some((s) => cells[`${h}_${s}`]);
  // Only 2017/18 tells mid-height shots; a row nobody could fill would look like a finding.
  // Shots without a height never enter the 3x3 goal: alone they make three columns, otherwise they go below it.
  const drawn = !used("high") && !used("center") && !used("low") && used("none")
    ? ["none"] : ["high", "center", "low"].filter((h) => h !== "center" || used(h));
  const heights = used("none") && drawn[0] !== "none" ? [...drawn, "none"] : drawn;
  const at = (h, s) => cells[`${h}_${s}`] || { total: 0, goals: 0 };
  const maxCell = Math.max(1, ...Object.values(cells).map((c) => c.total));
  const pct = (k) => Math.round((100 * k) / n.total);
  const top = Math.max(n.left, n.center, n.right);
  const oneShot = n.total === 1;

  const gridHtml = drawn.map((h) => sides.map((s) => {
    const key = `${h}_${s}`;
    const c = at(h, s);
    const alpha = c.total ? 12 + Math.round(45 * (c.total / maxCell)) : 0;
    const activeCls = cellFilter === key ? "active-cell" : "";
    // Only the explorer filters by zone (it passes cellFilter); elsewhere the cell is plain text, not a dead button.
    const [open, close] = !filterable ? ["div", "div"] : [`button type="button" data-goal-cell="${key}" aria-pressed="${cellFilter === key}"
              aria-label="${label[h]} ${SIDE_ES[s]}: ${c.total} tiros, ${c.goals} goles. Filtrar por esta zona"`, "button"];
    return `
      <${open} class="goal-cell ${activeCls}" style="background: color-mix(in srgb, var(--series-1) ${alpha}%, var(--surface));">
        <span class="cell-label">${h === "none" ? "" : `${label[h]} · `}${SIDE_ES[s]}</span>
        <span class="cell-count">${fmtN(c.total)}</span>
        <span class="cell-sub">${c.total ? `${Math.round((100 * c.goals) / c.total)} % gol` : "0 tiros"}</span>
      </${close}>`;
  }).join("")).join("");

  return `
    <section class="card" aria-label="${esc(title)}">
      <div class="card-head">
        <h2>${esc(title)}</h2>
        <div class="btn-row">
          <button type="button" class="btn btn-sm" data-toggle-perspective="taker" aria-pressed="${state.perspective === "taker"}">Vista lanzador</button>
          <button type="button" class="btn btn-sm" data-toggle-perspective="keeper" aria-pressed="${state.perspective === "keeper"}">Vista portero</button>
        </div>
      </div>
      <p class="note">${valid.length === 1 ? "" : `Se sabe la dirección de <strong>${fmtN(n.total)} de ${fmtN(valid.length)}</strong> tiros. `}Izquierda y derecha, ${state.perspective === "taker" ? "vistas por el lanzador" : "vistas por el portero"}.</p>
      <div class="goal-frame-wrap">
        ${oneShot ? "" : `<div class="goal-sides">
          ${sides.map((s) => `<p${n[s] === top ? ' class="top"' : ""}><b>${pct(n[s])}&nbsp;%</b> <span>${SIDE_ES[s]}, ${fmtN(n[s])}</span></p>`).join("")}
        </div>`}
        <div class="goal-posts">
          <div class="goal-grid">${gridHtml}</div>
        </div>
        ${heights.length > drawn.length ? `<p class="goal-out-strip">${sides.filter((s) => cells[`none_${s}`]).map((s) => {
          const c = at("none", s);
          const text = `${SIDE_ES[s]}, sin saber la altura: <strong>${fmtN(c.total)}</strong> (${Math.round((100 * c.goals) / c.total)}&nbsp;% gol)`;
          return filterable ? `<button type="button" class="btn btn-sm" data-goal-cell="none_${s}" aria-pressed="${cellFilter === `none_${s}`}">${text}</button>` : `<span>${text}</span>`;
        }).join(" ")}</p>` : ""}
        ${woodwork || offTarget ? `<p class="goal-out-strip"><span>Al palo: <strong>${fmtN(woodwork)}</strong></span> <span>Fuera: <strong>${fmtN(offTarget)}</strong></span></p>` : ""}
      </div>
      ${!oneShot && n.total < 10 ? '<p class="note">Son pocos tiros: describen lo que pasó, no una costumbre.</p>' : ""}
      ${oneShot ? "" : `<details style="margin-top:0.5rem;">
        <summary class="note">Ver los mismos datos en tabla</summary>
        <div class="table-wrap" role="region" aria-label="Zonas en tabla" tabindex="0" style="margin-top:0.4rem;">
          <table>
            <thead><tr><th scope="col">Altura</th>${sides.map((s) => `<th scope="col">${SIDE_ES[s]}</th>`).join("")}</tr></thead>
            <tbody>
              ${heights.map((h) => `<tr><th scope="row">${label[h]}</th>${sides.map((s) => `<td>${at(h, s).total} (${at(h, s).goals} goles)</td>`).join("")}</tr>`).join("")}
            </tbody>
          </table>
        </div>
      </details>`}
    </section>
  `;
}

export function renderAttemptsTable(rows, limit = 100, caption = "Lanzamientos") {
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
              <td data-label="Partido"><a href="${matchHref(r)}">${esc(r.home)} ${r.home_goals}–${r.away_goals} ${esc(r.away)}</a></td>
              <td data-label="Minuto">${esc(clockText(r))}</td>
              <td data-label="Lanzador">${person(r.taker_person_id, r.taker, "taker")}<div class="muted small">${esc(r.team)}</div></td>
              <td data-label="Portero">${r.keeper_person_id ? person(r.keeper_person_id, r.keeper, "keeper") : `<span class="muted">No identificado</span>`}</td>
              <td data-label="Resultado">${outcomeBadge(r.outcome)}</td>
              <td data-label="Zona">${r.provider_side ? `${SIDE_ES[displaySide(r.provider_side, state.perspective)] || r.provider_side}${r.height ? " · " + (HEIGHT_ES[r.height] || r.height) : ""}${r.target === "post" || r.target === "out" ? `, ${TARGET_ES[r.target]}` : ""}` : `<span class="muted">—</span>`}</td>
              <td data-label="Ficha"><a href="#intento/${encodeURIComponent(r.event_key)}" aria-label="Ver ficha del penalti de ${esc(r.taker)} (${esc(fmtDate(r.local_date))})">Ver ficha</a></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
    ${rows.length > limit ? `<p class="note" style="margin-top:0.6rem;">Se muestran los primeros ${fmtN(limit)} de ${fmtN(rows.length)}. La descarga CSV incluye los ${fmtN(rows.length)}.</p>` : ""}
  `;
}

export function revealCurrent(list) {
  // On a phone the menus scroll sideways: bring the current entry into sight without moving the page.
  const current = list?.querySelector("[aria-current]");
  if (!current) return;
  const box = list.getBoundingClientRect(), item = current.getBoundingClientRect();
  if (item.left < box.left || item.right > box.right) list.scrollLeft += item.left - box.left - (box.width - item.width) / 2;
}

export function bindPerspectiveButtons() {
  document.querySelectorAll("[data-toggle-perspective]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const next = btn.dataset.togglePerspective;
      if (next !== state.perspective) {
        state.perspective = next;
        const y = window.scrollY;
        await state.redraw(); // redraws the page: put the reader back on the same button
        document.querySelector(`[data-toggle-perspective="${next}"]`)?.focus({ preventScroll: true });
        window.scrollTo(0, y);
      }
    });
  });
}

/** The person's photo with its credit, or a neutral outline when there is no free photo. */
export function renderPhoto(person, photo, { report = false } = {}) {
  if (!photo) {
    return `<figure class="photo">
      <svg class="photo-none" viewBox="0 0 120 150" aria-hidden="true" focusable="false">${SILHOUETTE}</svg>
      <figcaption>Sin foto con licencia libre</figcaption>
    </figure>`;
  }
  const license = photo.license_url ? `<a href="${esc(photo.license_url)}" rel="license">${esc(photo.license)}</a>` : esc(photo.license);
  const body = encodeURIComponent(`Ficha: ${person.name} (${person.person_id})\nFoto: ${photo.source_url}\nMotivo: `);
  const wrong = `${GITHUB_REPO}/issues/new?title=${encodeURIComponent(`Foto incorrecta o por retirar: ${person.name}`)}&body=${body}`;
  return `<figure class="photo">
    <img src="${DATA_ROOT}/photos/${encodeURIComponent(photo.file)}" width="${photo.width}" height="${photo.height}" alt="Foto de ${esc(person.name)}" decoding="async">
    <figcaption>${photo.year ? `Foto de ${esc(photo.year)}. ` : ""}<span class="photo-author">${esc(photo.author)}</span> ${license} · <a href="${esc(photo.source_url)}">Commons</a>
      ${report ? `<a class="photo-report" href="${esc(wrong)}">¿No es esta persona?</a>` : ""}</figcaption>
  </figure>`;
}

const SILHOUETTE = '<circle cx="60" cy="56" r="25"/><path d="M12 150c0-34 21-54 48-54s48 20 48 54z"/>';

/** Small round face beside a name (decorative: the name says who it is). Its credit is on the person's page. */
export function renderFace(photo) {
  return photo
    ? `<img class="face" src="${DATA_ROOT}/photos/${encodeURIComponent(photo.file)}" width="44" height="44" alt="" loading="lazy" decoding="async">`
    : `<svg class="face" viewBox="0 10 120 120" aria-hidden="true" focusable="false">${SILHOUETTE}</svg>`;
}

const DOT_KIND = { "badge-goal": "dot-goal", "badge-miss": "dot-miss" };
/** One penalty as a mark: filled for a goal, ring with a cross for a miss, empty ring when not known. */
export function renderDot(outcome, title = "") {
  const cls = DOT_KIND[(OUTCOME_LABELS[outcome] || [])[1]] || "";
  return `<span class="dot ${cls}"${title ? ` title="${esc(title)}"` : ""} aria-hidden="true"></span>`;
}

/** Every penalty of a person in order, grouped by season. The table below holds the same rows as text. */
export function renderDotHistory(rows, rival) {
  if (rows.length < 2) return "";
  const seasons = new Map();
  for (const r of [...rows].sort((a, b) => (a.local_date || "").localeCompare(b.local_date || "") || a.event_key.localeCompare(b.event_key))) {
    if (!seasons.has(r.season)) seasons.set(r.season, []);
    seasons.get(r.season).push(r);
  }
  const unknown = rows.some((r) => !DOT_KIND[(OUTCOME_LABELS[r.outcome] || [])[1]]);
  const label = (o) => (OUTCOME_LABELS[o] || ["Desconocido"])[0];
  return `<section class="card" aria-labelledby="h-dots">
      <h2 id="h-dots">Uno a uno</h2>
      <p class="dot-key"><span>${renderDot("goal")} Gol</span><span>${renderDot("not_scored")} Fallo</span>${unknown ? `<span>${renderDot("unknown")} Otro o desconocido</span>` : ""}</p>
      <dl class="dot-seasons">
        ${[...seasons].map(([season, list]) => {
          const goals = list.filter((r) => /^goal/.test(r.outcome)).length;
          return `<div><dt>${esc(season)}</dt><dd><span class="visually-hidden">${goals} goles de ${list.length}</span>${list.map((r) =>
            renderDot(r.outcome, `${fmtDate(r.local_date)} · ${rival(r)} · ${label(r.outcome)}`)).join("")}</dd></div>`;
        }).join("")}
      </dl>
    </section>`;
}

/** A shoot-out as a scoreboard: one row per team, one mark per kick, each linked to its turn. */
export function renderShootoutBoard(s, hrefOf, currentTurn = 0) {
  const teams = [s.first_team, s.first_team === s.home ? s.away : s.home];
  return `<div class="board">
      ${teams.map((team) => `
        <div class="board-row${team === s.winner ? "" : " board-lost"}">
          <div class="board-team">${esc(team)}${team === s.winner ? '<span class="visually-hidden"> (gana)</span>' : ""}</div>
          <div class="board-score">${s.final_shootout_score[team]}</div>
          <div class="board-kicks">${s.kicks.filter((k) => k.team === team).map((k) => {
            const text = `Turno ${k.global_turn}, ${k.taker}: ${(OUTCOME_LABELS[k.outcome] || ["Desconocido"])[0]}`;
            return `<a href="${esc(hrefOf(k))}" aria-label="${esc(text)}" title="${esc(text)}"${k.global_turn === currentTurn ? ' aria-current="true"' : ""}>${renderDot(k.outcome)}</a>`;
          }).join("")}</div>
        </div>`).join("")}
    </div>`;
}
