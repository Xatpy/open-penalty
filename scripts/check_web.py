"""Browser tests over the actual release: 14 routes and a click-through. No external server."""
import functools
import http.server
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

SITE = Path(sys.argv[1] if len(sys.argv) > 1 else "dist/public-site-v1").resolve()
CHROME = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROUTES = {
    "inicio": "La última tanda",
    "explorar?comp=LaLiga&season=2017%2F18": "LaLiga 2017/18</h1>",
    "rankings?tab=porteros": "Los porteros que más paran",
    "rankings": "Las cinco grandes ligas",
    "explorar?comp=Serie%20A&season=2019%2F20": "Serie A 2019/20</h1>",
    "tandas": "Por torneo",
    "tandas?comp=UEFA%20Euro%201976": "Turno 1 de 9",
    "tandas?torneo=Mundial%20femenino": "Mundial femenino 2023",
    "tandas?id=wc2018%3A2058004&turn=2": "Turno 2",
    "torneos?comp=Mundial%202018&fase=eliminatoria": "Penaltis en los torneos",
    "persona/OP00129": "Messi",
    "intento/wy%3A247586643": "Movimiento del portero",
    "duelo": "Karim Benzema contra Matías Dituro",
    "datos": "Cobertura por competición y temporada",
}


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        if self.path != "/favicon.ico":
            errors.append((self.path, code))
        super().send_error(code, message, explain)


errors = []
if not (SITE / "release_checksums.json").is_file():
    raise SystemExit("Falta la distribución pública")
with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=SITE)) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for index, (route, marker) in enumerate(ROUTES.items()):
                url = f"http://127.0.0.1:{server.server_port}/#{route}"
                size = "390,844" if index % 2 else "1366,920"
                run = subprocess.run([CHROME, "--headless", "--no-first-run", "--disable-background-networking",
                                      f"--user-data-dir={tmp}", f"--window-size={size}", "--virtual-time-budget=5000",
                                      "--dump-dom", url], capture_output=True, text=True, timeout=30)
                if run.returncode or marker not in run.stdout or "Error al cargar" in run.stdout or errors:
                    raise SystemExit(f"Error en {route}, falta {marker}, HTTP {errors}, {run.stderr[-300:]}")
                print(f"OK {route} ({size})", flush=True)
        subprocess.run(["node", str(Path(__file__).with_name("check_navigation.mjs")),
                        f"http://127.0.0.1:{server.server_port}/", CHROME], check=True, timeout=90)
        if errors:
            raise SystemExit(f"Error HTTP al navegar: {errors}")
    finally:
        server.shutdown()
