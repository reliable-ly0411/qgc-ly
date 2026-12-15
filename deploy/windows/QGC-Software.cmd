@echo off
setlocal DisableDelayedExpansion
if not exist "%~dp0QGroundControl.exe" exit /b 2
set "QT_QUICK_BACKEND=software"
set "QT_OPENGL=software"
set "QSG_RENDER_LOOP=basic"
start "" "%~dp0QGroundControl.exe"
