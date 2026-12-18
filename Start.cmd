@echo off
setlocal
set "PATH=%SystemRoot%\System32\WindowsPowerShell\v1.0;%SystemRoot%\System32;%PATH%"
cd /d "%~dp0"
title Motion Studio 4.1 beta 1
set "PY=.venv\Scripts\python.exe"
if exist ".venv\ready.txt" if exist "%PY%" goto tools
rem Reuse a completed V1 installation beside this directory or one level above.
for %%D in ("..\Motion_Studio_3.2_Windows" "..\Motion_Studio_3.1_Windows" "%USERPROFILE%\Desktop\Motion_Studio_3.1_Windows" ".." "..\Still_Unworthy_Motion_Studio_V3" "%USERPROFILE%\Desktop\Still_Unworthy_Motion_Studio_V3" "..\Still_Unworthy_Motion_Converter_V2" "..\Still_Unworthy_Motion_Converter_Windows" "%USERPROFILE%\Desktop\Still_Unworthy_Motion_Converter_Windows") do (
    if exist "%%~fD\yolo11n-seg.pt" if exist "%%~fD\.venv\ready.txt" if exist "%%~fD\.venv\Scripts\python.exe" (
        set "PY=%%~fD\.venv\Scripts\python.exe"
        echo Using your existing converter packages.
        goto tools
    )
)
echo Checking Windows, CPU and Python...
powershell.exe -NoProfile -Command "if (-not [Environment]::Is64BitOperatingSystem -or [Environment]::OSVersion.Version.Major -lt 10) {exit 1}; Write-Host (Get-CimInstance Win32_Processor).Name; if (-not ('CpuFeatureSU' -as [type])) { Add-Type -TypeDefinition 'public static class CpuFeatureSU { [System.Runtime.InteropServices.DllImport(\"kernel32.dll\")] public static extern bool IsProcessorFeaturePresent(uint n); }' }; if (-not [CpuFeatureSU]::IsProcessorFeaturePresent(39)) {exit 1}"
if errorlevel 1 goto incompatible
py -3.11 -c "import tkinter,struct; assert struct.calcsize('P')==8" >nul 2>&1
if not errorlevel 1 goto launcher
if exist "%LocalAppData%\Programs\Python\Python311\python.exe" goto local
echo Please install Python 3.11 for Windows 64-bit using the default options.
echo Run Start.cmd again after installation.
start "" "https://www.python.org/downloads/release/python-3119/"
pause
exit /b 1
:local
"%LocalAppData%\Programs\Python\Python311\python.exe" -m venv .venv
if errorlevel 1 goto fail
goto deps
:launcher
py -3.11 -m venv .venv
if errorlevel 1 goto fail
:deps
echo Installing CPU packages in this folder. The first run needs internet access.
"%PY%" -m pip install --upgrade pip
if errorlevel 1 goto fail
"%PY%" -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
"%PY%" engine.py
if errorlevel 1 goto fail
echo OK > ".venv\ready.txt"
:tools
call "%~dp0FindTools.cmd"
if defined MOTION_TOOLS goto upgrade
if exist ".tools\ready.txt" if exist ".tools\Scripts\python.exe" goto upgrade
echo Setting up the Motion Studio interface, downloader and video tools.
"%PY%" -m venv .tools
if errorlevel 1 goto fail
".tools\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
:upgrade
if exist ".tools\beta41.ready" goto launch
".tools\Scripts\python.exe" -m pip install --only-binary=:all: -r tools.txt
if errorlevel 1 goto fail
".tools\Scripts\python.exe" -c "import PySide6.QtWidgets, PySide6.QtMultimedia, imageio_ffmpeg, yt_dlp"
if errorlevel 1 goto fail
echo OK > ".tools\ready.txt"
echo Installing additional tracking and pose support...
".tools\Scripts\python.exe" -m pip install --no-deps --only-binary=:all: --no-binary=filterpy -r advanced.txt
if errorlevel 1 echo Extra trackers or pose unavailable. Run Optional.cmd later.
".tools\Scripts\python.exe" -m pip install --only-binary=:all: --no-deps -r anatomy.txt
if errorlevel 1 echo Anatomy unavailable. Run Optional.cmd later.
echo OK > ".tools\beta41.ready"
set "MOTION_TOOLS=%~dp0.tools"
:launch
echo Starting the converter. Keep this window open.
"%PY%" app.py
if errorlevel 1 goto fail
exit /b 0
:incompatible
echo Could not confirm Windows 10 or newer, 64-bit and AVX CPU support.
echo No packages were installed. See the guide for troubleshooting.
pause
exit /b 1
:fail
echo Could not finish. Please keep the error above for troubleshooting.
pause
exit /b 1
