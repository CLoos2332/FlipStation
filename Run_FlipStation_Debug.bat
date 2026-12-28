@echo off
cd /d "%~dp0"
python flipstation.py
if errorlevel 1 echo FlipStation exited with an error.
pause
