# Put adb for Windows into app\vendor\platform-tools\, where the app's bundle picks it up.
#   pwsh -File app\vendor\fetch-adb.ps1 [-Source C:\path\to\platform-tools]
# With -Source the files are copied from a platform-tools folder already on this computer (as fetch-adb.sh does).
# Without it, Google's own "SDK Platform-Tools" archive is downloaded from dl.google.com and unpacked.
# Either way adb.exe must carry a valid signature of Google's, and only the files adb needs are kept:
# adb.exe, AdbWinApi.dll, AdbWinUsbApi.dll, NOTICE.txt (it must ship with adb) and source.properties (the version).
param([string]$Source = "")
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $here "platform-tools"
$url = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"

$scratch = $null
if (-not $Source) {
  $scratch = Join-Path ([System.IO.Path]::GetTempPath()) ("gunkata-adb-" + [System.Guid]::NewGuid().ToString("N"))
  New-Item -ItemType Directory -Path $scratch | Out-Null
  $zip = Join-Path $scratch "platform-tools.zip"
  Write-Host "Downloading $url"
  Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
  Write-Host ("sha256 of the archive: " + (Get-FileHash -Algorithm SHA256 $zip).Hash.ToLower())
  Expand-Archive -Path $zip -DestinationPath $scratch
  $Source = Join-Path $scratch "platform-tools"
}
foreach ($name in "adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll", "NOTICE.txt") {
  if (-not (Test-Path (Join-Path $Source $name))) { throw "$Source has no $name" }
}
$signature = Get-AuthenticodeSignature (Join-Path $Source "adb.exe")
if ($signature.Status -ne "Valid" -or $signature.SignerCertificate.Subject -notmatch "Google") {
  throw "adb.exe is not validly signed by Google (status $($signature.Status), signer $($signature.SignerCertificate.Subject))"
}
Write-Host "adb.exe is signed by: $($signature.SignerCertificate.Subject)"
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
New-Item -ItemType Directory -Path $out | Out-Null
foreach ($name in "adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll", "NOTICE.txt", "source.properties") {
  if (Test-Path (Join-Path $Source $name)) { Copy-Item (Join-Path $Source $name) (Join-Path $out $name) }
}
if ($scratch) { Remove-Item -Recurse -Force $scratch }
# adb must start from this folder alone: a library it needs and that was not copied shows here.
& (Join-Path $out "adb.exe") version
if ($LASTEXITCODE -ne 0) { throw "the copied adb.exe does not start" }
Get-ChildItem $out | Format-Table Name, Length
Select-String -Path (Join-Path $out "source.properties") -Pattern "Pkg.Revision" | ForEach-Object { $_.Line }
