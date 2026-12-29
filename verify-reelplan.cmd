@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py.exe >nul 2>nul
if not errorlevel 1 (
  py -3 -B -X utf8 tools\check_all.py
) else (
  python -B -X utf8 tools\check_all.py
)
set "rc=%errorlevel%"
if /i not "%~1"=="--no-pause" pause
exit /b %rc%
