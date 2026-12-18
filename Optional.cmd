@echo off
setlocal
cd /d "%~dp0"
if not exist ".tools\ready.txt" (
 echo Run Start.cmd in this folder first.
 pause
 exit /b 1
)
echo Close Motion Studio before installing optional CPU trackers and audio preview.
".tools\Scripts\python.exe" -m pip install --only-binary=:all: --no-deps --no-binary=filterpy -r advanced.txt PySide6-Addons==6.7.3
if errorlevel 1 goto fail
".tools\Scripts\python.exe" -m pip install --only-binary=:all: --no-deps -r anatomy.txt
if errorlevel 1 goto fail
echo Installed. Restart Motion Studio.
pause
exit /b 0
:fail
echo Optional setup failed. Lightweight tracking and silent review remain available.
pause
exit /b 1
