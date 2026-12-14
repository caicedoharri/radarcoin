"""Build a self-contained Windows x64 installer from local redistributables."""

import argparse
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
    "blinker", "certifi", "charset-normalizer", "click", "colorama", "flask", "idna",
    "itsdangerous", "jinja2", "jsonalias", "markupsafe", "requests", "solders",
    "typing-extensions", "urllib3", "werkzeug",
}
WEBVIEW_FILES = (
    "Microsoft.Web.WebView2.Core.dll",
    "Microsoft.Web.WebView2.WinForms.dll",
    "runtimes/win-x64/native/WebView2Loader.dll",
)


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
        found.add(name)
        for entry in package.files:
            source = (site_packages / entry).resolve()
            if not source.is_relative_to(site_packages) or source.suffix == ".pyc" or not source.is_file():
                continue
            destination = bundled_site / source.relative_to(site_packages)
            destination.parent.mkdir(parents=True, exist_ok=True)
            copy2(source, destination)
    if found != PACKAGES:
        raise RuntimeError(f"Faltan dependencias en site-packages: {', '.join(sorted(PACKAGES - found))}")
    (target / "python312._pth").write_text(".\nDLLs\nLib\nLib/site-packages\n..\n", encoding="ascii")


def compile_exe(compiler, source, output, refs, *options):
    run([
        str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+", "/codepage:65001",
        "/win32icon:" + str(SOURCES / "meme-radar.ico"), "/out:" + str(output),
        *("/reference:" + str(item) for item in refs), *options, str(SOURCES / source),
    ], check=True)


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
        final = args.output.resolve() / "Meme-Radar-Setup-1.2.1-x64.exe"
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
