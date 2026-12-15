"""Compila RadarCoin.exe con Inno Setup (instalador estándar) desde el payload de la app."""
import importlib.util
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("desktop_build", ROOT / "desktop" / "build.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PYTHON_ROOT = Path("C:/Users/caice/AppData/Local/Programs/Python/Python312")
SITE_PACKAGES = ROOT / ".venv" / "Lib" / "site-packages"
SDK = ROOT / "instance" / "webview-sdk"
CSC = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")
ISCC = Path.home() / "AppData" / "Local" / "Programs" / "Inno Setup 6" / "ISCC.exe"
VERSION = "1.2.4"


def main():
    output = ROOT / "release" / VERSION
    output.mkdir(parents=True, exist_ok=True)
    exe = output / "RadarCoin.exe"
    if exe.exists():
        raise FileExistsError(f"Ya existe una compilación de {VERSION}. Usa otra versión.")
    work = Path(mkdtemp(prefix=f"build-{VERSION}-", dir=ROOT / "instance"))
    PAYLOAD = work / "payload"
    ISS = work / "radarcoin.iss"
    print("Componentes:", PAYLOAD, flush=True)
    PAYLOAD.mkdir()
    mod.local_python(PYTHON_ROOT.resolve(), SITE_PACKAGES.resolve(), PAYLOAD / "runtime")
    shutil.copytree(ROOT / "app", PAYLOAD / "app", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (PAYLOAD / "desktop").mkdir()
    shutil.copy2(ROOT / "desktop" / "server.py", PAYLOAD / "desktop" / "server.py")
    for name in mod.WEBVIEW_FILES:
        shutil.copy2(SDK / name, PAYLOAD / Path(name).name)
    shutil.copy2(ROOT / "desktop" / "LICENCIAS.txt", PAYLOAD / "LICENCIAS.txt")
    framework = ("System.dll", "System.Core.dll", "System.Drawing.dll", "System.Windows.Forms.dll")
    mod.compile_exe(
        CSC, "App.cs", PAYLOAD / "Meme Radar.exe",
        (*framework, "System.Net.Http.dll", *(PAYLOAD / Path(item).name for item in mod.WEBVIEW_FILES[:2])),
    )
    iss_template = """[Setup]
AppId=__APPID__
AppName=MEME RADAR
AppVersion=__VERSION__
AppVerName=MEME RADAR __VERSION__
VersionInfoVersion=__VERSION__.0
AppPublisher=RadarCoin
AppPublisherURL=https://radarcoin.app
AppSupportURL=https://radarcoin.app
DefaultDirName={localappdata}\\Programs\\Meme Radar
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=__OUTDIR__
OutputBaseFilename=RadarCoin
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
UninstallDisplayName=MEME RADAR

[Files]
Source: "__PAYLOAD__\\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\\MEME RADAR"; Filename: "{app}\\Meme Radar.exe"

[Run]
Filename: "{app}\\Meme Radar.exe"; Description: "{cm:LaunchProgram,MEME RADAR}"; Flags: nowait postinstall skipifsilent
"""
    iss = (iss_template
           .replace("__APPID__", "{{9B2F3A41-7C6D-4E58-A1B2-3C4D5E6F7788}}")
           .replace("__VERSION__", VERSION)
           .replace("__OUTDIR__", str(work))
           .replace("__PAYLOAD__", str(PAYLOAD)))
    ISS.write_text(iss, encoding="utf-8-sig")
    result = subprocess.run([str(ISCC), "/Qp", str(ISS)], capture_output=True, text=True, timeout=900)
    print(result.stdout[-1500:])
    print(result.stderr[-1500:])
    if result.returncode != 0:
        raise SystemExit(result.returncode)
    if mod.integrity_manifest(PAYLOAD, PAYLOAD / "Meme Radar.exe") != (work / "integrity.sha256").read_text(encoding="utf-8"):
        raise RuntimeError("Los componentes cambiaron durante la compilación.")
    (work / exe.name).rename(exe)
    print("instalador:", exe, exe.stat().st_size, "bytes")
    print("SHA-256:", sha256(exe.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
