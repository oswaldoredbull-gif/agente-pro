@echo off
chcp 65001 >nul
title Agente Pro - Consola
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo.
    echo [ERROR] No se encontro el entorno virtual.
    echo Este .bat debe estar DENTRO de la carpeta del proyecto.
    echo.
    pause
    exit /b 1
)

venv\Scripts\python.exe agente_pro_ultimate.py

echo.
pause
