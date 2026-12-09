@echo off
REM Double-click to start Seekbud. Keep this window open while you watch.
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -m seekbud %*
if errorlevel 1 pause
