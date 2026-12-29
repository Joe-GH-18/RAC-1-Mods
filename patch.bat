@echo off
rem Double-click to patch the game. Needs Python 3 from python.org.
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (python patch.py %*) else (py -3 patch.py %*)
pause
