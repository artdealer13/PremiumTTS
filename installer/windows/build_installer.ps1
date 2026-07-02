$ErrorActionPreference = "Stop"

$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $root

python -m pip install --upgrade pip pyinstaller

Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --name MagnoliaStudio `
    --add-data "templates;templates" `
    --add-data "static;static" `
    --add-data ".env.example;." `
    app/main.py

$iscc = @(
    Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
    Join-Path ${env:ProgramFiles} "Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $iscc) {
    throw "Inno Setup 6 is not installed. Install it and rerun the script."
}

& $iscc (Join-Path $PSScriptRoot "MagnoliaStudio.iss")