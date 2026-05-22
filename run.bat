@echo off
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    set "PYTHON=.venv\Scripts\python.exe"
) else (
    python -m venv .venv
    set "PYTHON=.venv\Scripts\python.exe"
)

"%PYTHON%" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo 正在安装运行环境，请稍等...
    "%PYTHON%" -m pip install -r requirements.txt
)

"%PYTHON%" -m app.main
pause
