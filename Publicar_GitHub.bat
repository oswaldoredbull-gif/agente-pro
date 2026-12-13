@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Publicar en GitHub - agente-pro
where git >nul 2>&1
if errorlevel 1 (
  echo No encuentro git en esta PC. Instala Git for Windows: https://git-scm.com/download/win
  pause
  exit /b 1
)
echo === Publicar en GitHub: oswaldoredbull-gif/agente-pro (rama main) ===
echo.
set CAMBIOS=
for /f "delims=" %%i in ('git status --porcelain') do set CAMBIOS=1
if defined CAMBIOS (
  echo Estos archivos cambiaron y se van a subir:
  git status --short
  echo.
  choice /m "Publicarlos"
  if errorlevel 2 exit /b 0
  git add -A
  git commit -m "Actualizacion %date% %time:~0,5%"
)
git push -u origin main
set RESULTADO=%errorlevel%
echo.
if %RESULTADO%==0 (
  echo LISTO: publicado. Streamlit Cloud y el bot en Render se actualizan solos en 1 a 3 minutos.
) else (
  echo ERROR: no se pudo publicar. Revisa el mensaje de arriba.
)
echo.
pause
