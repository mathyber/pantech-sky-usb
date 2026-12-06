@echo off
rem Double-click: live phone screen on the PC, mouse instead of the touchscreen.
rem Optional argument: zoom factor, e.g. run_remote_touch.bat 3
rem Setup: README.md (cable, driver).
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
set "PYW=.venv\Scripts\pythonw.exe"

if not exist "%PY%" (
    echo Creating .venv ...
    python -m venv .venv || goto :fail
)

"%PY%" -c "import usb, libusb_package, numpy" 2>nul
if errorlevel 1 (
    echo Installing pyusb, libusb-package, numpy into .venv ...
    "%PY%" -m pip install -q pyusb libusb-package numpy || goto :fail
)

set "SCALE=%~1"
if "%SCALE%"=="" set "SCALE=2"
start "" "%PYW%" -m apps.remote_touch --scale %SCALE%
exit /b 0

:fail
echo.
echo Setup failed, see the messages above.
pause
exit /b 1
