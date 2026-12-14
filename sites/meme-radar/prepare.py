"""Copia al sitio los activos y el instalador ya verificados del MVP."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from shutil import copy2

from PIL import Image


SITE = Path(__file__).resolve().parent
ROOT = SITE.parents[1]
BUILD = SITE / "dist"
BRAND = ROOT / "assets" / "brand"
def main(executable, capture):
    assets = BUILD / "assets"
    downloads = BUILD / "downloads"
    assets.mkdir(exist_ok=True)
    downloads.mkdir(exist_ok=True)
    for name in ("hero.jpg", "logo.png", "og.jpg", "kit-marca.zip"):
        copy2(BRAND / name, assets / name)
    copy2(ROOT / "release" / "Meme-Radar-Demo-Windows.mp4", assets / "demo-windows.mp4")
    with Image.open(BRAND / "logo-badge.png") as badge:
        badge.resize((64, 64), Image.Resampling.LANCZOS).save(assets / "favicon.png")
    with Image.open(capture) as screen:
        screen.resize((900, round(screen.height * 900 / screen.width)), Image.Resampling.LANCZOS).save(
            assets / "ventana.webp", quality=86
        )
    version = "1.2.1"  # El archivo se distribuye como RadarCoin.exe; la versión vive en windows.json.
    if executable.name != "RadarCoin.exe":
        raise ValueError("El archivo debe llamarse RadarCoin.exe.")
    binary = executable.read_bytes()
    if binary[:2] != b"MZ":
        raise ValueError("El archivo indicado no es un ejecutable de Windows.")
    fingerprint = hashlib.sha256(binary).hexdigest()
    copy2(executable, downloads / executable.name)
    manifest = {"filename": executable.name, "version": version, "bytes": len(binary),
                "sha256": fingerprint}
    (downloads / "windows.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    size = f"{len(binary) / 2**20:.1f}" + " MiB"
    html = BUILD / "index.html"
    source = html.read_text(encoding="utf-8")
    source = re.sub(r'href="downloads/[^"]+\.exe"',
                    f'href="downloads/{executable.name}"', source)
    values = {
        "installer-platform": f"Windows x64 · Version {version} · Free basic access",
        "installer-size": f"({size})",
        "download-status": f"{size} · SHA-256 is verified before saving.",
        "installer-hash": fingerprint,
        "installer-meta": f"Windows x64 · v{version} · No sign-up",
    }
    for identifier, value in values.items():
        source, count = re.subn(rf'(id="{identifier}"[^>]*>)[^<]*(<)', rf"\g<1>{value}\g<2>", source)
        if count != 1:
            raise ValueError(f"No se encontró una sola etiqueta para {identifier}.")
    source = re.sub(r"virustotal\.com/gui/search/[a-f0-9]{64}",
                    f"virustotal.com/gui/search/{fingerprint}", source)
    html.write_text(source, encoding="utf-8")
    spanish_html = BUILD / "es" / "index.html"
    if spanish_html.exists():
        size_es = size.replace(".", ",")
        spanish_values = {
            "installer-platform": f"Windows x64 · Versión {version} · Acceso básico gratuito",
            "installer-size": f"({size_es})",
            "download-status": f"{size_es} · Se verifica SHA-256 antes de guardar.",
            "installer-hash": fingerprint,
            "installer-meta": f"Windows x64 · v{version} · Sin registro",
        }
        spanish_source = spanish_html.read_text(encoding="utf-8")
        for identifier, value in spanish_values.items():
            spanish_source, count = re.subn(rf'(id="{identifier}"[^>]*>)[^<]*(<)', rf"\g<1>{value}\g<2>", spanish_source)
            if count != 1:
                raise ValueError(f"No se encontró una sola etiqueta ES para {identifier}.")
        spanish_source = re.sub(r"virustotal\.com/gui/search/[a-f0-9]{64}",
                                f"virustotal.com/gui/search/{fingerprint}", spanish_source)
        spanish_source = re.sub(r'href="\.\./downloads/[^"]+\.exe"',
                                f'href="../downloads/{executable.name}"', spanish_source)
        spanish_html.write_text(spanish_source, encoding="utf-8")
    print(f"{executable.name} verificado · SHA-256 {fingerprint}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Instalador ya comprobado con desktop/verify.py")
    parser.add_argument("--capture", type=Path, required=True, help="Captura generada por desktop/verify.py")
    args = parser.parse_args()
    main(args.executable, args.capture)
