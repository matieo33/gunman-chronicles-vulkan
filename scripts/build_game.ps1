# Build gunman.dll, client.dll and dllprobe with CMake, then check that both DLLs load outside the engine.
. "$PSScriptRoot\common.ps1"
$ErrorActionPreference = "Stop"
Need python
Enter-VisualStudio
Need cmake
Invoke-Checked "Applying patches" { python -I "$PSScriptRoot\patches.py" apply $EngineDir }

# CMake refuses a cache made in another folder, so start it afresh after the project was moved or renamed.
$fresh = @()
$cache = "$BuildDir\x64\CMakeCache.txt"
if (Test-Path -LiteralPath $cache) {
  $m = Select-String -LiteralPath $cache -Pattern '^CMAKE_HOME_DIRECTORY:INTERNAL=(.+)$' | Select-Object -First 1
  if ($m -and $m.Matches[0].Groups[1].Value.Replace('/', '\') -ne $Root) { $fresh = @("--fresh"); Write-Host "The project folder has moved: configuring from scratch" }
}

$ErrorActionPreference = "Continue"   # Windows PowerShell turns redirected stderr lines into errors
Push-Location $Root
try {
  Invoke-Checked "CMake configure" { cmake @fresh --preset x64 "-DENGINE_DIR=$($EngineDir -replace '\\','/')" }
  Invoke-Checked "Game DLL build"  { cmake --build --preset release --parallel }
  Invoke-Checked "DLL load test"   { ctest --preset release }
} finally { Pop-Location }
