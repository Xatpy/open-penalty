// Clicks through the served site like a reader would (Chrome DevTools protocol, no dependencies, Node >= 22).
// Usage: node scripts/check_navigation.mjs <base url> <chrome binary>   (called by scripts/check_web.py)
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const [base, chrome] = process.argv.slice(2);
const profile = fs.mkdtempSync(path.join(os.tmpdir(), "op-nav-"));
const proc = spawn(chrome, ["--headless=new", "--remote-debugging-port=0", "--no-first-run", "--disable-background-networking",
  `--user-data-dir=${profile}`, "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const closed = new Promise((r) => proc.on("exit", r));
const finish = async (code) => {
  proc.kill();
  await closed;
  // Chrome's helper processes may still write to the profile after it exits: leftovers are not a failed check.
  try {
    fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  } catch (err) {
    console.log(`AVISO perfil temporal sin borrar: ${err.code}`);
  }
  process.exit(code);
};
setTimeout(() => { console.log("ERROR tiempo agotado"); finish(2); }, 60000);

const port = await new Promise((r) => {
  let out = "";
  proc.stderr.on("data", (d) => { out += d; const m = /ws:\/\/127\.0\.0\.1:(\d+)/.exec(out); if (m) r(m[1]); });
});
const target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => { ws.onopen = r; });
let seq = 0;
const waiting = new Map();
const requests = [];
const exceptions = [];
ws.onmessage = (e) => {
  const m = JSON.parse(e.data);
  if (m.id) waiting.get(m.id)(m);
  if (m.method === "Network.requestWillBeSent") requests.push(m.params.request.url);
  if (m.method === "Runtime.exceptionThrown") exceptions.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
};
const send = (method, params = {}) => new Promise((r) => { waiting.set(++seq, r); ws.send(JSON.stringify({ id: seq, method, params })); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const js = async (expression) => {
  const { result } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description);
  return result.result.value;
};
const until = async (expression, what) => {
  for (let i = 0; i < 200; i++) {
    if (await js(expression)) return;
    await sleep(50);
  }
  throw new Error(`No ocurre: ${what || expression} · ${await js('location.hash + " · " + document.querySelector("main").innerText.slice(0, 160)')}`);
};
const SETTLED = '!document.querySelector(".loading-box") && !!document.querySelector("main h1")';
const h1 = () => js('document.querySelector("main h1").innerText');
const go = async (hash) => {
  await js(`document.querySelector("main").innerHTML = '<div class="loading-box"></div>'; if (location.hash === ${JSON.stringify(hash)}) location.reload(); else location.hash = ${JSON.stringify(hash)}; 0`);
  await until(SETTLED, `carga de ${hash}`);
};
const equal = (got, want, what) => { if (got !== want) throw new Error(`${what}: «${got}», se esperaba «${want}»`); };
const contains = (got, want, what) => { if (!got.includes(want)) throw new Error(`${what}: «${got}» no contiene «${want}»`); };

const CHECKS = {
  "el enlace de saltar al contenido mueve el foco sin cambiar de página": async () => {
    await go("#rankings");
    await js('document.getElementById("skip-link").click()');
    await sleep(200);
    equal(await js("location.hash"), "#rankings", "dirección");
    equal(await js("document.activeElement.id"), "main-content", "foco");
    contains(await h1(), "Rankings", "título");
  },
  "un partido se abre desde el explorador": async () => {
    await go("#explorar?comp=Serie+A&season=2019%2F20");
    const label = await js('document.querySelector("td[data-label=Partido] a").innerText');
    await js('document.querySelector("td[data-label=Partido] a").click()');
    await until(`${SETTLED} && location.hash.startsWith("#partido/")`);
    equal(await h1(), label, "título del partido");
  },
  "del partido a la ficha del tiro, y de vuelta al partido": async () => {
    await js('document.querySelector("td[data-label=Ficha] a").click()');
    await until(`${SETTLED} && location.hash.startsWith("#intento/")`);
    const label = await js('document.querySelector(".breadcrumb a").innerText');
    await js('document.querySelector(".breadcrumb a").click()');
    await until(`${SETTLED} && location.hash.startsWith("#partido/")`);
    equal(await h1(), label, "título del partido");
  },
  "una persona se abre desde el buscador de inicio": async () => {
    await go("#inicio");
    await js('(() => { const i = document.getElementById("global-search"); i.value = "messi"; i.dispatchEvent(new Event("input")); document.querySelector(".search-hit").click(); })()');
    await until(`${SETTLED} && location.hash.startsWith("#persona/")`);
    contains(await h1(), "Messi", "título");
  },
  "los identificadores antiguos llevan a la ficha actual": async () => {
    const people = await (await fetch(`${base}data/people_index.json`)).json();
    const merged = people.filter((p) => p.former_ids);
    if (!merged.length) throw new Error("ninguna ficha fusionada");
    for (const p of [merged[0], merged.at(-1)]) {
      await go(`#persona/${encodeURIComponent(p.former_ids[0])}`);
      await until(`location.hash === ${JSON.stringify(`#persona/${encodeURIComponent(p.person_id)}`)} && ${SETTLED}`);
      equal(await h1(), p.name, "nombre");
    }
  },
  "la ficha enseña la foto con su autor y licencia, o una silueta": async () => {
    const photos = await (await fetch(`${base}data/people_photos.json`)).json();
    const people = await (await fetch(`${base}data/people_index.json`)).json();
    const [withPhoto, without] = [true, false].map((has) => people.find((p) => Boolean(photos[p.person_id]) === has));
    if (withPhoto) {
      await go(`#persona/${encodeURIComponent(withPhoto.person_id)}`);
      await until('document.querySelector(".photo img")?.naturalWidth > 0');
      contains(await js('document.querySelector(".photo figcaption").textContent'), photos[withPhoto.person_id].license, "crédito");
      contains(await js('document.querySelector(".photo img").alt'), withPhoto.name, "texto alternativo");
    }
    if (without) {
      await go(`#persona/${encodeURIComponent(without.person_id)}`);
      equal(await js('Boolean(document.querySelector(".photo-none")) && !document.querySelector(".photo img")'), true, "silueta");
    }
  },
  "las direcciones que no existen lo dicen": async () => {
    for (const [hash, title] of [["#noexiste", "Página no encontrada"], ["#persona/%", "Persona no encontrada"],
      ["#persona/XX", "Persona no encontrada"], ["#partido/XX", "Partido no encontrado"], ["#intento/XX", "Lanzamiento no encontrado"]]) {
      await go(hash);
      equal(await h1(), title, hash);
    }
    await go("#duelo?taker=XX&keeper=YY");
    const text = await js('document.querySelector("main").innerText');
    contains(text, "No se puede comparar", "duelo");
    if (text.includes("undefined")) throw new Error("duelo con «undefined»");
  },
  "una vista lenta no tapa a la que se abre después": async () => {
    await js("location.reload()");
    await sleep(100);
    await until(SETTLED);
    await js('location.hash = "#rankings?tab=porteros"');
    await sleep(15);
    await js('location.hash = "#datos"');
    await until(`${SETTLED} && document.querySelector("main h1").innerText.startsWith("Datos abiertos")`);
    await sleep(1200);
    contains(await h1(), "Datos abiertos", "título");
  },
  "el ranking de porteros solo divide entre desenlaces conocidos con detalle": async () => {
    const [head, ...lines] = (await (await fetch(`${base}data/attempts.csv`)).text()).trim().split("\n").map((l) => l.replace("\r", "").split(","));
    const col = Object.fromEntries(head.map((name, i) => [name, i]));
    const want = new Map();
    for (const r of lines) {
      const id = r[col.keeper_person_id];
      if (!id || r[col.is_valid] !== "1" || r[col.misses_underrecorded] === "1") continue;
      const t = want.get(id) || { saves: 0, n: 0, unclass: 0 };
      const outcome = r[col.outcome];
      if (/^save/.test(outcome)) t.saves++;
      if (/^(save|goal|woodwork|off_target)/.test(outcome)) t.n++;
      if (/^not_scored/.test(outcome)) t.unclass++;
      want.set(id, t);
    }
    await go("#rankings?tab=porteros&min=8");
    const rows = await js(`[...document.querySelectorAll("main tbody tr")].map((tr) => [decodeURIComponent(tr.querySelector("a").getAttribute("href").split("/")[1].split("?")[0]), ...[...tr.cells].slice(2, 5).map((c) => c.innerText), tr.cells[7].innerText])`);
    if (rows.length !== 40) throw new Error(`${rows.length} filas`);
    for (const [id, n, saves, pct, unclass] of rows) {
      const t = want.get(id);
      equal(`${n} ${saves} ${pct.split(/\s/)[0]} ${parseInt(unclass, 10)}`, `${t.n} ${t.saves} ${(100 * t.saves / t.n).toFixed(1).replace(".", ",")} ${t.unclass}`, id);
    }
  },
  "un tiro o un partido solo descargan las temporadas que necesitan": async () => {
    for (const [hash, most] of [["#intento/es%3A2018%2F19%3A362%3A2", 1], ["#intento/wy%3A178487325", 5]]) {
      await js("location.reload()");
      await sleep(100);
      await until(SETTLED);
      const from = requests.length;
      await go(hash);
      if (hash.includes("es%3A")) {
        await js('document.querySelector(".breadcrumb a").click()');
        await until(`${SETTLED} && location.hash.startsWith("#partido/")`);
        await js("location.reload()");
        await sleep(100);
        await until(SETTLED);
      }
      const files = new Set(requests.slice(from).filter((u) => u.includes("/editions/")));
      if (!files.size || files.size > most) throw new Error(`${hash}: ${files.size} temporadas descargadas`);
    }
  },
  "cambiar la perspectiva conserva el foco": async () => {
    await go("#persona/OP00129");
    await js('(() => { const b = document.querySelector("[data-toggle-perspective=keeper]"); b.focus(); b.click(); })()');
    await until('document.querySelector("[data-toggle-perspective=keeper]")?.getAttribute("aria-pressed") === "true"');
    await sleep(100);
    equal(await js("document.activeElement.dataset.togglePerspective"), "keeper", "foco");
    await js('document.querySelector("[data-toggle-perspective=taker]").click()');
    await until('document.querySelector("[data-toggle-perspective=taker]")?.getAttribute("aria-pressed") === "true"');
  },
  "en el móvil se ve la sección actual del menú": async () => {
    await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    try {
      for (const hash of ["#datos", "#inicio"]) {
        await go(hash);
        const [left, right] = await js('(() => { const b = document.querySelector(".main-nav [aria-current]").getBoundingClientRect(); return [b.left, b.right]; })()');
        if (left < 0 || right > 390) throw new Error(`${hash}: entrada fuera de pantalla (${left}–${right})`);
      }
    } finally {
      await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 900, deviceScaleFactor: 1, mobile: false });
    }
  },
  "los puntos de la ficha y de la tanda cuentan lo mismo que la tabla": async () => {
    await go("#persona/OP00129");
    const [dots, goals, rows, scored] = await js('[document.querySelectorAll(".dot-seasons .dot").length, document.querySelectorAll(".dot-seasons .dot-goal").length, document.querySelectorAll("table.stackable tbody tr").length, document.querySelectorAll("table.stackable .badge-goal").length]');
    equal(`${dots} ${goals}`, `${rows} ${scored}`, "puntos y goles");
    await go("#inicio");
    await js('document.querySelector(".board-kicks a").click()');
    await until(`${SETTLED} && location.hash.startsWith("#tandas?")`);
    equal(await js('document.querySelectorAll(".board-kicks a[aria-current]").length'), 1, "turno marcado");
    equal(await js('document.querySelectorAll(".board-kicks a").length === document.querySelector("[aria-label=\\"Tiros de la tanda\\"] tbody").rows.length'), true, "turnos");
  },
  "la letra propia se carga desde la web": async () => {
    equal(await js('document.fonts.ready.then(() => [...document.fonts].some((f) => f.family.includes("Archivo") && f.status === "loaded"))'), true, "Archivo");
  },
  "ningún enlace interno está roto ni hay tablas anidadas": async () => {
    for (const hash of ["#inicio", "#explorar", "#rankings", "#rankings?tab=porteros", "#rankings?tab=lanzadores", "#persona/OP00129",
      "#tandas", "#torneos", "#duelo", "#datos", "#intento/wy%3A247586643"]) {
      await go(hash);
      const bad = await js(`[...document.querySelectorAll("a[href^='#']")].map((a) => a.getAttribute("href")).filter((h) => /undefined|null|NaN|\\[object/.test(h) || (h.length > 1 && !/^#(main-content|inicio|explorar|rankings|tandas|torneos|duelo|datos|persona\\/.|partido\\/.|intento\\/.)/.test(h)))`);
      if (bad.length) throw new Error(`${hash}: ${bad.slice(0, 3)}`);
      if (await js('document.querySelectorAll("th:not([scope]), .table-wrap:not([tabindex])").length')) throw new Error(`${hash}: tabla sin cabeceras asociadas o sin acceso con teclado`);
      if (await js('document.querySelectorAll("table table").length')) throw new Error(`${hash}: tabla dentro de otra tabla`);
      if (/undefined|NaN|\[object/.test(await js('document.querySelector("main").innerText'))) throw new Error(`${hash}: valor sin resolver en pantalla`);
    }
  },
};

await send("Page.enable");
await send("Network.enable");
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 900, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url: `${base}#inicio` });
await sleep(200);
await until(SETTLED);
let failed = 0;
for (const [name, check] of Object.entries(CHECKS)) {
  try {
    await check();
    if (exceptions.length) throw new Error(`excepción: ${exceptions.splice(0)[0]}`);
    console.log(`OK clic: ${name}`);
  } catch (err) {
    failed++;
    console.log(`ERROR clic: ${name}: ${err.message}`);
  }
}
await finish(failed ? 1 : 0);
