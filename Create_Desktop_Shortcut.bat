@echo off
setlocal
set "APPDIR=%~dp0"
set "PYTHONEXE="
where pythonw.exe >nul 2>nul
if not errorlevel 1 for /f "delims=" %%P in ('where pythonw.exe') do if not defined PYTHONEXE set "PYTHONEXE=%%P"
if not defined PYTHONEXE for /f "delims=" %%P in ('where python.exe') do if not defined PYTHONEXE set "PYTHONEXE=%%P"
if not defined PYTHONEXE (
  echo Python could not be found on PATH. Install Python or repair the launcher.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%APPDIR%Refresh_Desktop_Shortcut.ps1" -AppDirectory "%APPDIR%" -PythonExecutable "%PYTHONEXE%"
if errorlevel 1 echo Could not refresh the FlipStation desktop shortcut.
pause
