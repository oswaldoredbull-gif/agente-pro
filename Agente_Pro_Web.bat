@echo off
chcp 65001 >nul
title Agente Pro - Dashboard Web (8510)
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo.
    echo [ERROR] No se encontro el entorno virtual.
    echo Este .bat debe estar DENTRO de la carpeta del proyecto.
    echo.
    pause
    exit /b 1
)

echo ==========================================================
echo   AGENTE PRO - Dashboard Web
echo   Abriendo en http://localhost:8510
echo ==========================================================
echo.
echo   Ctrl+C para detener el servidor.
echo.

venv\Scripts\python.exe -m streamlit run interfaz_web.py --server.port 8510

echo.
pause
