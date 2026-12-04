@echo off
setlocal
title Startup Lab setup
cd /d "%~dp0"
set "STUDIO_PY=.venv\Scripts\python.exe"
if not exist "%STUDIO_PY%" py -3 -m venv .venv
if not exist "%STUDIO_PY%" goto failed
"%STUDIO_PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
if "%~1"=="" (
    "%STUDIO_PY%" -X utf8 -B studio.py apply --paste-box
) else (
    "%STUDIO_PY%" -X utf8 -B studio.py %*
)
if errorlevel 1 goto failed
echo Completed.
pause
exit /b 0
:failed
echo Setup stopped. Review the message above.
pause
exit /b 1
