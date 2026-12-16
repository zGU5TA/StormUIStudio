@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo        Storm UI Studio - Windows EXE
echo ==========================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo ERRO: Python nao foi encontrado.
    echo Instale Python 3.10 ou superior em https://www.python.org/downloads/
    echo Marque a opcao "Add Python to PATH" durante a instalacao.
    pause
    exit /b 1
)

echo [1/3] Instalando dependencias...
py -m pip install --upgrade pip
if errorlevel 1 goto error
py -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto error

echo.
echo [2/3] Construindo executavel...
py -m PyInstaller --noconfirm --clean --windowed --name "Storm UI Studio" --collect-all PySide6 --add-data "storm_ui_studio\svg_icons;svg_icons" --paths storm_ui_studio storm_ui_studio\main.py
if errorlevel 1 goto error

echo.
echo [3/3] Concluido!
echo O executavel esta em:
echo %CD%\dist\Storm UI Studio\Storm UI Studio.exe
echo.
echo Para distribuir, compacte a pasta inteira:
echo dist\Storm UI Studio
pause
exit /b 0

:error
echo.
echo A compilacao falhou. Leia a mensagem de erro acima.
pause
exit /b 1
