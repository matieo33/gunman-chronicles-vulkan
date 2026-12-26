# Run every automated check. Build first (scripts\build.ps1 -Target all -NoStage). None of these start the game.
. "$PSScriptRoot\common.ps1"
Enter-VisualStudio
$results = [ordered]@{}
function Step([string]$Name, [scriptblock]$Command) {
  Write-Host "`n== $Name"
  $global:LASTEXITCODE = 0
  try { & $Command | Out-Host; $results[$Name] = if ($LASTEXITCODE -eq 0) { "ok" } else { "FAILED" } }
  catch { Write-Host $_ -ForegroundColor Red; $results[$Name] = "FAILED" }
}
Step "Engine matches patches" { python -I "$PSScriptRoot\patches.py" check $EngineDir }
Step "Library matches patches" { python -I "$PSScriptRoot\patches.py" check $RtglDir }
Step "Documentation links"    { python -I "$PSScriptRoot\check_docs.py" }
Step "Engine/game ABI"        { python -I "$PSScriptRoot\check_abi.py" $EngineDir }
Step "Game DLLs load"         { ctest --test-dir "$BuildDir\x64" -C Release --output-on-failure --no-tests=error }
Step "SPIR-V validation"      {
  $spv = @(Get-ChildItem "$BuildDir\engine", "$BuildDir\engine\rt\shaders" -Filter *.spv -ErrorAction SilentlyContinue)
  if (-not $spv) { throw "no shaders in $BuildDir\engine" }
  $bad = @($spv | Where-Object { & "$env:VULKAN_SDK\Bin\spirv-val.exe" --target-env vulkan1.3 $_.FullName | Out-Host; $LASTEXITCODE -ne 0 })
  $global:LASTEXITCODE = $bad.Count
  "$($spv.Count) modules, $($bad.Count) invalid"
}
Write-Host ""
$results.GetEnumerator() | ForEach-Object { Write-Host ("{0,-26} {1}" -f $_.Key, $_.Value) }
if ($results.Values -contains "FAILED") { exit 1 }
