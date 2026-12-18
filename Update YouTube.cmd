@echo off
setlocal
cd /d "%~dp0"
call "%~dp0FindTools.cmd"
if not defined MOTION_TOOLS (
 echo Run Start.cmd first.
 pause
 exit /b 1
)
"%MOTION_TOOLS%\Scripts\python.exe" -m pip install --only-binary=:all: -U "yt-dlp[default]" deno
pause
