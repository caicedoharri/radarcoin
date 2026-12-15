"""Revisa la página y la descarga en Chromium, en un servidor temporal local."""

import base64
import functools
import hashlib
import json
import os
import subprocess
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import mkdtemp
from threading import Thread

import requests
from websockets.sync.client import connect


SITE = Path(__file__).resolve().parent
ROOT = SITE.parents[1]
sys.path.insert(0, str(ROOT))
from desktop.verify import Inspector, poll  # noqa: E402


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


def main():
    work = Path(mkdtemp(prefix="radar-web-qa-", dir=ROOT / "instance"))
    print(f"Evidencia local: {work}", flush=True)
    downloads = work / "descargas"
    downloads.mkdir()
    handler = functools.partial(QuietHandler, directory=SITE / "dist")
    edge = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, requests.Session() as client:
        client.trust_env = False
        job = Thread(target=server.serve_forever, daemon=True)
        job.start()
        url = f"http://127.0.0.1:{server.server_port}/"
        assert client.get(url, timeout=5).ok
        with (work / "navegador.log").open("wb") as browser_log:
            profile = work / "edge"
            browser = subprocess.Popen(
                [str(edge), "--headless=new", "--no-first-run", "--disable-sync", "--disable-background-networking",
                 "--disable-extensions", "--remote-debugging-port=0", f"--user-data-dir={profile}", "about:blank"],
                stdout=browser_log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            try:
                marker = profile / "DevToolsActivePort"
                port = poll(lambda: int(marker.read_text().splitlines()[0]))
                targets = client.get(f"http://127.0.0.1:{port}/json/list", timeout=5).json()
                tab = next(target for target in targets if target["type"] == "page")
                with connect(tab["webSocketDebuggerUrl"], open_timeout=5, max_size=64 * 1024 * 1024) as ws:
                    check(Inspector(ws), url, work, downloads)
            finally:
                if browser.poll() is None:
                    browser.terminate()
                browser.wait(timeout=10)
                server.shutdown()
                job.join(timeout=3)


def check(ui, url, work, downloads):
    ui.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
    ui.call("Emulation.setDeviceMetricsOverride", width=1440, height=1024, deviceScaleFactor=1, mobile=False)
    ui.call("Page.navigate", url=url)
    assert poll(lambda: ui.js("document.querySelector('#report-name')?.textContent === 'Cosmic Duckling' && !!document.querySelector('#report-metrics dd')"))
    assert poll(lambda: ui.js("document.querySelector('.hero-main-img')?.naturalWidth === 1920"))
    assert poll(lambda: ui.js("document.querySelector('.product-shot img')?.naturalWidth === 900"))
    assert ui.js("document.documentElement.scrollWidth <= window.innerWidth")
    screenshot(ui, work / "escritorio.png")

    ui.call("Emulation.setDeviceMetricsOverride", width=1024, height=900, deviceScaleFactor=1, mobile=False)
    assert poll(lambda: ui.js(
        "document.documentElement.scrollWidth <= window.innerWidth"
        " && [...document.querySelectorAll('.hero .actions .action')]"
        ".every((button) => button.getBoundingClientRect().height < 70)"
    ))
    screenshot(ui, work / "portatil.png")

    ui.call("DOM.enable")
    document = ui.call("DOM.getDocument")["root"]["nodeId"]
    field = ui.call("DOM.querySelector", nodeId=document, selector="#report-file")["nodeId"]
    ui.call("DOM.setFileInputFiles", nodeId=field, files=[str(SITE / "dist" / "assets" / "demo.json")])
    assert poll(lambda: ui.js("document.querySelector('#report-note').textContent.startsWith('File opened')"))
    ui.js("document.querySelector('#reset-demo').click()")
    assert poll(lambda: ui.js("document.querySelector('#report-note').textContent.includes('simulated')"))
    ui.js("const live = document.querySelector('#live-address'); live.value = 'not-a-solana-address';"
          " document.querySelector('#live-check-button').click()")
    assert poll(lambda: ui.js("document.querySelector('#report-note').textContent.includes('valid Solana address')"))
    assert poll(lambda: ui.js(
        "document.querySelector('#github-download-row')?.hidden === false"
        " && document.querySelector('#github-release-link')?.href.includes('caicedoharri/radarcoin/releases')"))

    ui.call("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(downloads))
    ui.js("document.querySelector('#download-button').click()")
    assert poll(lambda: ui.js("document.querySelector('#download-status').textContent.startsWith('SHA-256 verified')"))
    manifest = json.loads((SITE / "dist" / "downloads" / "windows.json").read_bytes())
    downloaded = poll(lambda: next(downloads.glob(manifest["filename"]), None)
                      if (downloads / manifest["filename"]).is_file() else None)
    assert downloaded.name == manifest["filename"]
    assert hashlib.sha256(downloaded.read_bytes()).hexdigest() == manifest["sha256"]

    for width, name in ((390, "movil"), (360, "movil-360"), (320, "movil-320")):
        ui.call("Emulation.setDeviceMetricsOverride", width=width, height=844, deviceScaleFactor=1, mobile=True)
        ui.js("window.scrollTo({top: 0, behavior: 'instant'})")
        assert poll(lambda: ui.js(
            "document.documentElement.scrollWidth <= window.innerWidth"
            " && [...document.querySelectorAll('.top-inner > *, nav a')].every((element) => {"
            " const box = element.getBoundingClientRect();"
            " return box.left >= 0 && box.right <= window.innerWidth; })"
        ))
        screenshot(ui, work / f"{name}.png")

    ui.call("Emulation.setDeviceMetricsOverride", width=1440, height=1024, deviceScaleFactor=1, mobile=False)
    ui.call("Page.navigate", url=url + "es/")
    assert poll(lambda: ui.js(
        "document.documentElement.lang === 'es'"
        " && document.querySelector('#headline')?.textContent.includes('DATOS ANTES')"
        " && document.querySelector('#report-name')?.textContent === 'Patito Cósmico'"
        " && document.querySelector('.hero-main-img')?.naturalWidth === 1920"
        " && document.documentElement.scrollWidth <= window.innerWidth"
    ))
    screenshot(ui, work / "escritorio-es.png")
    print("Chromium: escritorio, portátil, móvil, demo, importación local y descarga EXE verificados.", flush=True)


def screenshot(ui, target):
    pixels = ui.call("Page.captureScreenshot", format="png")["data"]
    target.write_bytes(base64.b64decode(pixels))


if __name__ == "__main__":
    main()
