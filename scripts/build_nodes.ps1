# Build the AI node graph of every map once, so "Node Graph out of Date. Rebuilding..." never appears in play.
# The shipped .nod files are 32-bit and cannot be read, so the game builds its own on the first visit to a map. This visits
# every map in a temporary copy of the game, then copies only the graphs into the run folder: saves and settings are not touched.
param([string]$GameDir, [string]$RunDir)
$given = @{} + $PSBoundParameters
. "$PSScriptRoot\common.ps1"
if ($given.GameDir) { $GameDir = $given.GameDir }
if ($given.RunDir)  { $RunDir  = $given.RunDir }
if (-not $GameDir) { $GameDir = "$Root\gamedata" }
$ErrorActionPreference = "Stop"
$GameDir = (Resolve-Path -LiteralPath $GameDir).ProviderPath.TrimEnd('\')

$maps = Get-ChildItem -LiteralPath "$GameDir\rewolf\maps" -Filter *.bsp | ForEach-Object { $_.BaseName.ToLower() } | Sort-Object
$work = Join-Path ([IO.Path]::GetTempPath()) "gunman_nodes_$PID"
& "$PSScriptRoot\stage.ps1" -GameDir $GameDir -RunDir $work | Out-Null
try {
  $cfg = @("wait 100") + ($maps | ForEach-Object { "map $_"; "wait 600" }) + "quit"
  Set-Content "$work\rewolf\nodes.cfg" $cfg -Encoding ASCII
  Write-Host "Building node graphs for $($maps.Count) maps. A small window opens and closes by itself; this takes several minutes."
  $line = "-rodir `"$GameDir`" -game rewolf -ref gl -windowed -width 640 -height 480 -nointro -nowriteconfig -log +volume 0 +MP3Volume 0 +exec nodes.cfg"
  Start-Process -FilePath "$work\xash3d.exe" -ArgumentList $line -WorkingDirectory $work -Wait

  $built = @(Get-ChildItem "$work\rewolf\maps\graphs" -Include *.nod, *.nrp -Recurse -ErrorAction SilentlyContinue)
  if (-not $built) { throw "No graphs were built. See $work\engine.log" }
  New-Item -ItemType Directory -Force "$RunDir\rewolf\maps\graphs" | Out-Null
  $built | Copy-Item -Destination "$RunDir\rewolf\maps\graphs" -Force
  Write-Host "$(@($built | Where-Object Extension -eq '.nod').Count) graphs copied to $RunDir\rewolf\maps\graphs"
  Remove-Item -Recurse -Force $work
} catch {
  Write-Host "Temporary copy kept for inspection: $work"
  throw
}
