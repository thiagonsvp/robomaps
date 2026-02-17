@echo off
set /p city="Qual a cidade/região? (Ex: Barra da Tijuca, RJ): "
set /p niche="Qual o nicho? (Ex: Dentistas): "
set /p output="Nome do arquivo de saída? (Ex: leads_novo.xlsx): "

echo.
echo Iniciando busca por "%niche%" em "%city%"... e salvando em "%output%"
echo.

.\venv\Scripts\python.exe main.py --city "%city%" --niche "%niche%" --output "%output%"

echo.
echo Concluído! Pressione qualquer tecla para sair.
pause
