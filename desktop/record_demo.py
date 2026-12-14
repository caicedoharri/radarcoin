"""Graba la app real con datos en vivo (wallet + mint) y monta el video del kit."""
import base64
import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import mkdtemp

import requests
from PIL import Image, ImageDraw, ImageFont
from websockets.sync.client import connect
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import create_app  # noqa: E402
from desktop.verify import Inspector, poll  # noqa: E402

EDGE = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
WORK = Path(__file__).resolve().parent / "demo-record"
WORK.mkdir(exist_ok=True)
WALLET = "9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM"
MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
DISCOVERY_MINT = "24wV1wB9bQ6oZihAur7A3AGmRwZsQQwfEpCrLEjtpump"
FONT = r"C:\Windows\Fonts\arialbd.ttf"


def caption_frame(source: Path, caption: str, dest: Path):
    img = Image.open(source).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    w, h = img.size
    draw.rectangle([0, h - 64, w, h], fill=(0, 0, 0, 185))
    font = ImageFont.truetype(FONT, 27)
    draw.text((w // 2, h - 32), caption, font=font, fill=(255, 255, 255), anchor="mm")
    img.save(dest)


def main():
    db_path = WORK / "demo.sqlite3"
    if db_path.exists():
        db_path.unlink()
    app = create_app({"DATABASE": str(db_path), "TESTING": True})
    server = make_server("127.0.0.1", 0, app, threaded=True)
    base = f"http://127.0.0.1:{server.server_port}"
    import threading
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    profile = Path(mkdtemp(prefix="edge-record-", dir=ROOT / "instance"))
    marker = profile / "DevToolsActivePort"
    browser = subprocess.Popen(
        [str(EDGE), "--headless=new", "--no-first-run", "--disable-sync",
         "--disable-background-networking", "--disable-extensions",
         "--remote-debugging-port=0", f"--user-data-dir={profile}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    shots = []
    try:
        port = poll(lambda: int(marker.read_text().splitlines()[0]))
        targets = requests.get(f"http://127.0.0.1:{port}/json/list", timeout=5).json()
        tab = next(t for t in targets if t["type"] == "page")
        with connect(tab["webSocketDebuggerUrl"], open_timeout=5, max_size=128 * 1024 * 1024) as ws:
            ui = Inspector(ws, timeout=90)
            ui.call("Page.enable")
            ui.call("Emulation.setDeviceMetricsOverride", width=1280, height=800,
                    deviceScaleFactor=1, mobile=False)

            def snap(name, caption, hold):
                pixels = ui.call("Page.captureScreenshot", format="png")["data"]
                raw = WORK / f"{name}-raw.png"
                raw.write_bytes(base64.b64decode(pixels))
                out = WORK / f"{name}.png"
                caption_frame(raw, caption, out)
                shots.append((out, hold))
                print("captura:", name, caption)

            def goto(path):
                ui.call("Page.navigate", url=base + path)
                assert poll(lambda: ui.js("document.readyState") == "complete", seconds=60)
                time.sleep(1.2)

            goto("/")
            snap("01-home", "MEME RADAR — read-only Solana analyzer", 3)

            goto("/billeteras")
            ui.js(f"document.querySelector('#discover-mint').value = '{DISCOVERY_MINT}';"
                  "document.querySelector('#discover-mint').form.submit()")
            assert poll(lambda: ui.js(
                "document.readyState === 'complete' && document.body.innerText.includes('Grupo A')"), seconds=240)
            ui.js("[...document.querySelectorAll('h3')].find(h => h.textContent.includes('Grupo A'))"
                  "?.scrollIntoView({block: 'start'})")
            time.sleep(1.5)
            snap("02-discovery", "Discovery: top holders scored & grouped by shared tokens", 7)

            goto("/billeteras")
            ui.js(f"document.querySelector('#addresses').value = '{WALLET}';"
                  "document.querySelector('#addresses').form.submit()")
            assert poll(lambda: ui.js(
                "document.readyState === 'complete' && document.body.innerText.includes('9000003')"), seconds=90)
            ui.js("document.querySelector('.wallet-result')?.scrollIntoView({block: 'start'})")
            time.sleep(1.5)
            snap("02-wallet", "Real wallet: SOL + token balances from Solana", 6)

            for attempt in range(3):
                goto("/")
                ui.js(f"document.querySelector('#mint').value = '{MINT}';"
                      "document.querySelector('#mint').form.submit()")
                try:
                    assert poll(lambda: ui.js(
                        "document.readyState === 'complete' && location.pathname.includes('/informe/')"
                        "&& document.body.innerText.includes('EPjFWdd5')"), seconds=75)
                    break
                except TimeoutError:
                    print(f"mint intento {attempt + 1} sin informe (RPC limitado); reintentando…")
                    if attempt == 2:
                        raise
            time.sleep(1.5)
            snap("03-mint", "Real mint: supply & authorities with sources", 6)

            goto("/historial")
            snap("04-history", "History saved locally · Export JSON / CSV", 4)

        total = sum(hold for _path, hold in shots)
        list_path = WORK / "frames.txt"
        lines = []
        for path, hold in shots:
            lines.append(f"file '{path.resolve().as_posix()}'")
            lines.append(f"duration {hold}")
        lines.append(f"file '{shots[-1][0].resolve().as_posix()}'")
        list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        out = ROOT / "X-TELEGRAM-KIT" / "03-video-demo-app.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
             "-vf", f"fade=t=in:st=0:d=0.5,fade=t=out:st={total - 0.8}:d=0.8",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
            check=True, capture_output=True, text=True,
        )
        print("video:", out, out.stat().st_size, "bytes, duracion aprox", total, "s")
    finally:
        if browser.poll() is None:
            browser.terminate()
        browser.wait(timeout=10)
        server.shutdown()


if __name__ == "__main__":
    main()
