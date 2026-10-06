@echo off
setlocal
set "PROJECT=%~dp0"
set "TENNIS_PYTHON=%PROJECT%.venv\Scripts\python.exe"
set "YOLO_CONFIG_DIR=%PROJECT%.venv"
if not exist "%TENNIS_PYTHON%" (
  echo CourtSight Python environment is missing: %TENNIS_PYTHON%
  pause
  exit /b 1
)

set "NPM=npm.cmd"
where npm.cmd >nul 2>nul
if errorlevel 1 (
  set "NODE_DIR=C:\Program Files\Microsoft Visual Studio\2022\Community\MSBuild\Microsoft\VisualStudio\NodeJs"
  if not exist "%NODE_DIR%\npm.cmd" (
    echo npm.cmd was not found. Install Node.js and add it to PATH.
    pause
    exit /b 1
  )
  set "PATH=%NODE_DIR%;%PATH%"
  set "NPM=%NODE_DIR%\npm.cmd"
)

pushd "%PROJECT%frontend"
call "%NPM%" run dev
set "RESULT=%ERRORLEVEL%"
popd
exit /b %RESULT%
