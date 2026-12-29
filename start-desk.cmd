@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py.exe >nul 2>nul
if not errorlevel 1 (
  py -3 -B -X utf8 -m reelplan.desk serve --picker %*
) else (
  python -B -X utf8 -m reelplan.desk serve --picker %*
)
if errorlevel 1 (
  echo Please install Python 3.10 or newer and retry. See docs\desk.md for help.
  pause
  exit /b 1
)
