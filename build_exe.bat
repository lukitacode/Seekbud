@echo off
REM Builds dist\Seekbud.exe (optional). Run from this folder.
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -m pip install -r requirements.txt pyinstaller || goto :error
%PY% -m PyInstaller --noconfirm --onefile --console --name Seekbud --add-data "seekbud\static;seekbud\static" seekbud_launcher.py || goto :error
echo.
echo Built dist\Seekbud.exe
goto :eof
:error
echo Build failed.
pause
