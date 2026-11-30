@echo off
REM Radar de precios: deja esta ventana abierta (o ponlo en Inicio para que arranque solo).
REM Pon tus claves aquí si las tienes:
REM set KEEPA_KEY=tu_clave_de_keepa
REM set NTFY_TOPIC=tu_tema_de_ntfy
cd /d "%~dp0"
:bucle
python alertas.py radar
echo El radar se detuvo. Reiniciando en 10 segundos...
timeout /t 10 >nul
goto bucle
