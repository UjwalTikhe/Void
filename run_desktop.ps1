param(
    [switch]$SmokeTest
)

$ErrorActionPreference = "Stop"
$python = Join-Path $PSScriptRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    $python = Join-Path $PSScriptRoot "desktop\desktop_venv\Scripts\python.exe"
}
if (-not (Test-Path $python)) {
    $python = (Get-Command python -ErrorAction Stop).Source
}

$arguments = @((Join-Path $PSScriptRoot "desktop\main.py"))
if ($SmokeTest) {
    $arguments += "--smoke-test"
    $env:QT_QPA_PLATFORM = "offscreen"
}

try {
    & $python @arguments
    exit $LASTEXITCODE
}
finally {
    if ($SmokeTest) {
        Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
    }
}
