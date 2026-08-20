@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Ambiente virtual nao encontrado. Execute setup.bat primeiro.
    pause
    exit /b 1
)
set /p city="Qual a cidade/regiao? (Ex: Barra da Tijuca, RJ): "
set /p niche="Qual o nicho? (Ex: Dentistas): "
set /p output="Nome do arquivo de saida? (Ex: leads_novo.xlsx): "
".venv\Scripts\python.exe" main.py --city "%city%" --niche "%niche%" --output "%output%"
pause
