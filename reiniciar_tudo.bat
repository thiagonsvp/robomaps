@echo off
setlocal
cd /d "%~dp0"
echo Feche a instancia anterior do RoboMaps, se ela ainda estiver aberta.
start "" wscript.exe "%~dp0iniciar_silencioso.vbs"
echo RoboMaps iniciado em http://127.0.0.1:5000
timeout /t 3 >nul
