@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Ambiente virtual nao encontrado. Execute setup.bat primeiro.
    pause
    exit /b 1
)
echo Iniciando CRM local em http://127.0.0.1:5000
echo Pressione CTRL+C para parar.
".venv\Scripts\python.exe" app.py
if errorlevel 1 pause
