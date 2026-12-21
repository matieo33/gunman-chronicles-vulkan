. "$PSScriptRoot\config.ps1"; Need git
if (-not (Test-Path $EngineDir)) {
  New-Item -ItemType Directory -Force (Split-Path $EngineDir) | Out-Null
  git clone --branch $EngineBranch $EngineRepo $EngineDir
}
Push-Location $EngineDir
git fetch origin $EngineBranch
git checkout $EngineCommit
git submodule update --init --recursive
Pop-Location
Write-Host "Engine at $EngineCommit"
