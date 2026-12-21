@echo off
rem Rebuilds ONLY the Vulkan engine (applies scripts\patch_engine.py), then re-stages run\.
rem No admin needed. Log: logs\rebuild_engine.log
set "VCVARS=C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
if exist "%VCVARS%" goto havevc
echo vcvars64.bat not found at the path above - edit RUN_ME_rebuild_engine.bat
pause
exit /b 1
:havevc
call "%VCVARS%"
cd /d "%~dp0scripts"
if not exist "..\logs" mkdir "..\logs"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Transcript ..\logs\rebuild_engine.log -Force | Out-Null; .\02_build_engine.ps1; if ($LASTEXITCODE -ne 0) { Write-Host STOPPED; Stop-Transcript | Out-Null; exit 1 }; .\04_stage_run_folder.ps1; Stop-Transcript | Out-Null"
set LOG=rebuild_engine.log
if errorlevel 1 goto failed
echo.
echo Done. Launch run\play_vulkan_raster.bat. Log: logs\%LOG%
exit /b 0
:failed
echo.
echo BUILD FAILED - see logs\%LOG% (send it to Claude).
pause
exit /b 1
