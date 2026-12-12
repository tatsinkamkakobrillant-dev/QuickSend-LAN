@echo off
setlocal
cd /d "%~dp0"
title QuickSend Shared Repository

where python >nul 2>nul
if errorlevel 1 (
    echo Python est introuvable.
    echo Installez Python 3.10 ou plus recent depuis https://www.python.org/downloads/
    echo Cochez "Add Python to PATH" pendant l'installation.
    pause
    exit /b 1
)

echo Demarrage du depot partage QuickSend...
python main.py --mode server %*
if errorlevel 1 pause
endlocal
