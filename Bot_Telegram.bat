@echo off
chcp 65001 >nul
title Agente Pro - Bot de Telegram

rem Ruta fija del proyecto (respaldo si el .bat se ejecuta desde otro lugar)
set "PROY=C:\Users\oswal\OneDrive\Escritorio\Claude\KAM pro"

rem 1) Intenta la carpeta donde vive este .bat
cd /d "%~dp0"

rem 2) Si ahi no hay venv, se va a la carpeta fija del proyecto
if not exist "venv\Scripts\python.exe" (
    echo [AVISO] No hay venv en: %CD%
    echo [AVISO] Cambiando a: %PROY%
    cd /d "%PROY%"
)

if not exist "venv\Scripts\python.exe" (
    echo.
    echo [ERROR] No se encontro venv\Scripts\python.exe
    echo Carpeta revisada: %CD%
    echo.
    echo Si la carpeta de arriba es la correcta, el venv esta danado o
    echo OneDrive no lo tiene descargado. Recrealo con:
    echo    python -m venv venv
    echo    venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

if not exist "telegram_bot_memoria.py" (
    echo.
    echo [ERROR] No se encontro telegram_bot_memoria.py en %CD%
    echo.
    pause
    exit /b 1
)

if not exist ".env" (
    echo.
    echo [ERROR] No se encontro el archivo .env en %CD%
    echo.
    pause
    exit /b 1
)

echo ==========================================================
echo   AGENTE PRO - Bot de Telegram
echo   Carpeta: %CD%
echo ==========================================================
echo.
echo   Ctrl+C para detener el bot.
echo.

venv\Scripts\python.exe telegram_bot_memoria.py

echo.
echo ==========================================================
echo   El bot se detuvo. Revisa el mensaje de arriba.
echo ==========================================================
pause
