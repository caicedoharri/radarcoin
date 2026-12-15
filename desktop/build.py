"""Build a self-contained Windows x64 installer from local redistributables."""

import argparse
from base64 import urlsafe_b64encode
from hashlib import sha256
from importlib.metadata import distributions
from pathlib import Path
from shutil import copy2, copytree, ignore_patterns
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "desktop"
RUNTIME_FILES = (
    "python.exe", "pythonw.exe", "python3.dll", "python312.dll",
    "vcruntime140.dll", "vcruntime140_1.dll", "LICENSE.txt",
)
PACKAGES = {
    "blinker": "1.9.0", "certifi": "2026.11.20", "charset-normalizer": "3.5.3",
    "click": "8.5.1", "colorama": "0.4.6", "flask": "3.1.3", "idna": "3.20",
    "itsdangerous": "2.2.0", "jinja2": "3.1.6", "jsonalias": "0.1.1",
    "markupsafe": "3.0.4", "requests": "2.34.2", "solders": "0.29.0",
    "typing-extensions": "4.16.0", "urllib3": "2.8.0", "werkzeug": "3.1.9",
}
WEBVIEW_FILES = (
    "Microsoft.Web.WebView2.Core.dll",
    "Microsoft.Web.WebView2.WinForms.dll",
    "runtimes/win-x64/native/WebView2Loader.dll",
)


def checked_package_file(source, entry):
    data = source.read_bytes()
    # Wheel RECORD does not store a digest for itself.
    if source.name == "RECORD" and source.parent.name.endswith(".dist-info"):
        return data
    digest = urlsafe_b64encode(sha256(data).digest()).decode("ascii").rstrip("=")
    if not entry.hash or entry.hash.mode != "sha256" or digest != entry.hash.value:
        raise ValueError(f"No se pudo validar la dependencia {entry}")
    return data


def local_python(python, site_packages, target):
    target.mkdir()
    for name in RUNTIME_FILES:
        copy2(python / name, target / name)
    copytree(python / "DLLs", target / "DLLs", ignore=ignore_patterns("__pycache__", "*.pyc", "_test*"))
    copytree(
        python / "Lib", target / "Lib",
        ignore=ignore_patterns(
            "site-packages", "__pycache__", "*.pyc", "test", "tests", "ensurepip",
            "idlelib", "tkinter", "turtledemo", "venv",
        ),
    )
    bundled_site = target / "Lib" / "site-packages"
    found = set()
    for package in distributions(path=[str(site_packages)]):
        name = package.metadata["Name"].lower().replace("_", "-")
        if name not in PACKAGES:
            continue
        if name in found or package.version != PACKAGES[name] or not package.files:
            raise RuntimeError(f"Dependencia inesperada o incompleta: {name} {package.version}")
        found.add(name)
        for entry in package.files:
            if entry.suffix == ".pyc" or entry.parts[0] == "..":
                continue
            source = site_packages / entry
            if not source.is_relative_to(site_packages) or source.resolve() != source:
                raise ValueError(f"Ruta de dependencia inesperada: {entry}")
            data = checked_package_file(source, entry)
            destination = bundled_site / entry
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as target_file:
                target_file.write(data)
    if found != PACKAGES.keys():
        raise RuntimeError(f"Faltan dependencias en site-packages: {', '.join(sorted(PACKAGES.keys() - found))}")
    (target / "python312._pth").write_text(".\nDLLs\nLib\nLib/site-packages\n..\n", encoding="ascii")


def integrity_manifest(payload, launcher):
    entries = []
    for path in sorted(payload.rglob("*")):
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Enlace inesperado: {path}")
        if path.is_file() and path != launcher:
            name = path.relative_to(payload).as_posix()
            entries.append(f"{sha256(path.read_bytes()).hexdigest()}  {name}\n")
    if not entries:
        raise ValueError("No hay componentes para comprobar.")
    return "".join(entries)


def compile_exe(compiler, source, output, refs, *options):
    command = [
        str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+", "/codepage:65001",
        "/win32icon:" + str(SOURCES / "meme-radar.ico"), "/out:" + str(output),
        *("/reference:" + str(item) for item in refs), *options, str(SOURCES / source),
    ]
    if source == "App.cs":
        manifest = output.parent.parent / "integrity.sha256"
        manifest.write_text(integrity_manifest(output.parent, output), encoding="utf-8")
        command.extend(["/resource:" + str(manifest) + ",RadarIntegrity", str(SOURCES / "VerifiedStart.cs")])
    run(command, check=True)


def build(args):
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="radar-build-", dir=ROOT / "instance") as folder:
        work = Path(folder)
        payload = work / "payload"
        payload.mkdir()
        local_python(args.python_root.resolve(), args.site_packages.resolve(), payload / "runtime")
        copytree(ROOT / "app", payload / "app", ignore=ignore_patterns("__pycache__", "*.pyc"))
        (payload / "desktop").mkdir()
        copy2(SOURCES / "server.py", payload / "desktop" / "server.py")
        for name in WEBVIEW_FILES:
            source = args.webview_sdk / name
            copy2(source, payload / source.name)
        copy2(SOURCES / "LICENCIAS.txt", payload / "LICENCIAS.txt")

        framework = ("System.dll", "System.Core.dll", "System.Drawing.dll", "System.Windows.Forms.dll")
        compile_exe(
            args.compiler, "App.cs", payload / "Meme Radar.exe",
            (*framework, "System.Net.Http.dll", *(payload / Path(item).name for item in WEBVIEW_FILES[:2])),
        )
        setup_refs = (*framework, "System.IO.Compression.dll", "Microsoft.CSharp.dll")
        compile_exe(args.compiler, "Setup.cs", payload / "maintenance.exe", setup_refs, "/define:REMOVE")
        archive = work / "payload.zip"
        with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=7) as package:
            for file in sorted(payload.rglob("*")):
                if file.is_file():
                    package.write(file, file.relative_to(payload).as_posix())
        with ZipFile(archive) as package:
            if package.testzip() is not None:
                raise RuntimeError("Falló la comprobación de integridad del instalador.")
        final = args.output.resolve() / "RadarCoin.exe"
        staged = work / final.name
        compile_exe(args.compiler, "Setup.cs", staged, setup_refs, "/resource:" + str(archive) + ",RadarPayload")
        staged.replace(final)
        print(f"{final} ({final.stat().st_size} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("python-root", "site-packages", "webview-sdk", "compiler", "output"):
        parser.add_argument("--" + option, required=True, type=Path)
    (ROOT / "instance").mkdir(exist_ok=True)
    build(parser.parse_args())
