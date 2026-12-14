"""Quita el rótulo MEME RADAR del arte del hero con inpainting.

El texto vive sobre cielo oscuro; se enmascara el verde del rótulo y su halo y
se reconstruye el fondo. Se conserva el original en hero-source.jpg.
"""

from pathlib import Path
from random import Random

import cv2
import numpy as np
from PIL import Image, ImageDraw

BRAND = Path(__file__).resolve().parent
SOURCE = BRAND / "hero-source.jpg"
OUTPUT = BRAND / "hero.jpg"

# Zona donde vive el rótulo y su halo (1920 × 1080).
X0, Y0, X1, Y1 = 300, 20, 1500, 225


def main():
    if not SOURCE.exists():
        Image.open(OUTPUT).convert("RGB").save(SOURCE, quality=96)

    bgr = cv2.imread(str(SOURCE))
    if bgr is None:
        raise SystemExit("No se pudo leer hero-source.jpg")
    region = bgr[Y0:Y1, X0:X1]
    blue, green, red = cv2.split(region)
    green = green.astype(np.int16)
    red = red.astype(np.int16)
    blue = blue.astype(np.int16)

    # El rótulo y su halo son verdes; las estrellas y el cielo no.
    mask = ((green > 42) & (green > red + 8) & (green > blue + 8)).astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((15, 15), np.uint8), iterations=2)
    mask = cv2.GaussianBlur(mask, (9, 9), 0)
    _, mask = cv2.threshold(mask, 32, 255, cv2.THRESH_BINARY)

    full_mask = np.zeros(bgr.shape[:2], np.uint8)
    full_mask[Y0:Y1, X0:X1] = mask

    clean = cv2.inpaint(bgr, full_mask, 9, cv2.INPAINT_TELEA)

    # Unas estrellas tenues devuelven textura al cielo reconstruido.
    rng = Random(23)
    for _ in range(30):
        x = rng.randint(X0 + 90, X1 - 90)
        y = rng.randint(Y0 + 20, Y1 - 30)
        if full_mask[y, x]:
            shade = rng.randint(110, 190)
            cv2.circle(clean, (x, y), rng.choice((0, 0, 1)), (shade + 25, shade + 10, shade), -1)

    cv2.imwrite(str(OUTPUT), clean, [cv2.IMWRITE_JPEG_QUALITY, 93])

    # Encuadre final: robot, cohete y luna sin el cielo vacío del rótulo.
    image = Image.open(OUTPUT)
    framed = image.crop((240, 150, 1920, 1080)).resize((1920, 1063), Image.Resampling.LANCZOS)
    framed.save(OUTPUT, quality=93, optimize=True)

    # Recortes de apoyo para revisar encuadres alternativos.
    preview = BRAND / "preview"
    preview.mkdir(exist_ok=True)
    for name, crop in {
        "hero-crop-a.jpg": (250, 180, 1920, 1080),
        "hero-crop-b.jpg": (340, 190, 1790, 1080),
        "hero-crop-c.jpg": (0, 190, 1920, 1080),
    }.items():
        image.crop(crop).resize((1200, 675), Image.Resampling.LANCZOS).save(preview / name, quality=92)

    print("Hero limpio guardado en", OUTPUT)


if __name__ == "__main__":
    main()
