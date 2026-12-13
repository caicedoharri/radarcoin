"""Copia al sitio los activos y el instalador ya verificados del MVP."""

import hashlib
import json
from pathlib import Path
from shutil import copy2

from PIL import Image


SITE = Path(__file__).resolve().parent
ROOT = SITE.parents[1]
BUILD = SITE / "dist"
RELEASE = "Meme-Radar-Setup-1.1.0-x64.exe"
EXPECTED = "71281f397fde0068487229fae3c72c7c38292377401635804f9b6f6b725ce8dc"


def main():
    assets = BUILD / "assets"
    downloads = BUILD / "downloads"
    assets.mkdir(exist_ok=True)
    downloads.mkdir(exist_ok=True)
    logo = ROOT / "app" / "static" / "meme-radar-logo.png"
    copy2(logo, assets / "meme-radar.png")
    with Image.open(logo) as source:
        source.resize((96, 96), Image.Resampling.LANCZOS).save(assets / "radar-icon.png")
    trial = ROOT / "instance" / "radar-verificacion-er2i_bmz"
    with Image.open(trial / "ventana.png") as screen:
        screen.save(assets / "ventana.webp", quality=89, method=6)
    recorded_demo = next((trial / "perfil" / "Exportaciones").glob("meme-radar-demo-*.json"))
    report = json.loads(recorded_demo.read_bytes())
    assert report["mode"] == "demo"
    demo = {
        "mode": "demo", "explanation": report["explanation"],
        "metrics": {key: report["metrics"][key] for key in
                    ("name", "token_program", "supply", "mint_authority", "top10_pct")},
    }
    (assets / "demo.json").write_text(json.dumps(demo, ensure_ascii=False) + "\n", encoding="utf-8")
    binary = (ROOT / "release" / RELEASE).read_bytes()
    fingerprint = hashlib.sha256(binary).hexdigest()
    if fingerprint != EXPECTED:
        raise ValueError("El instalador difiere del ejecutable probado.")
    midpoint = len(binary) // 2
    names = ["windows-x64-1.bin", "windows-x64-2.bin"]
    for name, part in zip(names, (binary[:midpoint], binary[midpoint:]), strict=True):
        (downloads / name).write_bytes(part)
    manifest = {"filename": RELEASE, "bytes": len(binary), "sha256": fingerprint, "parts": names}
    (downloads / "windows.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{RELEASE} verificado · SHA-256 {fingerprint}")


if __name__ == "__main__":
    main()
