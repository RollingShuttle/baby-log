@echo off
REM Baby Log - set this computer up, once: a laptop beside the PC, or a new PC.
REM Python, Git and iCloud for Windows come first - guide\RUNNING.md, Part 5.
REM Safe to run again: it keeps config.yaml and skips what is already done.
cd /d "%~dp0"

REM Without Python, "python" is the Microsoft Store alias, which opens the Store and fails.
python -c "import sys" >nul 2>&1
if errorlevel 1 (
    echo Python is not installed, or not on the PATH.
    echo In PowerShell:  winget install -e --id Python.Python.3.12
    echo or from https://www.python.org/downloads/ - tick "Add python.exe to PATH".
    echo Then open a new window and run this again.
    echo.
    pause
    exit /b 1
)

python tools\install.py
if errorlevel 1 (
    echo.
    echo The install did not finish. The message above says why.
)
echo.
pause
