@echo off
rem Self-elevates (needed for installers), then runs scripts\bootstrap_all.ps1
net session >nul 2>&1 || (powershell -NoProfile -Command "Start-Process -Verb RunAs -FilePath '%~f0'" & exit /b)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\bootstrap_all.ps1"
pause
