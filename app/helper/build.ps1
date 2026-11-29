# Build the mod-kit helper for Windows into app\helper\dist\gunkata-modkit\.
#   powershell -File app\helper\build.ps1 [-Python C:\path\to\python.exe]
# Not yet run: the helper has only been built on macOS.
param([string]$Python = "py -3.12")
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$venv = Join-Path $here "build\venv"
if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) { Invoke-Expression "$Python -m venv `"$venv`"" }
$py = Join-Path $venv "Scripts\python.exe"
& $py -m pip install --quiet --disable-pip-version-check -r (Join-Path $here "requirements.txt")
if (Test-Path (Join-Path $here "dist\gunkata-modkit")) { Remove-Item -Recurse -Force (Join-Path $here "dist\gunkata-modkit") }
$env:PYTHONHASHSEED = "1"
& $py -m PyInstaller --noconfirm --clean --log-level WARN --distpath (Join-Path $here "dist") --workpath (Join-Path $here "build\work") (Join-Path $here "gunkata-modkit.spec")
& (Join-Path $here "dist\gunkata-modkit\gunkata-modkit.exe") version
# The kit's own asset packs travel as data; without them "build" stops with missing_builtin_packs.
foreach ($pack in "marines", "programs") {
  if (-not (Test-Path (Join-Path $here "dist\gunkata-modkit\_internal\packs\$pack\pack.json"))) { throw "the helper is missing packs\$pack" }
}
& (Join-Path $here "dist\gunkata-modkit\gunkata-modkit.exe") packs validate (Join-Path $here "dist\gunkata-modkit\_internal\packs\marines") | Out-Null
