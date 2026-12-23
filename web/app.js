// Starts the app and shows the view that matches the address (hash).
import {
  DATA_ROOT, state, esc, fmtN, fetchJson, StaleView, startRender, isCurrent, renderNotFound, parseHash,
} from "./core.js";
import { revealCurrent } from "./components.js";
import { viewInicio, viewExplorar, viewPersona, viewDuelo, viewPartido, viewIntento } from "./views-league.js";
import { viewRankings, viewDatos } from "./views-stats.js";
import { viewTorneos, viewTandas } from "./views-tournaments.js";

let lastRoute = null;
async function router() {
  const id = startRender();
  const { route, arg, params } = parseHash();
  const navRoute = { persona: "explorar", partido: "explorar", intento: "explorar", metodologia: "datos" }[route] || route;
  document.querySelectorAll(".main-nav a").forEach((a) => {
    if (a.dataset.nav === navRoute) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  revealCurrent(document.querySelector(".main-nav ul"));
  try {
    if (route === "explorar") await viewExplorar(params);
    else if (route === "rankings") await viewRankings(params);
    else if (route === "tandas") await viewTandas(params);
    else if (route === "torneos") await viewTorneos(params);
    else if (route === "persona") await viewPersona(arg, params);
    else if (route === "duelo") await viewDuelo(params);
    else if (route === "partido") await viewPartido(arg, params);
    else if (route === "intento") await viewIntento(arg);
    else if (route === "datos" || route === "metodologia") viewDatos();
    else if (route === "inicio") await viewInicio();
    else renderNotFound("Página no encontrada", `La dirección <span class="mono">#${esc(route)}</span> no existe en este archivo.`);
    if (isCurrent(id)) afterRender(route);
  } catch (err) {
    if (err instanceof StaleView || !isCurrent(id)) return;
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
  revealCurrent(main.querySelector(".tabs"));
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

function setupSkipLink() {
  // The app routes on the hash, so the link moves the focus itself instead of changing the address.
  document.getElementById("skip-link").addEventListener("click", (e) => {
    e.preventDefault();
    const main = document.getElementById("main-content");
    main.focus();
    main.scrollIntoView();
  });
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
  state.redraw = router;
  setupThemeToggle();
  setupSkipLink();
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
      banner.textContent = `Demo local · Corte ${manifest.version} · Incluye fuentes de trabajo pendientes de autorización para redistribución masiva (para difusión pública, usar dist/public-site-v1/).`;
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
