@echo off
rem Rebuilds the engine (scripts\patch_engine.py) AND the 64-bit game DLLs (scripts\patch_decomp.py), then re-stages run\.
rem No admin needed. Log: logs\rebuild_all.log
set "VCVARS=C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
if exist "%VCVARS%" goto havevc
echo vcvars64.bat not found at the path above - edit RUN_ME_rebuild_all.bat
pause
exit /b 1
:havevc
call "%VCVARS%"
cd /d "%~dp0scripts"
if not exist "..\logs" mkdir "..\logs"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Transcript ..\logs\rebuild_all.log -Force | Out-Null; .\02_build_engine.ps1; if ($LASTEXITCODE -ne 0) { Write-Host STOPPED; Stop-Transcript | Out-Null; exit 1 }; .\03_build_game_dlls.ps1; if ($LASTEXITCODE -ne 0) { Write-Host STOPPED; Stop-Transcript | Out-Null; exit 1 }; .\04_stage_run_folder.ps1; Stop-Transcript | Out-Null"
set LOG=rebuild_all.log
if errorlevel 1 goto failed
echo.
echo Done. Launch run\play_vulkan_raster.bat. Log: logs\%LOG%
exit /b 0
:failed
echo.
echo BUILD FAILED - see logs\%LOG% (send it to Claude).
pause
exit /b 1
