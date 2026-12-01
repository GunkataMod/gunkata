# Build the mod-kit helper and the share helper for Windows into app\helper\dist\gunkata-modkit\.
#   pwsh -File app\helper\build.ps1 [-Python C:\path\to\python.exe]
# The same steps and the same checks as build.sh. The Python must be 3.12: -Python, then GUNKATA_HELPER_PYTHON,
# then the launcher's (py -3.12), then "python" on the PATH. It runs in the GitHub Actions workflow
# (.github/workflows/windows-build.yml); it has not been run on a person's own Windows computer.
param([string]$Python = "")
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

# A program that ends with an error stops the script: PowerShell does not do that by itself.
function Invoke-Checked {
  param([Parameter(Mandatory)][string]$Program, [string[]]$Arguments = @())
  & $Program @Arguments
  if ($LASTEXITCODE -ne 0) { throw "$Program $($Arguments -join ' ') ended with $LASTEXITCODE" }
}

if (-not $Python) { $Python = $env:GUNKATA_HELPER_PYTHON }
if (-not $Python -and (Get-Command py -ErrorAction SilentlyContinue)) {
  $found = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
  if ($LASTEXITCODE -eq 0 -and $found) { $Python = "$found".Trim() }
}
if (-not $Python) { $Python = (Get-Command python -ErrorAction Stop).Source }
Invoke-Checked $Python @("-c", "import sys; assert sys.version_info[:2] == (3, 12), 'the helper is built with Python 3.12, this is ' + sys.version")
$base = (& $Python -c "import sys; print(sys.base_prefix)").Trim()
Write-Host "Helper Python: $(& $Python -c 'import platform; print(platform.python_version())') in $base"

# A venv made from another Python is made again from this one.
$venv = Join-Path $here "build\venv"
$py = Join-Path $venv "Scripts\python.exe"
if (Test-Path $py) {
  $venvBase = (& $py -c "import sys; print(sys.base_prefix)" 2>$null)
  if ($LASTEXITCODE -ne 0 -or "$venvBase".Trim() -ne $base) { Remove-Item -Recurse -Force $venv }
}
if (-not (Test-Path $py)) { Invoke-Checked $Python @("-m", "venv", $venv) }
Invoke-Checked $py @("-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", (Join-Path $here "requirements.txt"))

$dist = Join-Path $here "dist\gunkata-modkit"
if (Test-Path $dist) { Remove-Item -Recurse -Force $dist }
# PYTHONHASHSEED fixes the order PyInstaller writes its archive in, so two builds give the same files.
$env:PYTHONHASHSEED = "1"
Invoke-Checked $py @("-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--distpath", (Join-Path $here "dist"),
                     "--workpath", (Join-Path $here "build\work"), (Join-Path $here "gunkata-modkit.spec"))

$modkit = Join-Path $dist "gunkata-modkit.exe"
$share = Join-Path $dist "gunkata-share.exe"
Invoke-Checked $modkit @("version")
# The kit's own asset packs travel as data; a helper without them refuses every build (missing_builtin_packs).
foreach ($pack in "marines", "programs") {
  $folder = Join-Path $dist "_internal\packs\$pack"
  if (-not (Test-Path (Join-Path $folder "pack.json"))) { throw "gunkata-modkit is missing packs\$pack" }
  $read = (& $modkit packs validate $folder) -join "`n"
  if ($LASTEXITCODE -ne 0 -or $read -notmatch '"ok": true') { throw "gunkata-modkit cannot read its own pack ${pack}: $read" }
}
$key = (& $modkit packs key) -join "`n"
if ($LASTEXITCODE -ne 0 -or $key -notmatch '"ok": true') { throw "gunkata-modkit cannot name the default build: $key" }
Write-Host "gunkata-modkit: packs ok"
# The descriptions of the game's builds (kit/platforms/) are a package the kit binds to when it starts.
$builds = (& $modkit platforms) -join "`n"
if ($LASTEXITCODE -ne 0 -or $builds -notmatch '"default": "quest-1.6.0.2"') { throw "gunkata-modkit does not carry the build descriptions (kit/platforms): $builds" }
if ($builds -notmatch '"id": "steam-windows-1.6.0.3", "status": "supported"') { throw "gunkata-modkit does not carry the Steam description as supported: $builds" }
# Every gun of the kit's list (pw_gun.GUNS) is built from its OBJ, which travels as data beside the kit's modules.
foreach ($obj in @("boltgun.obj", "magnum.obj", "boltgun_mk2.obj", "blaster.obj", "lasersword.obj", "flintlock.obj", "revolver.obj", "magnum_shot_cc0.wav", "magnum_reload_cc0.wav", "boltgun_reload_cc0.wav", "flintlock_shot_pan_cc0.wav", "flintlock_shot_flash_cc0.wav", "flintlock_shot_musket_cc0.wav", "flintlock_reload_ratchet_cc0.wav", "flintlock_reload_halfcock_cc0.wav", "revolver_shot_service_cc0.wav", "revolver_shot_blackpowder_cc0.wav", "revolver_shot_range_cc0.wav", "revolver_reload_break_cc0.wav", "revolver_reload_clicks_cc0.wav")) {
  if (-not (Test-Path (Join-Path $dist "_internal\$obj"))) { throw "gunkata-modkit is missing $obj" }
}
$guns = (& $modkit guns) -join "`n"
if ($LASTEXITCODE -ne 0 -or $guns -notmatch '"default": \["Boltgun", "Magnum", "Blaster", "Laser Sword", "Flintlock", "Revolver"\]') { throw "gunkata-modkit cannot list its guns: $guns" }
Write-Host "gunkata-modkit: guns and build descriptions ok"
& $share validate --help | Out-Null
if ($LASTEXITCODE -ne 0) { throw "gunkata-share does not start" }
Write-Host "gunkata-share: ok"
# The share helper draws preview frames with files it loads from their paths; a missing one only shows when a level is packed.
foreach ($name in "preview_scene.py", "target_pose.py", "enemy_models.py", "scene.py") {
  if (-not (Test-Path (Join-Path $dist "_internal\$name"))) { throw "gunkata-share is missing $name" }
}
$bytes = (Get-ChildItem -Recurse -File $dist | Measure-Object -Property Length -Sum).Sum
Write-Host ("{0:N1} MB in {1}" -f ($bytes / 1MB), $dist)
