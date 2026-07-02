$ErrorActionPreference = "Stop"

function Assert-LastExitCode($step) {
    if ($LASTEXITCODE -ne 0) {
        throw "$step failed with exit code $LASTEXITCODE"
    }
}

$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $root

python -m pip install --upgrade pip
Assert-LastExitCode "pip upgrade"

# The app's own dependencies (fastapi, uvicorn, ...) must be installed too,
# otherwise PyInstaller can't find them to bundle and the build either fails
# or silently produces an .exe missing modules.
python -m pip install -r requirements.txt pyinstaller
Assert-LastExitCode "dependency install"

Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --contents-directory "." `
    --collect-all uvicorn `
    --name MagnoliaStudio `
    --add-data "templates;templates" `
    --add-data "static;static" `
    --add-data ".env.example;." `
    app/main.py
Assert-LastExitCode "PyInstaller build"

# static/audio holds locally generated speech history (gitignored) and can be
# large — it must not ship inside the installer. It's recreated on first run.
Remove-Item -Recurse -Force (Join-Path $root "dist\MagnoliaStudio\static\audio") -ErrorAction SilentlyContinue

$iscc = @(
    Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
    Join-Path ${env:ProgramFiles} "Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $iscc) {
    throw "Inno Setup 6 is not installed. Install it and rerun the script."
}

& $iscc (Join-Path $PSScriptRoot "MagnoliaStudio.iss")
Assert-LastExitCode "Inno Setup compile"
