@echo off
setlocal
set PYTHONUTF8=1
if "%~1"=="" (
    python -B "%~dp0latex_math.py" --pick
) else (
    python -B "%~dp0latex_math.py" "%~f1"
)
if errorlevel 1 pause
endlocal
