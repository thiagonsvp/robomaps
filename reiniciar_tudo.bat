@echo off
echo Parando o servidor antigo...
taskkill /F /IM python.exe /T
timeout /t 2 >nul
echo Servidor parado.
echo.
echo Iniciando nova versao...
start "" "c:\Users\Windows\Documents\Robo_Maps\iniciar_silencioso.vbs"
echo.
echo ==========================================
echo PRONTO! O sistema foi reiniciado.
echo Pode voltar ao navegador e recarregar a pagina.
echo ==========================================
pause
