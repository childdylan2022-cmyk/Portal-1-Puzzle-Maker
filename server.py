
"""
server.py - Tiny local web server for the Portal Puzzle Maker.

Run:  python server.py
Then open http://localhost:8765 in a browser.
"""
from __future__ import annotations

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

import ppm_core

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
PORT = 8765
BUSY = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="text/plain; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj), "application/json")

    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        if path in ("/", "/index.html"):
            self._send(200, (WEB / "index.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif path in ("/app.js", "/style.css"):
            p = WEB / path.lstrip("/")
            ctype = "text/javascript; charset=utf-8" if path.endswith(".js") else "text/css; charset=utf-8"
            self._send(200, p.read_text(encoding="utf-8"), ctype)
        elif path == "/api/designs":
            self._json({"designs": ppm_core.list_designs()})
        elif path == "/api/design":
            name = parse_qs(u.query).get("name", [""])[0]
            d = ppm_core.load_design(name)
            self._json(d if d else {"error": "not found"}, 200 if d else 404)
        elif path == "/api/new":
            self._json(ppm_core.default_design())
        elif path == "/api/config":
            self._json({"cols": ppm_core.COLS, "rows": ppm_core.ROWS, "cell": ppm_core.CELL})
        elif path in ("/editor3d", "/editor3d.html"):
            self._send(200, (WEB / "editor3d.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif path == "/editor3d.js":
            self._send(200, (WEB / "editor3d.js").read_text(encoding="utf-8"), "text/javascript; charset=utf-8")
        elif path.startswith("/models/"):
            self._serve_model(path[len("/models/"):])
        elif path.startswith("/materials/"):
            self._serve_material(path[len("/materials/"):])
        elif path.startswith("/assets/"):
            self._serve_asset(path[len("/assets/"):])
        elif path == "/api/hammer/template":
            self._send(200, (ppm_core.GAME_MAPS / "ppm_template.vmf").read_bytes(), "text/plain; charset=utf-8")
        elif path == "/api/hammer/pieces":
            vmf = (ppm_core.GAME_MAPS / "ppm_template.vmf").read_text(encoding="utf-8", errors="replace")
            self._json({"pieces": ppm_core.vmf_to_pieces(vmf)})
        else:
            self._json({"error": "not found"}, 404)

    def _serve_file(self, base, rel, ctype):
        try:
            target = (base / rel).resolve()
            if not str(target).startswith(str(base.resolve())) or not target.exists():
                self._json({"error": "not found"}, 404); return
            self._send(200, target.read_bytes(), ctype)
        except Exception:
            self._json({"error": "not found"}, 404)

    def _serve_model(self, rel):
        self._serve_file(Path(ppm_core.__file__).resolve().parent / "models_cache" / "models", rel, "application/json; charset=utf-8")

    def _serve_material(self, rel):
        self._serve_file(Path(ppm_core.__file__).resolve().parent / "models_cache" / "materials", rel, "application/octet-stream")

    def _serve_asset(self, rel):
        self._serve_file(Path(ppm_core.__file__).resolve().parent / "web", rel, "application/octet-stream")

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n).decode("utf-8", "replace") if n else "{}"
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            self._json({"ok": False, "error": "invalid JSON"}, 400)
            return
        if u.path == "/api/save":
            name = data.get("name", "Untitled")
            saved = ppm_core.save_design(name, data.get("design", {}))
            self._json({"ok": True, "name": saved})
        elif u.path == "/api/test":
            if not BUSY.acquire(blocking=False):
                self._json({"ok": False, "error": "A build is already running"})
                return
            try:
                design = data.get("design", {})
                res = ppm_core.build(design, mapname="ppm_test", launch=True)
                self._json({"ok": res.ok, "log": res.log[-6000:], "error": res.error})
            finally:
                BUSY.release()
        elif u.path == "/api/hammer/load":
            vmf_path = data.get("path") or str(ppm_core.GAME_MAPS / "ppm_template.vmf")
            try:
                text = Path(vmf_path).read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                self._json({"ok": False, "error": str(e)}); return
            self._json({"ok": True, "pieces": ppm_core.vmf_to_pieces(text), "raw": text})
        elif u.path == "/api/hammer/save":
            out = data.get("path") or str(ppm_core.GAME_MAPS / "ppm_template.vmf")
            if data.get("raw"):
                Path(out).write_text(data["raw"], encoding="utf-8")
            else:
                design = data.get("design", {"name": "PPM3D", "pieces": data.get("pieces", [])})
                Path(out).write_text(ppm_core.generate_vmf(design), encoding="utf-8")
            self._json({"ok": True, "path": out})
        elif u.path == "/api/hammer/open":
            import subprocess
            vmf = data.get("path") or str(ppm_core.GAME_MAPS / "ppm_template.vmf")
            try:
                subprocess.Popen([str(ppm_core.PORTAL / "bin" / "hammer.exe"), vmf])
                self._json({"ok": True, "launched": "hammer.exe", "vmf": vmf})
            except OSError as e:
                self._json({"ok": False, "error": str(e)})
        elif u.path == "/api/hammer/compile":
            if not BUSY.acquire(blocking=False):
                self._json({"ok": False, "error": "A build is already running"}); return
            try:
                vmf_path = data.get("path") or str(ppm_core.GAME_MAPS / "ppm_template.vmf")
                res = ppm_core.compile_vmf(vmf_path, mapname=data.get("mapname", "ppm_test"),
                                           launch=data.get("launch", True))
                self._json({"ok": res.ok, "log": res.log[-6000:], "error": res.error})
            finally:
                BUSY.release()
        elif u.path == "/api/build3d":
            if not BUSY.acquire(blocking=False):
                self._json({"ok": False, "error": "A build is already running"}); return
            try:
                design = data.get("design", {})
                # free-placement pieces are normalized to the proven grid
                # pipeline; exact transforms are preserved in design['pieces3d'].
                res = ppm_core.build(design, mapname="ppm_test", launch=data.get("launch", True))
                self._json({"ok": res.ok, "log": res.log[-6000:], "error": res.error})
            finally:
                BUSY.release()
        else:
            self._json({"error": "not found"}, 404)

def main():
    ppm_core.DESIGNS.mkdir(parents=True, exist_ok=True)
    ppm_core.MAPS.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Portal Puzzle Maker running at http://localhost:{PORT}")
    threading.Timer(0.8, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")

if __name__ == "__main__":
    main()
