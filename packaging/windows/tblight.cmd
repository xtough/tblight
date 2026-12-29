@echo off
setlocal
set "TB_LAUNCHER_DIR=%~dp0"
set "TB_PACKAGED=1"
"%~dp0runtime\python.exe" "%~dp0app\tblight.py" %*
set "TB_EXIT=%ERRORLEVEL%"
if "%~1"=="" if not "%TB_EXIT%"=="0" (
    echo.
    pause
)
exit /b %TB_EXIT%
