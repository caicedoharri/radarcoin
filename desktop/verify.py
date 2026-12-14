"""Install and exercise the real Windows executable in an isolated profile."""

import base64
import csv
import io
import json
import os
import socket
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp
from time import monotonic, sleep

import requests
from websockets.sync.client import connect


ROOT = Path(__file__).resolve().parents[1]


def poll(read, seconds=18):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        try:
            result = read()
            if result:
                return result
        except (OSError, requests.RequestException, ValueError):
            pass
        sleep(0.2)
    raise TimeoutError("El proceso no llegó al estado esperado.")


def debug_port():
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        return reserved.getsockname()[1]


class Inspector:
    def __init__(self, socket, timeout=5):
        self.socket = socket
        self.sequence = 0
        self.timeout = timeout

    def call(self, method, **params):
        self.sequence += 1
        self.socket.send(json.dumps({"id": self.sequence, "method": method, "params": params}))
        while True:
            message = json.loads(self.socket.recv(timeout=self.timeout))
            if message.get("id") != self.sequence:
                continue
            if "error" in message:
                raise RuntimeError(message["error"])
            return message["result"]

    def js(self, expression):
        result = self.call("Runtime.evaluate", expression=expression, returnByValue=True, userGesture=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return result["result"].get("value")

    def click(self, selector):
        x, y = self.js(
            "(() => { const e = document.querySelector(" + json.dumps(selector) + "); "
            "e.scrollIntoView({block: 'center'}); const r = e.getBoundingClientRect(); "
            "return [r.x + r.width / 2, r.y + r.height / 2]; })()"
        )
        self.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=1)
        self.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=1)


def inspect_window(exe, profile, http, work, first):
    port = debug_port()
    environment = {**os.environ, "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": f"--remote-debugging-port={port}"}
    process = subprocess.Popen([str(exe), "--profile", str(profile)], env=environment, cwd=exe.parent)

    def target():
        if process.poll() is not None:
            raise RuntimeError(f"La ventana de escritorio terminó con {process.returncode}.")
        res = http.get(f"http://127.0.0.1:{port}/json/list", timeout=1)
        return next((tab for tab in res.json() if tab["type"] == "page" and tab["url"].startswith("http://127.")), None)

    try:
        tab = poll(target, seconds=25)
        base = tab["url"].rstrip("/")
        with connect(tab["webSocketDebuggerUrl"], open_timeout=5) as ws:
            ui = Inspector(ws)
            assert poll(lambda: ui.js(
                "(() => { const art = document.querySelector('.radar-art'); "
                "return art?.naturalWidth === 1024 && art?.naturalHeight === 1024; })()"
            ))
            assert ui.js("getComputedStyle(document.body).backgroundColor") == "rgb(12, 20, 29)"
            assert ui.js("document.documentElement.scrollWidth === document.documentElement.clientWidth")
            if not first:
                ui.js("""document.querySelector('.navigation a[href="/historial"]').click()""")
                assert poll(lambda: ui.js("""location.pathname === '/historial' && !!document.querySelector('a[href^="/informe/"]')"""))
                return {"persistencia_en_ventana": True}

            work.joinpath("ventana.png").write_bytes(base64.b64decode(ui.call("Page.captureScreenshot", format="png")["data"]))
            ui.js("document.querySelector('.demo-panel button').click()")
            assert poll(lambda: ui.js("!!document.querySelector('.demo-notice')"))
            work.joinpath("informe.png").write_bytes(base64.b64decode(ui.call("Page.captureScreenshot", format="png")["data"]))
            report_path = ui.js("location.pathname")
            links = ui.js("[...document.querySelectorAll('.export-actions a')].map(a => a.getAttribute('href'))")
            assert len(links) == 2
            json_report = http.get(base + report_path + "/exportar/json", timeout=4)
            assert json_report.ok and json_report.json()["mode"] == "demo"
            csv_report = http.get(base + report_path + "/exportar/csv", timeout=4)
            csvrows = list(csv.DictReader(io.StringIO(csv_report.content.decode("utf-8-sig"))))
            assert csv_report.ok and csvrows and all(row["modo"] == "demo" for row in csvrows)
            assert "attachment" in json_report.headers["Content-Disposition"]
            assert "attachment" in csv_report.headers["Content-Disposition"]

            downloads = profile / "Exportaciones"
            ui.click('.export-actions a[href$="/json"]')
            assert poll(lambda: list(downloads.glob("*.json")))
            ui.click('.export-actions a[href$="/csv"]')
            assert poll(lambda: list(downloads.glob("*.csv")))
            assert json.loads(next(downloads.glob("*.json")).read_text(encoding="utf-8"))["id"] == json_report.json()["id"]
            ui.js("""document.querySelector('.navigation a[href="/billeteras"]').click()""")
            assert poll(lambda: ui.js("location.pathname === '/billeteras' && !!document.querySelector('form')"))
            work.joinpath("billeteras.png").write_bytes(base64.b64decode(ui.call("Page.captureScreenshot", format="png")["data"]))
            ui.js("""document.querySelector('.navigation a[href="/acceso"]').click()""")
            assert poll(lambda: ui.js("location.pathname === '/acceso' && !!document.querySelector('#access-state-title')"))
            ui.js("""document.querySelector('.navigation a[href="/historial"]').click()""")
            assert poll(lambda: ui.js("""location.pathname === '/historial' && !!document.querySelector('a[href^="/informe/"]')"""))
            return {"logo": "1024×1024", "informe_demo": json_report.json()["id"],
                    "filas_csv": len(csvrows), "descargas_en_ventana": 2, "billeteras": True, "historial": True}
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)
        poll(lambda: not list(profile.glob("session-*.port")), seconds=8)


def main(path):
    work = Path(mkdtemp(prefix="radar-verificacion-", dir=ROOT / "instance"))
    print(f"Evidencia local: {work}", flush=True)
    profile = work / "perfil"
    installed = work / "Programs" / "Meme Radar"
    setup = path.resolve()
    options = ["--qa", str(work), "--silent"]
    subprocess.run([str(setup), *options], timeout=120, check=True)
    exe = installed / "Meme Radar.exe"
    assert exe.is_file() and (installed / "runtime" / "python312.dll").is_file()
    assert not (installed / ".env").exists() and not (installed / "instance").exists()
    with requests.Session() as http:
        http.trust_env = False
        details = inspect_window(exe, profile, http, work, first=True)
        inspect_window(exe, profile, http, work, first=False)
    subprocess.run([str(work / "Meme Radar" / "Mantenimiento.exe"), *options], timeout=60, check=True)
    assert not installed.exists()
    with sqlite3.connect(profile / "meme-radar.sqlite3") as connection:
        assert connection.execute("SELECT COUNT(*) FROM reports WHERE mode = 'demo'").fetchone() == (1,)
    print(json.dumps({**details, "instalado": True, "persistencia_al_reabrir": True,
                      "desinstalado": True, "datos_conservados": True}, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
