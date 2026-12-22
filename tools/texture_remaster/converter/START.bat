@echo off
title Gunman Chronicles texture converter
cd /d "%~dp0"
set "PY=%ProgramFiles%\Python314\python.exe"
if not exist "%PY%" (
  echo Python 3.14 was not found at "%PY%".
  pause
  exit /b 1
)
"%PY%" -I program\converter.py %*
echo.
pause
