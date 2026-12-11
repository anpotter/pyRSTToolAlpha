@echo off
setlocal
cd /d "%~dp0src"

where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 main.py %*
    exit /b 0
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw main.py %*
    exit /b 0
)

where py >nul 2>nul
if %errorlevel%==0 (
    start "" py -3 main.py %*
    exit /b 0
)

where python >nul 2>nul
if %errorlevel%==0 (
    start "" python main.py %*
    exit /b 0
)

echo Error: Python 3 is required to run rstdraw.
echo Please install Python 3 from https://python.org and try again.
pause
exit /b 1
