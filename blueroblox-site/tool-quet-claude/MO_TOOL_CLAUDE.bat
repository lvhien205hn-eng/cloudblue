@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw quet_lich_su_claude.py
    exit /b
)
where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 quet_lich_su_claude.py
    exit /b
)
where python >nul 2>nul
if %errorlevel%==0 (
    python quet_lich_su_claude.py
    exit /b
)
echo Khong tim thay Python 3 tren may nay.
echo Hay tai Python 3 tai: https://www.python.org/downloads/ (tich chon Add Python to PATH).
pause
