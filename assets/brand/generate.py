"""Regenera los activos públicos de MEME RADAR a partir del arte oficial."""

import zipfile
from pathlib import Path
from shutil import copy2

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
BRAND = ROOT / "assets" / "brand"
SITE_ASSETS = ROOT / "sites" / "meme-radar" / "dist" / "assets"
HERO = BRAND / "hero.jpg"
BADGE = BRAND / "logo-badge.png"


def fit(image, size, centering=(0.5, 0.5)):
    return ImageOps.fit(image, size, Image.Resampling.LANCZOS, centering=centering).convert("RGB")


def og_image():
    return fit(Image.open(HERO), (1200, 630), (0.5, 0.42))


def x_banner():
    return fit(Image.open(HERO), (1500, 500), (0.5, 0.18))


def main():
    SITE_ASSETS.mkdir(parents=True, exist_ok=True)
    og_image().save(BRAND / "og.jpg", quality=88, optimize=True, progressive=True)
    og_image().save(SITE_ASSETS / "og.jpg", quality=88, optimize=True, progressive=True)
    x_banner().save(BRAND / "meme-radar-x-banner.png", optimize=True)
    Image.open(BADGE).resize((64, 64), Image.Resampling.LANCZOS).save(
        SITE_ASSETS / "favicon.png", optimize=True
    )

    kit = BRAND / "kit-marca.zip"
    with zipfile.ZipFile(kit, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in ("hero.jpg", "logo.png", "logo-badge.png", "og.jpg",
                     "meme-radar-x-banner.png", "ventana.webp", "FICHA_MARCA.md"):
            archive.write(BRAND / name, arcname=name)
    copy2(kit, SITE_ASSETS / "kit-marca.zip")
    print("Activos generados: hero, OG, banner de X, favicon y kit de marca.")


if __name__ == "__main__":
    main()
