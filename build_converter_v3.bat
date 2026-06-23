@echo off
setlocal
cd /d "%~dp0"

pyinstaller --clean --noconfirm converter_v3_onefile.spec

if errorlevel 1 (
    echo.
    echo Build failed. If PyInstaller is missing, run:
    echo conda install -c conda-forge pyinstaller
    exit /b 1
)

echo.
echo Build complete: dist\ConverterV3.exe
