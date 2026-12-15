"""Copia al sitio los activos y el instalador ya verificados del MVP."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from shutil import copy2

SITE = Path(__file__).resolve().parent
ROOT = SITE.parents[1]
BUILD = SITE / "dist"
BRAND = ROOT / "assets" / "brand"
VERSION = "1.2.4"

# Bloqueo de distribución por contenido. El nombre del archivo no identifica la compilación.
# Mantener la lista fuera de dist y documentar la resolución antes de retirar una entrada.
UNDER_REVIEW = {
    "ddbda3d7b097220b2f13747e9089f7fd19ef0c188bf4f6d77bf93b4378e61318": "1.2.1",
    "65f36254a34f6c36b51b07dd423e65b45f358c5a1900b9a794d607e8fe99db28": "1.2.2",
    "0ad12e583aa07c42fd3e79b129644422c60ac84817a6b995b85500e93de09d06": "1.2.3",
    "cddfc317883e086dff6aaf797eefae39d1a5c1b6c450663a01fa4237af88df82": "candidato",
}


def check_installer(executable):
    binary = executable.read_bytes()
    fingerprint = hashlib.sha256(binary).hexdigest()
    if fingerprint in UNDER_REVIEW:
        raise ValueError(f"Instalador {UNDER_REVIEW[fingerprint]} en revisión de seguridad. "
                         "Para publicar solo la demo utiliza demo_only.py.")
    if executable.name != "RadarCoin-Portable.zip" or binary[:2] != b"PK":
        raise ValueError("Se esperaba la distribución portable RadarCoin-Portable.zip.")
    notes = (ROOT / f"release-notes-v{VERSION}.md").read_text(encoding="utf-8")
    if f"SHA-256: {fingerprint}" not in notes.splitlines():
        raise ValueError("El SHA-256 no coincide con las notas de la versión. Revisar antes de distribuir.")
    return binary, fingerprint


def main(executable, capture):
    binary, fingerprint = check_installer(executable)
    from PIL import Image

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
    version = VERSION
    (downloads / executable.name).write_bytes(binary)
    manifest = {"filename": executable.name, "version": version, "bytes": len(binary),
                "sha256": fingerprint}
    (downloads / "windows.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    size = f"{len(binary) / 2**20:.1f}" + " MiB"
    html = BUILD / "index.html"
    source = html.read_text(encoding="utf-8")
    source = re.sub(r'href="downloads/[^"]+\.(?:exe|zip)"',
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
    source = re.sub(r"virustotal\.com/gui/file/[a-f0-9]{64}",
                    f"virustotal.com/gui/file/{fingerprint}", source)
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
        spanish_source = re.sub(r"virustotal\.com/gui/file/[a-f0-9]{64}",
                                f"virustotal.com/gui/file/{fingerprint}", spanish_source)
        spanish_source = re.sub(r'href="../downloads/[^"]+\.(?:exe|zip)"',
                                f'href="../downloads/{executable.name}"', spanish_source)
        spanish_html.write_text(spanish_source, encoding="utf-8")
    print(f"{executable.name} verificado · SHA-256 {fingerprint}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Instalador ya comprobado con desktop/verify.py")
    parser.add_argument("--capture", type=Path, required=True, help="Captura generada por desktop/verify.py")
    args = parser.parse_args()
    main(args.executable, args.capture)
