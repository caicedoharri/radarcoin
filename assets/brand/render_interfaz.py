"""Renderiza la vista de interfaz del nuevo diseño a 1164 × 811 px."""

import base64
import os
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp
from time import sleep

import requests
from PIL import Image
from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from desktop.verify import Inspector, poll  # noqa: E402

BRAND = ROOT / "assets" / "brand"
OUTPUT = BRAND / "interfaz.png"
WEBP = BRAND / "ventana.webp"


def main():
    edge = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
    profile = Path(mkdtemp(prefix="edge-render-", dir=ROOT / "instance"))
    marker = profile / "DevToolsActivePort"
    browser = subprocess.Popen(
        [str(edge), "--headless=new", "--no-first-run", "--disable-sync",
         "--disable-background-networking", "--disable-extensions",
         "--remote-debugging-port=0", f"--user-data-dir={profile}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        port = poll(lambda: int(marker.read_text().splitlines()[0]))
        client = requests.Session()
        client.trust_env = False
        targets = client.get(f"http://127.0.0.1:{port}/json/list", timeout=5).json()
        tab = next(target for target in targets if target["type"] == "page")
        with connect(tab["webSocketDebuggerUrl"], open_timeout=5) as ws:
            ui = Inspector(ws)
            ui.call("Page.enable")
            ui.call("Emulation.setDeviceMetricsOverride", width=1164, height=811,
                    deviceScaleFactor=1, mobile=False)
            ui.call("Page.navigate", url=(BRAND / "interfaz.html").as_uri())
            assert poll(lambda: ui.js("document.readyState") == "complete")
            sleep(0.4)
            pixels = ui.call("Page.captureScreenshot", format="png")["data"]
            OUTPUT.write_bytes(base64.b64decode(pixels))
    finally:
        if browser.poll() is None:
            browser.terminate()
        browser.wait(timeout=10)

    with Image.open(OUTPUT) as image:
        assert image.size == (1164, 811), image.size
        image.convert("RGB").save(WEBP, quality=92, method=6)
    print(f"Interfaz renderizada: {OUTPUT.name} y {WEBP.name}")


if __name__ == "__main__":
    main()
