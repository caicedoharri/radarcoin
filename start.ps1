[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$Port,
    [switch]$OpenWallets,
    [switch]$SolanaPublicRpc
)

$ErrorActionPreference = "Stop"
$radarPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $radarPython -PathType Leaf)) {
    throw "Ejecuta setup.ps1 antes de iniciar la aplicacion."
}

$previousPort = $env:PORT
$serverExit = 1
try {
    if ($PSBoundParameters.ContainsKey("Port")) { $env:PORT = [string]$Port }
    $radarArguments = @((Join-Path $PSScriptRoot "run.py"))
    if ($OpenWallets) { $radarArguments += "--open-wallets" }
    if ($SolanaPublicRpc) { $radarArguments += "--solana-public-rpc" }
    & $radarPython @radarArguments
    $serverExit = $LASTEXITCODE
} finally {
    $env:PORT = $previousPort
}
exit $serverExit
