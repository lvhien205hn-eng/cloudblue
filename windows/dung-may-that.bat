@echo off
rem dung-may-that.bat - tat DUNG 3 dich vu may that (CB-MayThat-*), KHONG kill python hay adb khac
setlocal
set "CB_HOME=C:\blue"

echo Dang dung cac tien trinh CloudBlue may that (cpapi / cloudphoned / bluestream trong %CB_HOME%)...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$homeRx = [regex]::Escape('%CB_HOME%'); $p = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { ($_.Name -match '^pythonw?\.exe$') -and ($_.CommandLine -match $homeRx) -and ($_.CommandLine -match '(run\.py.?\s+(cpapi|cloudphoned)\.py|bluestream\.py)') }); if ($p.Count -eq 0) { Write-Host '  (khong thay tien trinh CloudBlue may that nao dang chay)' } else { foreach ($x in $p) { Write-Host ('  - dung PID ' + $x.ProcessId + ': ' + $x.CommandLine); Stop-Process -Id $x.ProcessId -Force -ErrorAction SilentlyContinue } }"

rem Dong dung 3 cua so cmd theo tieu de CB-MayThat-* (khong dung /T de khong anh huong adb server)
for %%T in ("CB-MayThat-cpapi" "CB-MayThat-cloudphoned" "CB-MayThat-bluestream") do (
  taskkill /FI "WINDOWTITLE eq %%~T*" /F >nul 2>&1
)

echo [OK] Da dung node CloudBlue may that (giu nguyen python khac va adb server).
endlocal
