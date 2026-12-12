@echo off
rem ======================================================================
rem  Đóng gói app PC cho khách: dist\CloudBluePC\CloudBluePC.exe + dist\CloudBluePC.zip
rem  Cần Python 3.12 (python.org). Chạy: bấm đúp build.bat
rem ======================================================================
cd /d %~dp0
py -3.12 -m pip install --upgrade pip
py -3.12 -m pip install --upgrade pyinstaller av pygame-ce numpy pillow aiortc
py -3.12 -m PyInstaller --noconfirm --clean --windowed --name CloudBluePC --collect-submodules av --collect-submodules aiortc --collect-submodules aioice --collect-all pylibsrtp --collect-all google_crc32c --icon icon.png --add-data "icon.png;." --add-data "icon_noel.png;." --add-data "fonts;fonts" bluepc.py
if errorlevel 1 goto :err
powershell -NoProfile -Command "Compress-Archive -Force -Path dist\CloudBluePC -DestinationPath dist\CloudBluePC.zip"
echo.
echo XONG: dist\CloudBluePC\CloudBluePC.exe  va  dist\CloudBluePC.zip
pause
exit /b 0
:err
echo LOI khi dong goi - chup man hinh gui ho tro
pause
exit /b 1
