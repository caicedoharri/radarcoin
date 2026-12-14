"""Genera el logo vectorial de MEME RADAR a partir del robot del héroe."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[2]
BRAND = ROOT / "assets" / "brand"
SITE_ASSETS = ROOT / "sites" / "meme-radar" / "dist" / "assets"

S = 3072
C = S // 2
LIME = (141, 255, 74, 255)
LIME_HI = (200, 255, 150, 255)
LIME_TOP = (168, 255, 106)
LIME_BOTTOM = (52, 184, 66)
INK = (6, 19, 12, 255)
SCREEN = (7, 15, 26, 255)


def vgradient(top, bottom, width, height):
    small = Image.new("RGB", (1, 256))
    for y in range(256):
        t = y / 255
        small.putpixel((0, y), tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return small.resize((width, height), Image.Resampling.BILINEAR).convert("RGBA")


def rounded_mask(size, radius):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0], size[1]), radius=radius, fill=255)
    return mask


def paste_gradient(image, box, top, bottom, radius):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    layer = vgradient(top, bottom, w, h)
    layer.putalpha(rounded_mask((w, h), radius))
    image.alpha_composite(layer, (x0, y0))


def glow(image, center, radius, color, blur):
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse(
        (center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius), fill=color
    )
    image.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))


def head():
    image = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Halo suave
    glow(image, (C, 1650), 860, (90, 255, 60, 40), 190)

    # Orejas
    for x0, x1 in ((598, 742), (2330, 2474)):
        ear = (x0, 1310, x1, 1690)
        draw.rounded_rectangle(ear, radius=64, fill=(64, 190, 70, 255), outline=INK, width=34)
        draw.rounded_rectangle((x0 + 28, 1354, x1 - 28, 1646), radius=42, fill=(104, 236, 96, 255))

    # Antena
    draw.line((C, 820, C, 470), fill=INK, width=40)
    draw.line((C, 820, C, 470), fill=(112, 240, 96, 255), width=20)
    draw.ellipse((C - 62, 372, C + 62, 496), fill=LIME_HI, outline=INK, width=20)
    for radius, width in ((150, 22), (250, 20), (350, 18)):
        draw.arc((C - radius, 434 - radius, C + radius, 434 + radius), start=205, end=335,
                 fill=LIME, width=width)

    # Casco
    head_box = (700, 790, 2372, 2320)
    paste_gradient(image, head_box, LIME_TOP, LIME_BOTTOM, 470)
    draw.rounded_rectangle(head_box, radius=470, outline=INK, width=46)

    # Visor
    visor = (936, 1058, 2136, 1978)
    draw.rounded_rectangle(visor, radius=250, fill=SCREEN, outline=INK, width=26)
    draw.rounded_rectangle((972, 1094, 2100, 1942), radius=224, outline=(44, 96, 74, 255), width=8)
    glow(image, (C, 1520), 430, (70, 255, 110, 30), 150)

    # Ojos
    for x0 in (1120, 1746):
        eye = (x0, 1272, x0 + 206, 1590)
        draw.rounded_rectangle(eye, radius=100, fill=(176, 255, 128, 255))
        draw.rounded_rectangle((x0 + 28, 1300, x0 + 170, 1520), radius=80, fill=(224, 255, 190, 255))
        draw.ellipse((x0 + 118, 1330, x0 + 176, 1392), fill=(255, 255, 255, 255))

    # Sonrisa
    draw.arc((1288, 1650, 1784, 1888), start=20, end=160, fill=LIME, width=34)
    draw.ellipse((1272, 1812, 1330, 1870), fill=LIME)
    draw.ellipse((1742, 1812, 1800, 1870), fill=LIME)

    # Brillo del casco
    highlight = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(highlight).arc((742, 832, 2330, 2320), start=200, end=300,
                                  fill=(240, 255, 220, 130), width=18)
    image.alpha_composite(highlight.filter(ImageFilter.GaussianBlur(3)))
    return image


def main():
    BRAND.mkdir(parents=True, exist_ok=True)
    SITE_ASSETS.mkdir(parents=True, exist_ok=True)
    mark = head()
    detail = mark.resize((1024, 1024), Image.Resampling.LANCZOS)
    detail.save(BRAND / "logo.png", optimize=True)
    detail.save(SITE_ASSETS / "logo.png", optimize=True)

    # Icono con disco oscuro para favicon y avatar
    badge = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(badge).ellipse((120, 120, S - 120, S - 120), fill=(9, 6, 20, 255))
    badge.alpha_composite(mark)
    ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((120, 120, S - 120, S - 120), outline=LIME, width=14)
    badge.alpha_composite(ring)
    badge.resize((1024, 1024), Image.Resampling.LANCZOS).save(BRAND / "logo-badge.png", optimize=True)
    badge.resize((64, 64), Image.Resampling.LANCZOS).save(SITE_ASSETS / "favicon.png", optimize=True)
    print("Logo generado: logo.png, logo-badge.png, favicon.png")


if __name__ == "__main__":
    main()
