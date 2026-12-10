@echo off
setlocal
cd /d "%~dp0"

set "PY_CMD=python"
where python >nul 2>&1
if errorlevel 1 (
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        set "PY_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    ) else (
        echo Python 3.12 not found. Please install Python 3.12+.
        pause
        exit /b 1
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    "%PY_CMD%" -m venv .venv
    ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
)

".venv\Scripts\python.exe" -m src.main --open %*
if errorlevel 1 (
    echo.
    echo Run failed. Check the error above.
    pause
)
