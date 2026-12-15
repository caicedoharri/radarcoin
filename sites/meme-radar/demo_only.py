"""Prepare a separate Cloudflare Pages archive with no Windows downloads."""
from html.parser import HTMLParser
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import re
import posixpath
import hashlib
import json


SITE = Path(__file__).resolve().parent
DIST = SITE / "dist"
OUTPUT = SITE.parents[1] / "release" / "RADARCOIN_WEB_DEMO.zip"
STATIC = (
    "mint.json", "styles.css", "assets/demo.json", "assets/demo-es.json",
    "assets/demo-windows.mp4", "assets/favicon.png", "assets/hero.jpg",
    "assets/logo.png", "assets/og.jpg", "assets/ventana.webp",
)


def once(text, pattern, replacement):
    result, count = re.subn(pattern, replacement, text, flags=re.DOTALL)
    if count != 1:
        raise ValueError(f"Se esperaba una coincidencia de {pattern!r}. Hay {count}.")
    return result


def page(source, spanish, script):
    def localized(en, es):
        return es if spanish else en
    cta = localized("Try the demo", "Probar demo")
    notice = localized(
        "Windows downloads are paused while we review security alerts.",
        "La descarga para Windows está en pausa mientras revisamos las alertas de seguridad.",
    )
    description = localized(
        "Explore Solana tokens and public wallets in your browser. Try a sample report without connecting a wallet.",
        "Explora tokens y billeteras públicas de Solana en el navegador. Prueba un informe de ejemplo sin conectar tu billetera.",
    )
    source = re.sub(r'(<meta (?:name|property)="(?:og:|twitter:)?description" content=")[^"]*',
                    lambda match: match[1] + description, source)
    source = once(source, r'<p class="lede">.*?</p>', f'<p class="lede">{description}</p>')
    for cls in ("action main-action compact", "action main-action"):
        source = once(source, rf'<a class="{cls}" href="(?:\.\./)?downloads/RadarCoin\.exe" download>.*?</a>',
                      f'<a class="{cls}" href="#demo">{cta}</a>')
    source = once(source, r'<p class="platform" id="installer-platform">.*?</p>',
                  f'<p class="platform">{notice}</p>')
    source = once(source, r'<ul class="trust".*?</ul>', '<ul class="trust">' + "".join(
        f'<li><span class="check-icon">✓</span> {label}</li>' for label in localized(
            ("Read-only", "No installation", "No sign-up"),
            ("Solo lectura", "Sin instalación", "Sin registro"),
        )) + '</ul>')
    source = re.sub(r'\s*<a href="(?:\.\./)?assets/kit-marca\.zip" download>[^<]*</a>', '', source)
    source = once(source, r'<a class="action subtle" href="#descarga">.*?</a>',
                  f'<a class="action subtle" href="#demo">{cta}</a>')
    heading = localized("WINDOWS APP", "APLICACIÓN PARA WINDOWS")
    precaution = localized(
        "Please leave previous installers unopened. You can still use the web demo.",
        "Evita abrir instaladores anteriores. Puedes seguir utilizando la demo web.",
    )
    source = once(source, r'<div class="download-block" id="descarga">.*?</div>',
                  f'<div class="download-block" id="descarga"><h2>{heading}</h2>'
                  f'<p class="download-sub">{notice} {precaution}</p>'
                  f'<a class="action main-action" href="#demo">{cta}</a></div>')
    return source.replace("site.js", script)


def web_script(source):
    for start, end in [
        ("export async function verifyInstaller(", "function drawView("),
        ("function setupDownload(", "async function setupMint("),
        ("async function setupGithubLink(", 'if (typeof document !== "undefined")'),
    ]:
        source = once(source, re.escape(start) + ".*?(?=" + re.escape(end) + ")", "")
    return source.replace("  setupDownload();", "").replace("  setupGithubLink();", "")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links = set(), []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "id":
                self.ids.add(value)
            if key in ("href", "src") and value:
                self.links.append(value)


def verify(entries):
    for name, data in entries.items():
        if data.startswith((b"MZ", b"PK\x03\x04")) or name.startswith("downloads/"):
            raise ValueError(f"Binario o archivo inesperado en {name}")
        if name.endswith(".json"):
            json.loads(data)
        if not name.endswith((".html", ".js")):
            continue
        text = data.decode("utf-8")
        if re.search(r"\.exe\b|downloads/|github\.json|github\.com/.+/releases|installer-hash|verified installer|instalador verificado", text, re.I):
            raise ValueError(f"Queda una referencia al instalador en {name}")
        if name not in ("index.html", "es/index.html"):
            continue
        parser = Links()
        parser.feed(text)
        if not {"demo", "reset-demo", "report-file", "live-address"} <= parser.ids:
            raise ValueError(f"Faltan controles de la demo en {name}")
        for link in parser.links:
            if link.startswith("#"):
                if link[1:] and link[1:] not in parser.ids:
                    raise ValueError(f"Falta {link} en {name}")
            elif not link.startswith(("https://", "mailto:")):
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), link))
                if target not in entries:
                    raise ValueError(f"Falta {target} en el paquete")


def main():
    entries = {name: (DIST / name).read_bytes() for name in STATIC}
    js = web_script((DIST / "site.js").read_text(encoding="utf-8")).encode()
    script = "demo-" + hashlib.sha256(js).hexdigest()[:12] + ".js"
    entries[script] = js
    for name in ("index.html", "es/index.html"):
        entries[name] = page((DIST / name).read_text(encoding="utf-8"), name.startswith("es/"), script).encode()
    entries["404.html"] = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>RadarCoin</title>'
        '<h1>RadarCoin</h1><p>This resource is unavailable. <a href="/#demo">Open demo</a></p>'
        '<p lang="es">Este recurso no está disponible. <a href="/es/#demo">Abrir demo</a></p></html>'
    ).encode()
    entries["_headers"] = b"/*\n  X-Content-Type-Options: nosniff\n  Cache-Control: no-store\n"
    verify(entries)
    OUTPUT.parent.mkdir(exist_ok=True)
    with NamedTemporaryFile(dir=OUTPUT.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        with ZipFile(path, "w", ZIP_DEFLATED) as package:
            for name, data in entries.items():
                package.writestr(name, data)
        with ZipFile(path) as package:
            if package.testzip() or set(package.namelist()) != set(entries):
                raise ValueError("ZIP dañado o incompleto")
            verify({name: package.read(name) for name in package.namelist()})
        path.replace(OUTPUT)
    finally:
        path.unlink(missing_ok=True)
    print(OUTPUT, len(entries), hashlib.sha256(OUTPUT.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
