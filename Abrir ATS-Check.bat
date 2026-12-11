@echo off
rem Doble clic para abrir la app. La primera vez instala lo necesario.
title ATS-Check
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Preparando ATS-Check por primera vez. Puede tardar unos minutos...
    python -m venv .venv || goto error
)
".venv\Scripts\python.exe" -c "import streamlit, pdfplumber" 2>nul || (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
)

rem Si ya esta abierta, solo abro la pagina en vez de arrancar otra copia.
curl -s -f -o nul http://localhost:8501/_stcore/health && (
    start "" http://localhost:8501
    exit /b 0
)

echo Abriendo ATS-Check en el navegador. Para cerrarla, cierra esta ventana.
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 goto error
exit /b 0

:error
echo.
echo No se ha podido abrir. Comprueba que tienes Python 3.10 o posterior instalado.
pause
exit /b 1
