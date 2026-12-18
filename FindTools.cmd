@echo off
set "MOTION_TOOLS="
if exist ".tools\ready.txt" if exist ".tools\Scripts\python.exe" set "MOTION_TOOLS=%~dp0.tools"
exit /b 0
