@echo off
rem Fast path: rebuild gunman.dll + client.dll, stage the run folder, then PROBE client_amd64.dll outside the engine.
rem No installs, no engine rebuild, no admin needed.
setlocal
set "VCVARS=C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
if not exist "%VCVARS%" ( echo vcvars64.bat not found - run RUN_ME_bootstrap.bat once first. & pause & exit /b 1 )
call "%VCVARS%"
cd /d "%~dp0scripts"
if not exist "%~dp0logs" mkdir "%~dp0logs"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Transcript -Path '%~dp0logs\rebuild_game.log' -Force | Out-Null; .\03_build_game_dlls.ps1; .\04_stage_run_folder.ps1; Stop-Transcript | Out-Null"
if errorlevel 1 goto failed
echo.
echo ---- probing client_amd64.dll outside the engine ----
if not exist "%~dp0build\tools" mkdir "%~dp0build\tools"
pushd "%~dp0build\tools"
cl /nologo /O1 /Fe:dllprobe.exe "%~dp0tools\dllprobe.c" user32.lib > "%~dp0logs\probe_build.txt" 2>&1
popd
"%~dp0build\tools\dllprobe.exe" "%~dp0run\rewolf\cl_dlls\client_amd64.dll" > "%~dp0logs\probe_client.txt" 2>&1
type "%~dp0logs\probe_client.txt"
echo.
echo Done. Logs: logs\rebuild_game.log, build\game_build.log, logs\probe_client.txt
echo To play: run\play_vulkan_raster.bat
exit /b 0
:failed
echo.
echo BUILD FAILED - see logs\rebuild_game.log and build\game_build.log (send them to Claude).
pause
exit /b 1
