# Build and stage. Transcript: build\logs\build_<target>.log
param(
  [ValidateSet("all","engine","game")][string]$Target = "all",
  [switch]$NoStage
)
. "$PSScriptRoot\common.ps1"
New-Item -ItemType Directory -Force "$BuildDir\logs" | Out-Null
$log = "$BuildDir\logs\build_$Target.log"
Start-Transcript $log -Force | Out-Null
$failed = $false
try {
  if ($Target -ne "game")   { & "$PSScriptRoot\build_engine.ps1" }
  if ($Target -ne "engine") { & "$PSScriptRoot\build_game.ps1" }
  if (-not $NoStage)        { & "$PSScriptRoot\stage.ps1" }
} catch {
  Write-Host "`nBUILD FAILED: $_" -ForegroundColor Red
  Write-Host "Nothing was staged after the failing step. Log: $log"
  $failed = $true
}
Stop-Transcript | Out-Null
if ($failed) { exit 1 }
Write-Host "Done. Log: $log"
