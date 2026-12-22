@echo off
rem Double-click: build (engine) and stage the run folder. See docs\development\BUILDING.md
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\build.ps1" -Target engine
if errorlevel 1 (pause & exit /b 1)
echo To play: run\play_vulkan_raster.bat or run\play_opengl.bat
