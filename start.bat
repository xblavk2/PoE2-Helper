@echo off
setlocal
cd /d "%~dp0"

rem Runs PoE2-Helfer from source, without a console window. Needs Python 3.12 or newer.
where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 "%~dp0app.py" %*
    exit /b
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0app.py" %*
    exit /b
)

echo.
echo  Python was not found. / Python wurde nicht gefunden.
echo.
echo  Get it from https://www.python.org (version 3.12 or newer), then start this file again.
echo  Or use the ready-made download from the Releases page, it does not need Python.
echo.
pause
