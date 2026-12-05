@echo off
rem chay-may-that.bat - chay node CloudBlue CHI MAY THAT (EMU=none / MAY_CHINH=1) khong can panel
setlocal
set "CB_HOME=C:\blue"
set "BLUE_HOME=%CB_HOME%"
set "ADB_LOCAL_TRANSPORT_MAX_PORT=5553"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
set "PY=%CB_HOME%\venv\Scripts\python.exe"
set "ADB=%CB_HOME%\platform-tools\adb.exe"

if not exist "%PY%" (
  echo [LOI] Khong tim thay Python venv: %PY%
  echo Hay chay bo cai voi tham so -MayChinh truoc: setup.ps1 -Node winN -MayChinh
  exit /b 1
)
if not exist "%CB_HOME%\cloudphone.conf" (
  echo [LOI] Khong tim thay cau hinh: %CB_HOME%\cloudphone.conf
  exit /b 1
)

cd /d "%CB_HOME%"
set "PATH=%CB_HOME%\platform-tools;%PATH%"

rem Kiem tra adb server dang chay (KHONG kill adb cua may tinh) - 05/12: bo ngoac trong echo (lam vo khoi if)
netstat -ano -p TCP | findstr /R /C:"127\.0\.0\.1:5037 .*LISTENING" >nul 2>&1
if not errorlevel 1 goto adb_co_san
if not exist "%ADB%" goto adb_thieu
echo [OK] Khoi dong adb server: %ADB%
"%ADB%" start-server
goto adb_xong
:adb_thieu
echo [!] Khong thay %ADB% - hay kiem tra platform-tools
goto adb_xong
:adb_co_san
echo [OK] Dang dung adb server dang chay san tren cong 5037 - khong kill adb.
if exist "%ADB%" "%ADB%" version | findstr /I /C:"Android Debug Bridge version"
:adb_xong

rem Kiem tra cong 8010 truoc khi bat cpapi (MAY_CHINH: chi bao, khong kill)
netstat -ano -p TCP | findstr /R /C:":8010 .*LISTENING" >nul 2>&1
if not errorlevel 1 (
  echo [!] Cong 8010 dang ban - khong kill tien trinh khac. Kiem tra lai hoac chay dung-may-that.bat truoc.
)

echo [1/3] Bat cpapi (cong bao ve :8010)...
start "CB-MayThat-cpapi" /min /d "%CB_HOME%" cmd /k ""%PY%" -u "%CB_HOME%\run.py" cpapi.py"
timeout /t 2 /nobreak >nul

echo [2/3] Bat cloudphoned (nhan don may that)...
start "CB-MayThat-cloudphoned" /min /d "%CB_HOME%" cmd /k ""%PY%" -u "%CB_HOME%\run.py" cloudphoned.py"
timeout /t 2 /nobreak >nul

echo [3/3] Bat bluestream (phat hinh scrcpy)...
start "CB-MayThat-bluestream" /min /d "%CB_HOME%" cmd /k ""%PY%" -u "%CB_HOME%\bluestream.py""

echo.
echo [OK] Da bat 3 cua so thu nho: CB-MayThat-cpapi, CB-MayThat-cloudphoned, CB-MayThat-bluestream.
echo      De dung an toan (khong kill python khac): chay dung-may-that.bat
endlocal
