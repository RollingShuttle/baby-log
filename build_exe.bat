@echo off
REM Builds "Baby Log.exe" - one file, no console window.
REM It lands in THIS folder, beside config.yaml and data\, because those are yours and the app
REM looks for them next to itself. Only needed when the code changes.
REM
REM The icon and static paths are absolute because --specpath moves the build directory and
REM PyInstaller resolves relative paths against it, not against this file.
cd /d "%~dp0"

python -m pip install --quiet --disable-pip-version-check pyinstaller
if errorlevel 1 goto :fail

REM The exe is dated by when the build began (bundle.mark_built), so a file saved while it runs
REM still reads as newer than the exe and Update now rebuilds it.
for /f %%t in ('python -c "import time; print(time.time())"') do set "BUILD_STARTED=%%t"

python -m PyInstaller --noconfirm --clean --windowed --onefile ^
  --name "Baby Log" ^
  --icon "%~dp0icon.ico" ^
  --add-data "%~dp0static;static" ^
  --add-data "%~dp0docs\core.js;docs" ^
  --add-data "%~dp0i18n\strings.json;i18n" ^
  --hidden-import pystray._win32 ^
  --distpath "%~dp0." ^
  --workpath "%~dp0build" ^
  --specpath "%~dp0build" ^
  launch.py
if errorlevel 1 goto :fail
python -c "import sys, bundle; bundle.mark_built(sys.argv[1], float(sys.argv[2]))" "%~dp0Baby Log.exe" %BUILD_STARTED%

echo.
echo Built: "Baby Log.exe"
echo Run  python tools\make_shortcut.py  to point the Desktop icon at it.
pause
exit /b 0

:fail
echo.
echo The build failed. The messages above say why.
pause
exit /b 1
