. "$PSScriptRoot\config.ps1"; Need cmake; Need python
New-Item -ItemType Directory -Force $BuildDir | Out-Null
# Patched COPY of the decomp (original tree untouched): see scripts\patch_decomp.py
$patched = Join-Path $BuildDir "decomp_patched"
python -I "$PSScriptRoot\patch_decomp.py" "$DecompRoot" "$patched"
if ($LASTEXITCODE -ne 0) { Write-Host "patch_decomp.py FAILED"; exit 1 }
# Patched COPY of the engine's freevgui (static-init-order crash fix): see scripts\patch_freevgui.py
$fv = Join-Path $BuildDir "freevgui_patched"
python -I "$PSScriptRoot\patch_freevgui.py" "$EngineDir\3rdparty\freevgui" "$fv"
if ($LASTEXITCODE -ne 0) { Write-Host "patch_freevgui.py FAILED"; exit 1 }
$b = Join-Path $BuildDir "game"
cmake -S "$Root\game" -B $b -A x64 -DDECOMP_ROOT="$patched" -DENGINE_DIR="$EngineDir" -DFREEVGUI_DIR="$fv"
if ($LASTEXITCODE -ne 0) { Write-Host "cmake configure FAILED"; exit 1 }
cmake --build $b --config Release --parallel --target gunman_server gunman_client 2>&1 | Tee-Object "$BuildDir\game_build.log"
$rc = $LASTEXITCODE
Write-Host "Log: $BuildDir\game_build.log"
if ($rc -ne 0) { Write-Host "GAME BUILD FAILED"; exit 1 }
