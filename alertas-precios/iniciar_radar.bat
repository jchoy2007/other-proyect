@echo off
REM Radar de precios: deja esta ventana abierta (o ponlo en Inicio para que arranque solo).
REM Pon tus claves aquí si las tienes:
REM set KEEPA_KEY=tu_clave_de_keepa
REM set NTFY_TOPIC=tu_tema_de_ntfy
REM set TELEGRAM_CANAL_TOKEN=token_de_BotFather
REM set TELEGRAM_CANAL=@tu_canal
REM set X_API_KEY=...
REM set X_API_SECRET=...
REM set X_ACCESS_TOKEN=...
REM set X_ACCESS_SECRET=...
cd /d "%~dp0"
:bucle
python alertas.py radar
echo El radar se detuvo. Reiniciando en 10 segundos...
timeout /t 10 >nul
goto bucle
