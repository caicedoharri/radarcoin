[CmdletBinding()]
param([string]$PythonPath)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$venv = Join-Path $root ".venv"
$venvPython = Join-Path $venv "Scripts\python.exe"

function Confirm-RadarPython {
    param([string]$Executable, [string[]]$Arguments = @())
    try {
        & $Executable @Arguments -c "import sys; sys.exit(0 if sys.version_info[:2] in [(3, 11), (3, 12)] else 1)" 2>$null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    $initialArgs = @()
    if ($PythonPath) {
        $basePython = $PythonPath
        if (-not (Confirm-RadarPython $basePython)) {
            throw "La ruta indicada debe apuntar a Python 3.11 o 3.12."
        }
    } elseif (Get-Command "py.exe" -ErrorAction SilentlyContinue) {
        $basePython = "py.exe"
        if (Confirm-RadarPython $basePython @("-3.12")) {
            $initialArgs = @("-3.12")
        } elseif (Confirm-RadarPython $basePython @("-3.11")) {
            $initialArgs = @("-3.11")
        } else {
            $basePython = "python.exe"
        }
    } else {
        $basePython = "python.exe"
    }

    if (-not (Confirm-RadarPython $basePython $initialArgs)) {
        throw "Instala Python 3.11 o 3.12 o ejecuta setup.ps1 con -PythonPath."
    }
    & $basePython @initialArgs -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno virtual .venv." }
}

if (-not (Confirm-RadarPython $venvPython)) {
    throw "El .venv existente no usa Python 3.11 o 3.12. Cambia el nombre de esa carpeta y repite setup.ps1."
}

& $venvPython -m pip install --disable-pip-version-check --timeout 15 --retries 2 -r (Join-Path $root "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "No se pudieron instalar las dependencias. Revisa la salida de pip y la conexion." }

$envFile = Join-Path $root ".env"
if (-not (Test-Path -LiteralPath $envFile)) {
    Copy-Item -LiteralPath (Join-Path $root ".env.example") -Destination $envFile
}
Write-Host "Instalacion lista. Ejecuta .\start.ps1."
