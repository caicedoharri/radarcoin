"""Genera los activos públicos de marca a partir de los originales del proyecto."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[2]
BRAND = ROOT / "assets" / "brand"
SITE_ASSETS = ROOT / "sites" / "meme-radar" / "dist" / "assets"
TOKEN = BRAND / "meme-radar-token.png"
APP = ROOT / "app" / "static" / "meme-radar-logo.png"
FONT_BOLD = Path("C:/Windows/Fonts/segoeuib.ttf")
FONT = Path("C:/Windows/Fonts/segoeui.ttf")


def font(path, size):
    return ImageFont.truetype(str(path), size)


def rounded_mask(size, radius):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *size), radius=radius, fill=255)
    return mask


def cover(image, size):
    ratio = max(size[0] / image.width, size[1] / image.height)
    resized = image.resize((round(image.width * ratio), round(image.height * ratio)), Image.Resampling.LANCZOS)
    left = (resized.width - size[0]) // 2
    top = (resized.height - size[1]) // 2
    return resized.crop((left, top, left + size[0], top + size[1]))


def glow(size, color, center, radius):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.ellipse((center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius),
                 fill=color)
    return layer.filter(ImageFilter.GaussianBlur(radius // 2))


def draw_right(draw, text, right, y, fill, typeface):
    width = draw.textbbox((0, 0), text, font=typeface)[2]
    draw.text((right - width, y), text, font=typeface, fill=fill)


def og_image():
    size = (1200, 630)
    image = Image.new("RGBA", size, (8, 12, 22, 255))
    image.alpha_composite(glow(size, (79, 255, 34, 95), (930, 315), 330))
    draw = ImageDraw.Draw(image)
    for radius in (250, 195, 140):
        draw.ellipse((930 - radius, 315 - radius, 930 + radius, 315 + radius),
                     outline=(87, 255, 46, 70), width=2)
    token = Image.open(TOKEN).convert("RGBA").resize((382, 382), Image.Resampling.LANCZOS)
    token.putalpha(Image.composite(token.getchannel("A"), Image.new("L", token.size, 0), rounded_mask(token.size, 191)))
    image.alpha_composite(token, (739, 124))
    small = Image.open(APP).convert("RGBA").resize((76, 76), Image.Resampling.LANCZOS)
    small.putalpha(Image.composite(small.getchannel("A"), Image.new("L", small.size, 0), rounded_mask(small.size, 38)))
    image.alpha_composite(small, (84, 80))
    label = font(FONT_BOLD, 22)
    draw.text((178, 96), "MEME RADAR  /  SOLANA", font=label, fill=(87, 255, 46, 255))
    display = font(FONT_BOLD, 72)
    draw.text((84, 196), "El radar de Solana", font=display, fill=(247, 245, 255, 255))
    draw.text((84, 282), "en tu escritorio.", font=display, fill=(247, 245, 255, 255))
    lede = font(FONT, 30)
    draw.text((84, 404), "Analiza mints, consulta billeteras y", font=lede, fill=(187, 184, 212, 255))
    draw.text((84, 444), "guarda la evidencia de cada informe.", font=lede, fill=(187, 184, 212, 255))
    pill = (84, 514, 574, 568)
    draw.rounded_rectangle(pill, radius=27, fill=(87, 255, 46, 255))
    action = font(FONT_BOLD, 22)
    draw.text((110, 528), "Windows x64 · Descarga gratuita", font=action, fill=(8, 18, 10, 255))
    return image.convert("RGB")


def x_banner():
    size = (1500, 500)
    image = Image.new("RGBA", size, (8, 12, 22, 255))
    image.alpha_composite(glow(size, (79, 255, 34, 85), (1180, 250), 320))
    draw = ImageDraw.Draw(image)
    for radius in (240, 180, 120):
        draw.ellipse((1180 - radius, 250 - radius, 1180 + radius, 250 + radius),
                     outline=(87, 255, 46, 65), width=2)
    token = Image.open(TOKEN).convert("RGBA").resize((330, 330), Image.Resampling.LANCZOS)
    token.putalpha(Image.composite(token.getchannel("A"), Image.new("L", token.size, 0), rounded_mask(token.size, 165)))
    image.alpha_composite(token, (1015, 85))
    brand = font(FONT_BOLD, 72)
    draw.text((86, 92), "MEME RADAR", font=brand, fill=(247, 245, 255, 255))
    ticker = font(FONT_BOLD, 30)
    draw.text((90, 184), "$RADAR  ·  EL RADAR DE SOLANA", font=ticker, fill=(87, 255, 46, 255))
    lede = font(FONT, 29)
    draw.text((90, 250), "Datos antes que narrativa.", font=lede, fill=(187, 184, 212, 255))
    draw.text((90, 290), "App de análisis para Windows.", font=lede, fill=(187, 184, 212, 255))
    small = font(FONT, 22)
    draw.text((90, 398), "Lanzamiento de $RADAR en Pump.fun · Solana", font=small, fill=(157, 153, 183, 255))
    return image.convert("RGB")


def main():
    SITE_ASSETS.mkdir(parents=True, exist_ok=True)
    token = Image.open(TOKEN).convert("RGBA")
    token.resize((1024, 1024), Image.Resampling.LANCZOS).save(BRAND / "meme-radar-token-1024.png", optimize=True)
    token.resize((1024, 1024), Image.Resampling.LANCZOS).save(SITE_ASSETS / "token.png", optimize=True)
    token.resize((96, 96), Image.Resampling.LANCZOS).save(SITE_ASSETS / "token-icon.png", optimize=True)
    og_image().save(SITE_ASSETS / "og.png", quality=94, optimize=True)
    x_banner().save(BRAND / "meme-radar-x-banner.png", quality=94, optimize=True)
    print("Activos de marca generados: token 1024, icono, OG y banner de X.")


if __name__ == "__main__":
    main()
