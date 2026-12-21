# Copies the master skills (.agents\skills) into .kiro\skills so Kiro can discover them.
# Run:  powershell -ExecutionPolicy Bypass -File .agents\scripts\sync-kiro.ps1
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$src  = Join-Path $root ".agents\skills"
$dst  = Join-Path $root ".kiro\skills"
if (-not (Test-Path $src)) { throw "No skills folder at $src" }
New-Item -ItemType Directory -Force -Path $dst | Out-Null
$count = 0
Get-ChildItem $src -Directory | ForEach-Object {
  $target = Join-Path $dst $_.Name
  if (Test-Path $target) { Remove-Item $target -Recurse -Force }
  Copy-Item $_.FullName $target -Recurse
  $count++
}
Write-Host "Synced $count skills: .agents\skills -> .kiro\skills"
