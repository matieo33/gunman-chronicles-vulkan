# Build gunman.dll, client.dll and dllprobe with CMake, then check that both DLLs load outside the engine.
. "$PSScriptRoot\common.ps1"
$ErrorActionPreference = "Stop"
Need python
Enter-VisualStudio
Need cmake
Invoke-Checked "Applying patches" { python -I "$PSScriptRoot\patches.py" apply $EngineDir }

$ErrorActionPreference = "Continue"   # Windows PowerShell turns redirected stderr lines into errors
Push-Location $Root
try {
  Invoke-Checked "CMake configure" { cmake --preset x64 "-DENGINE_DIR=$($EngineDir -replace '\\','/')" }
  Invoke-Checked "Game DLL build"  { cmake --build --preset release --parallel }
  Invoke-Checked "DLL load test"   { ctest --preset release }
} finally { Pop-Location }
