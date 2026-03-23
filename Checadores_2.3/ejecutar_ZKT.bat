@echo off
REM ==============================
REM Script para ejecutar Recuperar.py
REM ==============================

REM Ruta al Python instalado desde Microsoft Store
set PYTHON_PATH=C:\Users\Alejandro\AppData\Local\Microsoft\WindowsApps\python.exe

REM Ruta al script de Python
set SCRIPT_PATH=C:\Users\Alejandro\Desktop\ZKT\Recuperar.py

REM Cambiar a la carpeta del script
cd /d "C:\Users\Alejandro\Desktop\ZKT"

echo [%date% %time%] Iniciando sincronización ZKTeco...
"%PYTHON_PATH%" "%SCRIPT_PATH%"
echo [%date% %time%] Sincronización completada.
echo ---------------------------------------------

pause
