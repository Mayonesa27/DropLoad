@echo off
setlocal
cd /d "%~dp0"

echo Instalando PyInstaller si hace falta...
python -m pip install --upgrade pyinstaller || goto :error

echo Generando DropLoad 3.0.2 con iconos, yt-dlp y FFmpeg dentro del ejecutable...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name DropLoad ^
    --icon "assets\logo2.ico" ^
    --add-data "assets;assets" ^
    --add-data "ffmpeg_bin;ffmpeg_bin" ^
    --collect-all yt_dlp ^
    dropload.py || goto :error

echo.
echo Listo: dist\DropLoad.exe
echo FFmpeg va dentro del .exe y se copia a la carpeta de datos la primera vez.
exit /b 0

:error
echo.
echo El empaquetado ha fallado. Revisa los mensajes anteriores.
exit /b 1
