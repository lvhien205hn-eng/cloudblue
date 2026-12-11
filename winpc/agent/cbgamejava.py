# -*- coding: utf-8 -*-
# =====================================================================================================
#  cbgamejava.py — CloudBlue Game Java cho VPS ảo hoá (agent 07.12j+)
#  Tự cài Java 8 Eclipse Temurin JRE x64 + MicroEmulator 2.0.4 gốc + tool giao diện WinForms (PS 4.0+)
#  để khách kéo thả file .jar / .jad vào là chơi được. Nhà phát hành: CloudBlue.
#  Chỉ dùng thư viện chuẩn Python; không import pcagent để tránh vòng lặp import.
# =====================================================================================================
import glob, hashlib, json, os, shutil, ssl, subprocess, tempfile, urllib.request

GJ_VER = "1.1"
JRE_URL = "https://github.com/adoptium/temurin8-binaries/releases/download/jdk8u514-b01/OpenJDK8U-jre_x64_windows_hotspot_8u514b01.msi"
JRE_SHA = "595e113a6e208b032c092c23c5527fc811ba9cf7e7d5fe61184ec7a163a305bc"
JRE_SIGNER = "Eclipse Foundation"
JRE_MIN_BYTES = 20 << 20
ME_URL = "https://repo1.maven.org/maven2/org/microemu/microemulator/2.0.4/microemulator-2.0.4.jar"
ME_SHA = "dbd5f3eb8365d3e839d6a203149e0e3776fc1a0585e16ac1fc23f76c9fcae1c6"
ME_SIZE = 643996
APP_DIR = r"C:\Program Files\CloudBlue Game Java"
LIB_DIR = r"C:\Users\Public\Documents\CloudBlue Game Java"

PS1_NAME = "CloudBlueGameJava.ps1"
JAR_NAME = "microemulator.jar"
ICO_NAME = "cloudblue-game-java.ico"
PS1_PATH = APP_DIR + "\\" + PS1_NAME
JAR_PATH = APP_DIR + "\\" + JAR_NAME
ICO_PATH = APP_DIR + "\\" + ICO_NAME
DESKTOP_LNK = r"C:\Users\Public\Desktop\CloudBlue Game Java.lnk"
MSI_FILE = "cb-temurin8.msi"
MSI_TIMEOUT_S = 900
REG_TIMEOUT_S = 120
SIG_TIMEOUT_S = 180              # 11.12a: timeout kiểm chữ ký Authenticode (máy yếu / PowerShell khởi động chậm)
GJ_MAX_TRIES = 5                 # 11.12a: thất bại 5 lần → thôi

_HERE = os.path.dirname(os.path.abspath(__file__))


def find_javaw(exists=os.path.isfile, env=None, glob_fn=glob.glob):
    """Hàm thuần: tìm javaw.exe theo thứ tự ưu tiên → đường dẫn hoặc None.
       1. C:\\Program Files\\Eclipse Adoptium\\jre-8*\\bin\\javaw.exe
       2. %JAVA_HOME%\\bin\\javaw.exe
       3. C:\\Program Files\\Java\\jre*\\bin\\javaw.exe và C:\\Program Files (x86)\\Java\\jre*\\bin\\javaw.exe"""
    env_map = os.environ if env is None else env
    try:
        for p in sorted(glob_fn(r"C:\Program Files\Eclipse Adoptium\jre-8*\bin\javaw.exe") or [], reverse=True):
            if exists(p):
                return p
    except Exception:
        pass
    try:
        jh = str(env_map.get("JAVA_HOME") or "").strip().rstrip("\\/")
        if jh:
            cand = jh + r"\bin\javaw.exe"
            if exists(cand):
                return cand
    except Exception:
        pass
    for pat in (r"C:\Program Files\Java\jre*\bin\javaw.exe",
                r"C:\Program Files (x86)\Java\jre*\bin\javaw.exe"):
        try:
            for p in sorted(glob_fn(pat) or [], reverse=True):
                if exists(p):
                    return p
        except Exception:
            pass
    return None


def gj_state(done, installed):
    """Hàm thuần: xét trạng thái cài CloudBlue Game Java từ logs\\gamejava.done và đủ file trên máy.
       → 'done' | 'present' | 'give_up' | 'need'."""
    d = None
    if isinstance(done, dict):
        d = done
    elif isinstance(done, str) and done.strip():
        try:
            j = json.loads(done)
            if isinstance(j, dict):
                d = j
        except Exception:
            d = None
    if d and d.get("ok") is True:
        return "done"
    if installed:
        return "present"
    if d:
        try:
            tries = int(d.get("tries") or 0)
        except (TypeError, ValueError):
            tries = 0
        if tries >= GJ_MAX_TRIES:
            return "give_up"
    return "need"


GUI_PS1 = r'''param(
    [string]$Game = "",
    [switch]$Register,
    [switch]$Repair,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"

$JRE_URL    = "__JRE_URL__"
$JRE_SHA    = "__JRE_SHA__"
$JRE_SIGNER = "__JRE_SIGNER__"
$ME_URL     = "__ME_URL__"
$ME_SHA     = "__ME_SHA__"
$APP_DIR    = "__APP_DIR__"
$LIB_DIR    = "__LIB_DIR__"
$GJ_VER     = "__GJ_VER__"

$GAMES_DIR  = Join-Path $LIB_DIR "games"
$LIB_JSON   = Join-Path $LIB_DIR "library.json"
$PS1_PATH   = Join-Path $APP_DIR "CloudBlueGameJava.ps1"
$JAR_PATH   = Join-Path $APP_DIR "microemulator.jar"
$ICO_PATH   = Join-Path $APP_DIR "cloudblue-game-java.ico"
$PS_EXE     = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$DESK_LNK   = "C:\Users\Public\Desktop\CloudBlue Game Java.lnk"
$SM_DIR     = "C:\ProgramData\Microsoft\Windows\Start Menu\Programs\CloudBlue"
$SM_LNK     = Join-Path $SM_DIR "CloudBlue Game Java.lnk"
$UNINST_KEY = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CloudBlueGameJava"
$CTX_JAR    = "HKLM:\SOFTWARE\Classes\SystemFileAssociations\.jar\shell\CloudBlueGameJava"
$CTX_JAD    = "HKLM:\SOFTWARE\Classes\SystemFileAssociations\.jad\shell\CloudBlueGameJava"
$SIZES      = @("240x320", "176x208", "176x220", "128x160", "208x208", "320x240", "360x640", "480x800")
$script:SelfPath = $MyInvocation.MyCommand.Path

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

function Show-Info([string]$msg, [string]$title = "CloudBlue Game Java") {
    [void][System.Windows.Forms.MessageBox]::Show($msg, $title, [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
}

function Show-Warn([string]$msg, [string]$title = "CloudBlue Game Java") {
    [void][System.Windows.Forms.MessageBox]::Show($msg, $title, [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Warning)
}

function Show-Err([string]$msg, [string]$title = "CloudBlue Game Java") {
    [void][System.Windows.Forms.MessageBox]::Show($msg, $title, [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error)
}

function Enable-Tls12 {
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    } catch {
        try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072 } catch {}
    }
}

function Find-JavaW {
    $pats = @("C:\Program Files\Eclipse Adoptium\jre-8*\bin\javaw.exe")
    foreach ($pat in $pats) {
        try {
            $found = @(Get-ChildItem -Path $pat -ErrorAction SilentlyContinue | Sort-Object FullName -Descending)
            foreach ($f in $found) {
                if (Test-Path -LiteralPath $f.FullName) { return $f.FullName }
            }
        } catch {}
    }
    if ($env:JAVA_HOME) {
        $cand = Join-Path ($env:JAVA_HOME.TrimEnd("\", "/")) "bin\javaw.exe"
        if (Test-Path -LiteralPath $cand) { return $cand }
    }
    foreach ($pat in @("C:\Program Files\Java\jre*\bin\javaw.exe", "C:\Program Files (x86)\Java\jre*\bin\javaw.exe")) {
        try {
            $found = @(Get-ChildItem -Path $pat -ErrorAction SilentlyContinue | Sort-Object FullName -Descending)
            foreach ($f in $found) {
                if (Test-Path -LiteralPath $f.FullName) { return $f.FullName }
            }
        } catch {}
    }
    return ""
}

function New-IconPngBytes([int]$sz) {
    $bmp = New-Object System.Drawing.Bitmap($sz, $sz, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    try {
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        $g.Clear([System.Drawing.Color]::Transparent)

        $pad = [Math]::Max(1, [int]($sz * 0.04))
        $dia = $sz - ($pad * 2)
        $bgBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 21, 101, 192))
        $g.FillEllipse($bgBrush, $pad, $pad, $dia, $dia)
        $bgBrush.Dispose()

        $rimPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(90, 255, 255, 255), [Math]::Max(1, [int]($sz * 0.03)))
        $g.DrawEllipse($rimPen, $pad + 1, $pad + 1, $dia - 2, $dia - 2)
        $rimPen.Dispose()

        $fontSize = [float]($sz * 0.56)
        $font = New-Object System.Drawing.Font("Segoe UI", $fontSize, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
        $sf = New-Object System.Drawing.StringFormat
        $sf.Alignment = [System.Drawing.StringAlignment]::Center
        $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
        $rect = New-Object System.Drawing.RectangleF(0, [float]($sz * 0.04), [float]$sz, [float]$sz)
        $wBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
        $g.DrawString("J", $font, $wBrush, $rect, $sf)
        $wBrush.Dispose()
        $font.Dispose()
        $sf.Dispose()

        $dotSz = [Math]::Max(4, [int]($sz * 0.19))
        $dotX = [int]($sz * 0.64)
        $dotY = [int]($sz * 0.18)
        $yBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 255, 213, 79))
        $g.FillEllipse($yBrush, $dotX, $dotY, $dotSz, $dotSz)
        $yBrush.Dispose()

        $ms = New-Object System.IO.MemoryStream
        $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
        $bytes = $ms.ToArray()
        $ms.Dispose()
        return , $bytes
    } finally {
        $g.Dispose()
        $bmp.Dispose()
    }
}

function Write-AppIcon([string]$outPath) {
    $dir = Split-Path -Parent $outPath
    if (-not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    [byte[]]$png32  = New-IconPngBytes 32
    [byte[]]$png256 = New-IconPngBytes 256

    $ms = New-Object System.IO.MemoryStream
    $bw = New-Object System.IO.BinaryWriter($ms)
    try {
        # ICO header: reserved=0, type=1 (icon), count=2
        $bw.Write([UInt16]0)
        $bw.Write([UInt16]1)
        $bw.Write([UInt16]2)

        $off32  = [UInt32](6 + 16 * 2)
        $off256 = [UInt32]($off32 + $png32.Length)

        # Entry 1: 32x32 PNG
        $bw.Write([byte]32)
        $bw.Write([byte]32)
        $bw.Write([byte]0)
        $bw.Write([byte]0)
        $bw.Write([UInt16]1)
        $bw.Write([UInt16]32)
        $bw.Write([UInt32]$png32.Length)
        $bw.Write($off32)

        # Entry 2: 256x256 PNG (width/height = 0 means 256)
        $bw.Write([byte]0)
        $bw.Write([byte]0)
        $bw.Write([byte]0)
        $bw.Write([byte]0)
        $bw.Write([UInt16]1)
        $bw.Write([UInt16]32)
        $bw.Write([UInt32]$png256.Length)
        $bw.Write($off256)

        $bw.Write([byte[]]$png32)
        $bw.Write([byte[]]$png256)
        $bw.Flush()
        [System.IO.File]::WriteAllBytes($outPath, $ms.ToArray())
    } finally {
        $bw.Dispose()
        $ms.Dispose()
    }
}

function New-WindowIcon {
    try {
        if (Test-Path -LiteralPath $ICO_PATH) {
            return New-Object System.Drawing.Icon($ICO_PATH)
        }
    } catch {}
    try {
        [byte[]]$png = New-IconPngBytes 32
        $ms = New-Object System.IO.MemoryStream(, $png)
        $bmp = New-Object System.Drawing.Bitmap($ms)
        $hIcon = $bmp.GetHicon()
        $ic = [System.Drawing.Icon]::FromHandle($hIcon)
        $cloned = $ic.Clone()
        $bmp.Dispose()
        $ms.Dispose()
        return $cloned
    } catch {
        return $null
    }
}

function New-ShortcutFile([string]$lnkPath, [string]$target, [string]$arguments, [string]$iconPath, [string]$workDir, [string]$desc) {
    $parent = Split-Path -Parent $lnkPath
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $ws = New-Object -ComObject WScript.Shell
    $sc = $ws.CreateShortcut($lnkPath)
    $sc.TargetPath = $target
    $sc.Arguments = $arguments
    $sc.WorkingDirectory = $workDir
    $sc.IconLocation = ($iconPath + ",0")
    $sc.Description = $desc
    $sc.WindowStyle = 7
    $sc.Save()
}

function Set-ContextMenu([string]$keyPath) {
    if (-not (Test-Path -LiteralPath $keyPath)) {
        New-Item -Path $keyPath -Force | Out-Null
    }
    Set-ItemProperty -LiteralPath $keyPath -Name "(Default)" -Value "Chơi bằng CloudBlue Game Java"
    Set-ItemProperty -LiteralPath $keyPath -Name "Icon" -Value $ICO_PATH
    $cmdKey = Join-Path $keyPath "command"
    if (-not (Test-Path -LiteralPath $cmdKey)) {
        New-Item -Path $cmdKey -Force | Out-Null
    }
    $cmdVal = "`"$PS_EXE`" -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File `"$PS1_PATH`" -Game `"%1`""
    Set-ItemProperty -LiteralPath $cmdKey -Name "(Default)" -Value $cmdVal
}

function Invoke-Register {
    if (-not (Test-Path -LiteralPath $APP_DIR)) { New-Item -ItemType Directory -Path $APP_DIR -Force | Out-Null }
    if (-not (Test-Path -LiteralPath $LIB_DIR)) { New-Item -ItemType Directory -Path $LIB_DIR -Force | Out-Null }
    if (-not (Test-Path -LiteralPath $GAMES_DIR)) { New-Item -ItemType Directory -Path $GAMES_DIR -Force | Out-Null }

    Write-AppIcon $ICO_PATH

    $argsOpen = "-NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File `"$PS1_PATH`""
    $desc = "CloudBlue Game Java — chơi game Java (.jar)"
    New-ShortcutFile $DESK_LNK $PS_EXE $argsOpen $ICO_PATH $LIB_DIR $desc
    New-ShortcutFile $SM_LNK $PS_EXE $argsOpen $ICO_PATH $LIB_DIR $desc

    if (-not (Test-Path -LiteralPath $UNINST_KEY)) {
        New-Item -Path $UNINST_KEY -Force | Out-Null
    }
    Set-ItemProperty -LiteralPath $UNINST_KEY -Name "DisplayName" -Value "CloudBlue Game Java"
    Set-ItemProperty -LiteralPath $UNINST_KEY -Name "Publisher" -Value "CloudBlue"
    Set-ItemProperty -LiteralPath $UNINST_KEY -Name "DisplayVersion" -Value $GJ_VER
    Set-ItemProperty -LiteralPath $UNINST_KEY -Name "DisplayIcon" -Value $ICO_PATH
    Set-ItemProperty -LiteralPath $UNINST_KEY -Name "InstallLocation" -Value $APP_DIR
    Set-ItemProperty -LiteralPath $UNINST_KEY -Name "NoModify" -Value 1 -Type DWord
    Set-ItemProperty -LiteralPath $UNINST_KEY -Name "NoRepair" -Value 1 -Type DWord
    $uninstCmd = "`"$PS_EXE`" -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File `"$PS1_PATH`" -Uninstall"
    Set-ItemProperty -LiteralPath $UNINST_KEY -Name "UninstallString" -Value $uninstCmd

    Set-ContextMenu $CTX_JAR
    Set-ContextMenu $CTX_JAD

    # Public Documents cho user thường tạo thư mục → nếu LIB_DIR / games là junction / symlink thì KHÔNG cấp quyền
    # (tránh SYSTEM cấp Users Modify lên thư mục đích bị trỏ tới, ví dụ Program Files)
    $isLink = $false
    foreach ($p in @($LIB_DIR, $GAMES_DIR)) {
        try {
            $it = Get-Item -LiteralPath $p -Force -ErrorAction Stop
            if (($it.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { $isLink = $true }
        } catch {}
    }
    $icaclsExe = Join-Path $env:SystemRoot "System32\icacls.exe"
    if ((-not $isLink) -and (Test-Path -LiteralPath $icaclsExe)) {
        & $icaclsExe $LIB_DIR /grant "*S-1-5-32-545:(OI)(CI)M" /Q | Out-Null
    }
}

function Test-IsAdmin {
    try {
        $id = [System.Security.Principal.WindowsIdentity]::GetCurrent()
        $pr = New-Object System.Security.Principal.WindowsPrincipal($id)
        return $pr.IsInRole([System.Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch {
        return $false
    }
}

function Invoke-Uninstall {
    try {
        foreach ($p in @($DESK_LNK, $SM_LNK)) {
            if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue }
        }
        if (Test-Path -LiteralPath $SM_DIR) {
            $rem = @(Get-ChildItem -LiteralPath $SM_DIR -Force -ErrorAction SilentlyContinue)
            if ($rem.Count -eq 0) { Remove-Item -LiteralPath $SM_DIR -Force -ErrorAction SilentlyContinue }
        }
        foreach ($k in @($UNINST_KEY, $CTX_JAR, $CTX_JAD)) {
            if (Test-Path -LiteralPath $k) { Remove-Item -LiteralPath $k -Recurse -Force -ErrorAction SilentlyContinue }
        }
        if (Test-Path -LiteralPath $APP_DIR) {
            try {
                Remove-Item -LiteralPath $APP_DIR -Recurse -Force -ErrorAction Stop
            } catch {
                Start-Process -FilePath "cmd.exe" -ArgumentList @("/c", "ping 127.0.0.1 -n 3 >nul & rmdir /s /q `"$APP_DIR`"") -WindowStyle Hidden
            }
        }
    } catch {
        Show-Err ("Không thể gỡ hoàn toàn CloudBlue Game Java:`r`n" + $_.Exception.Message)
    }
}

function Download-WebFile([string]$url, [string]$dst) {
    Enable-Tls12
    $wc = New-Object System.Net.WebClient
    try {
        $wc.Headers.Add("User-Agent", "CloudBlueGameJava/" + $GJ_VER)
        $wc.DownloadFile($url, $dst)
    } finally {
        $wc.Dispose()
    }
}

function Test-FileSha256([string]$path, [string]$expected) {
    if (-not (Test-Path -LiteralPath $path)) { return $false }
    $h = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    return ($h.ToLower() -eq $expected.ToLower())
}

function Invoke-Repair {
    try {
        Enable-Tls12
        if (-not (Test-Path -LiteralPath $APP_DIR)) { New-Item -ItemType Directory -Path $APP_DIR -Force | Out-Null }
        if (-not (Test-Path -LiteralPath $GAMES_DIR)) { New-Item -ItemType Directory -Path $GAMES_DIR -Force | Out-Null }

        $javaw = Find-JavaW
        if (-not $javaw) {
            $msi = Join-Path $env:TEMP "cb-temurin8.msi"
            try {
                if (Test-Path -LiteralPath $msi) { Remove-Item -LiteralPath $msi -Force -ErrorAction SilentlyContinue }
                Download-WebFile $JRE_URL $msi
                if (-not (Test-FileSha256 $msi $JRE_SHA)) {
                    throw "Mã kiểm tra SHA-256 bộ cài Java không khớp."
                }
                $sig = Get-AuthenticodeSignature -FilePath $msi
                if ((-not $sig) -or (("" + $sig.Status) -ne "Valid") -or (-not $sig.SignerCertificate) -or (("" + $sig.SignerCertificate.Subject) -notmatch [regex]::Escape($JRE_SIGNER))) {
                    throw ("Chữ ký số bộ cài Java không hợp lệ (" + ("" + $sig.Status) + ").")
                }
                $proc = Start-Process -FilePath "msiexec.exe" -ArgumentList @("/i", "`"$msi`"", "/qn", "/norestart", "ADDLOCAL=FeatureMain,FeatureEnvironment,FeatureJavaHome") -Wait -PassThru -WindowStyle Hidden
                if (($proc.ExitCode -ne 0) -and ($proc.ExitCode -ne 3010)) {
                    throw ("Cài Java thất bại (mã lỗi " + $proc.ExitCode + ").")
                }
            } finally {
                if (Test-Path -LiteralPath $msi) { Remove-Item -LiteralPath $msi -Force -ErrorAction SilentlyContinue }
            }
            $javaw = Find-JavaW
            if (-not $javaw) {
                throw "Đã chạy bộ cài Java nhưng chưa tìm thấy javaw.exe."
            }
        }

        if (-not (Test-FileSha256 $JAR_PATH $ME_SHA)) {
            $tmpJar = Join-Path $env:TEMP "cb-microemulator.jar"
            try {
                if (Test-Path -LiteralPath $tmpJar) { Remove-Item -LiteralPath $tmpJar -Force -ErrorAction SilentlyContinue }
                Download-WebFile $ME_URL $tmpJar
                if (-not (Test-FileSha256 $tmpJar $ME_SHA)) {
                    throw "Mã kiểm tra SHA-256 bộ giả lập MicroEmulator không khớp."
                }
                Copy-Item -LiteralPath $tmpJar -Destination $JAR_PATH -Force
            } finally {
                if (Test-Path -LiteralPath $tmpJar) { Remove-Item -LiteralPath $tmpJar -Force -ErrorAction SilentlyContinue }
            }
        }

        Invoke-Register
        Show-Info "Đã cài đặt và sửa lỗi xong!`r`nJava và bộ giả lập MicroEmulator đã sẵn sàng để chơi game."
    } catch {
        Show-Err ("Cài đặt / sửa lỗi gặp sự cố:`r`n" + $_.Exception.Message)
    }
}

function Read-Library {
    $list = New-Object System.Collections.ArrayList
    try {
        if (-not (Test-Path -LiteralPath $LIB_JSON)) { return ,$list }
        $raw = [System.IO.File]::ReadAllText($LIB_JSON, [System.Text.Encoding]::UTF8)
        if (-not $raw.Trim()) { return ,$list }
        $parsed = $raw | ConvertFrom-Json
        foreach ($item in @($parsed)) {
            if ($null -eq $item) { continue }
            $sz = "" + $item.size
            if (-not $sz) { $sz = "240x320" }
            $obj = New-Object PSObject -Property @{
                name  = "" + $item.name
                file  = "" + $item.file
                size  = $sz
                added = "" + $item.added
                last  = "" + $item.last
            }
            [void]$list.Add($obj)
        }
    } catch {}
    return ,$list                   # dấu phẩy: PowerShell không "trải" danh sách rỗng / 1 game thành $null / 1 đối tượng
}

function Save-Library($list) {
    if (-not (Test-Path -LiteralPath $LIB_DIR)) { New-Item -ItemType Directory -Path $LIB_DIR -Force | Out-Null }
    $arr = @($list | ForEach-Object {
        New-Object PSObject -Property @{
            name  = "" + $_.name
            file  = "" + $_.file
            size  = "" + $_.size
            added = "" + $_.added
            last  = "" + $_.last
        }
    })
    if ($arr.Count -eq 0) {
        $json = "[]"
    } else {
        $json = ConvertTo-Json -InputObject $arr -Depth 4
    }
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($LIB_JSON, $json, $utf8NoBom)
}

function Get-UniqueTargetPath([string]$dir, [string]$fileName) {
    $stem = [System.IO.Path]::GetFileNameWithoutExtension($fileName)
    $ext  = [System.IO.Path]::GetExtension($fileName)
    $dst  = Join-Path $dir $fileName
    $idx  = 2
    while (Test-Path -LiteralPath $dst) {
        $dst = Join-Path $dir ($stem + " (" + $idx + ")" + $ext)
        $idx++
    }
    return $dst
}

function Get-JadJarName([string]$jadPath) {
    try {
        $lines = [System.IO.File]::ReadAllLines($jadPath, [System.Text.Encoding]::UTF8)
        foreach ($ln in $lines) {
            if ($ln -match '^\s*MIDlet-Jar-URL\s*:\s*(.+)$') {
                $val = $Matches[1].Trim()
                if ($val -and ($val -notmatch '^[a-zA-Z]+://')) {
                    return [System.IO.Path]::GetFileName($val)
                }
            }
        }
    } catch {}
    return ""
}

function Import-GameFile([string]$srcPath, $libList, [switch]$ReuseSameHash) {
    if (-not $srcPath -or (-not (Test-Path -LiteralPath $srcPath))) { return $null }
    $ext = ([System.IO.Path]::GetExtension($srcPath)).ToLower()
    if (($ext -ne ".jar") -and ($ext -ne ".jad")) { return $null }

    if (-not (Test-Path -LiteralPath $GAMES_DIR)) { New-Item -ItemType Directory -Path $GAMES_DIR -Force | Out-Null }

    $fullSrc = [System.IO.Path]::GetFullPath($srcPath)
    $fullGames = ([System.IO.Path]::GetFullPath($GAMES_DIR)).TrimEnd("\") + "\"

    # Nếu file đã nằm sẵn trong thư viện và có trong danh sách thì dùng lại cấu hình cũ
    foreach ($it in $libList) {
        if ($it.file -and ($it.file.ToLower() -eq $fullSrc.ToLower())) {
            return $it
        }
    }
    if ($ReuseSameHash) {
        try {
            $srcHash = (Get-FileHash -LiteralPath $fullSrc -Algorithm SHA256).Hash.ToLower()
            foreach ($it in $libList) {
                if ($it.file -and (Test-Path -LiteralPath $it.file)) {
                    $h2 = (Get-FileHash -LiteralPath $it.file -Algorithm SHA256).Hash.ToLower()
                    if ($h2 -eq $srcHash) { return $it }
                }
            }
        } catch {}
    }

    if ($fullSrc.ToLower().StartsWith($fullGames.ToLower())) {
        $dstPath = $fullSrc
    } else {
        $leaf = [System.IO.Path]::GetFileName($fullSrc)
        $dstPath = Get-UniqueTargetPath $GAMES_DIR $leaf
        Copy-Item -LiteralPath $fullSrc -Destination $dstPath -Force

        if ($ext -eq ".jad") {
            $srcDir = Split-Path -Parent $fullSrc
            $jarRef = Get-JadJarName $fullSrc
            $candJars = New-Object System.Collections.ArrayList
            if ($jarRef) { [void]$candJars.Add((Join-Path $srcDir $jarRef)) }
            $sameStemJar = Join-Path $srcDir (([System.IO.Path]::GetFileNameWithoutExtension($fullSrc)) + ".jar")
            if ($candJars -notcontains $sameStemJar) { [void]$candJars.Add($sameStemJar) }

            foreach ($cj in $candJars) {
                if (Test-Path -LiteralPath $cj) {
                    $jarLeaf = [System.IO.Path]::GetFileName($cj)
                    $dstJar = Join-Path $GAMES_DIR $jarLeaf
                    if (-not (Test-Path -LiteralPath $dstJar)) {
                        Copy-Item -LiteralPath $cj -Destination $dstJar -Force
                    }
                    break
                }
            }
        }
    }

    $gameName = [System.IO.Path]::GetFileNameWithoutExtension($dstPath)
    $nowStr = Get-Date -Format "yyyy-MM-dd HH:mm"
    $entry = New-Object PSObject -Property @{
        name  = $gameName
        file  = $dstPath
        size  = "240x320"
        added = $nowStr
        last  = ""
    }
    [void]$libList.Add($entry)
    Save-Library $libList
    return $entry
}

function Format-SafeId([string]$name, [int]$nick) {
    $clean = ($name -replace '[^A-Za-z0-9_]', '_') -replace '_+', '_'
    $clean = $clean.Trim('_')
    if (-not $clean) { $clean = "game" }
    if ($clean.Length -gt 40) { $clean = $clean.Substring(0, 40) }
    return ($clean + "_" + $nick)
}

function Quote-Arg([string]$a) {
    if ($a -match '[\s"]') {
        return ('"' + ($a -replace '"', '\"') + '"')
    }
    return $a
}

function Start-GameEntry($entry, [int]$nick, $libList) {
    if ($null -eq $entry) {
        Show-Warn "Hãy chọn một game trong danh sách trước khi bấm Chơi."
        return $false
    }
    $javaw = Find-JavaW
    if (-not $javaw) {
        Show-Warn "Máy chưa có Java 8.`r`nHãy bấm nút 'Cài đặt / sửa lỗi' để tự động cài đặt."
        return $false
    }
    if (-not (Test-Path -LiteralPath $JAR_PATH)) {
        Show-Warn "Máy chưa có bộ giả lập MicroEmulator.`r`nHãy bấm nút 'Cài đặt / sửa lỗi' để tự động tải lại."
        return $false
    }
    if (-not (Test-Path -LiteralPath $entry.file)) {
        Show-Warn ("Không tìm thấy file game:`r`n" + $entry.file)
        return $false
    }

    $w = "240"
    $h = "320"
    if (("" + $entry.size) -match '^(\d+)x(\d+)$') {
        $w = $Matches[1]
        $h = $Matches[2]
    }
    $idStr = Format-SafeId ("" + $entry.name) $nick
    $argList = @(
        "-jar",
        (Quote-Arg $JAR_PATH),
        "--id",
        (Quote-Arg $idStr),
        "--resizableDevice",
        $w,
        $h,
        (Quote-Arg ("" + $entry.file))
    )
    Start-Process -FilePath $javaw -ArgumentList $argList -WorkingDirectory $LIB_DIR
    $entry.last = Get-Date -Format "yyyy-MM-dd HH:mm"
    Save-Library $libList
    return $true
}

# ===================================================================== CHẾ ĐỘ LỆNH
if ($Register) {
    Invoke-Register
    exit 0
}
if ($Uninstall) {
    if (-not (Test-IsAdmin)) {
        # gỡ từ "Programs and Features" bằng tài khoản thường → tự xin quyền Quản trị rồi chạy lại
        try {
            $selfPs1 = if ($script:SelfPath) { $script:SelfPath } else { $PS1_PATH }
            Start-Process -FilePath $PS_EXE -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-STA", "-WindowStyle", "Hidden", "-File", ('"' + $selfPs1 + '"'), "-Uninstall") -Verb RunAs
        } catch {
            Show-Err ("Cần quyền Quản trị để gỡ CloudBlue Game Java:`r`n" + $_.Exception.Message)
        }
        exit 0
    }
    Invoke-Uninstall
    exit 0
}
if ($Repair) {
    Invoke-Repair
    exit 0
}

# ===================================================================== KHÓA 1 CỬA SỔ + GUI
$createdNew = $false
$mutex = $null
try {
    $mutex = New-Object System.Threading.Mutex($true, "Local\CloudBlueGameJava", [ref]$createdNew)
} catch {
    $createdNew = $true
}

if (-not $createdNew) {
    try {
        if ($Game) {
            $lib2 = Read-Library
            $ent2 = Import-GameFile $Game $lib2 -ReuseSameHash
            if ($null -ne $ent2) {
                [void](Start-GameEntry $ent2 1 $lib2)
            }
        } else {
            Show-Info "CloudBlue Game Java đang mở sẵn trên thanh tác vụ."
        }
    } catch {
        Show-Err ("Không thể mở game:`r`n" + $_.Exception.Message)
    }
    exit 0
}

try {
    [System.Windows.Forms.Application]::EnableVisualStyles()

    $script:Lib = Read-Library
    $script:InitialEntry = $null
    if ($Game) {
        try {
            $script:InitialEntry = Import-GameFile $Game $script:Lib -ReuseSameHash
            if ($null -ne $script:InitialEntry) {
                [void](Start-GameEntry $script:InitialEntry 1 $script:Lib)
            }
        } catch {
            Show-Err ("Không thể mở file game:`r`n" + $_.Exception.Message)
        }
    }

    # --- Cửa sổ chính
    $form = New-Object System.Windows.Forms.Form
    $form.Text = "CloudBlue Game Java"
    $form.ClientSize = New-Object System.Drawing.Size(760, 540)
    $form.MinimumSize = New-Object System.Drawing.Size(720, 500)
    $form.StartPosition = [System.Windows.Forms.FormStartPosition]::CenterScreen
    $form.BackColor = [System.Drawing.Color]::FromArgb(245, 247, 250)
    $form.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
    $form.AllowDrop = $true
    $winIcon = New-WindowIcon
    if ($null -ne $winIcon) { $form.Icon = $winIcon }

    # --- Thanh đầu màu #1565C0
    $hdr = New-Object System.Windows.Forms.Panel
    $hdr.Dock = [System.Windows.Forms.DockStyle]::Top
    $hdr.Height = 68
    $hdr.BackColor = [System.Drawing.Color]::FromArgb(21, 101, 192)
    $form.Controls.Add($hdr)

    $lblTitle = New-Object System.Windows.Forms.Label
    $lblTitle.Text = "CloudBlue Game Java"
    $lblTitle.ForeColor = [System.Drawing.Color]::White
    $lblTitle.Font = New-Object System.Drawing.Font("Segoe UI", 15, [System.Drawing.FontStyle]::Bold)
    $lblTitle.Location = New-Object System.Drawing.Point(18, 10)
    $lblTitle.AutoSize = $true
    $hdr.Controls.Add($lblTitle)

    $lblSub = New-Object System.Windows.Forms.Label
    $lblSub.Text = "Chơi game Java điện thoại (.jar / .jad) — Nhà phát hành: CloudBlue"
    $lblSub.ForeColor = [System.Drawing.Color]::FromArgb(220, 235, 255)
    $lblSub.Font = New-Object System.Drawing.Font("Segoe UI", 9)
    $lblSub.Location = New-Object System.Drawing.Point(20, 41)
    $lblSub.AutoSize = $true
    $hdr.Controls.Add($lblSub)

    $lblVer = New-Object System.Windows.Forms.Label
    $lblVer.Text = ("Phiên bản " + $GJ_VER)
    $lblVer.ForeColor = [System.Drawing.Color]::FromArgb(185, 215, 252)
    $lblVer.Font = New-Object System.Drawing.Font("Segoe UI", 8.5)
    $lblVer.Anchor = [System.Windows.Forms.AnchorStyles]::Top -bor [System.Windows.Forms.AnchorStyles]::Right
    $lblVer.Location = New-Object System.Drawing.Point(650, 14)
    $lblVer.Size = New-Object System.Drawing.Size(94, 20)
    $lblVer.TextAlign = [System.Drawing.ContentAlignment]::MiddleRight
    $hdr.Controls.Add($lblVer)

    # --- Thanh trạng thái dưới cùng
    $statusStrip = New-Object System.Windows.Forms.StatusStrip
    $statusStrip.SizingGrip = $false
    $statusStrip.BackColor = [System.Drawing.Color]::FromArgb(236, 240, 246)
    $stJava = New-Object System.Windows.Forms.ToolStripStatusLabel
    $stJava.Spring = $true
    $stJava.TextAlign = [System.Drawing.ContentAlignment]::MiddleLeft
    $stEmu = New-Object System.Windows.Forms.ToolStripStatusLabel
    $stEmu.TextAlign = [System.Drawing.ContentAlignment]::MiddleRight
    [void]$statusStrip.Items.Add($stJava)
    [void]$statusStrip.Items.Add($stEmu)
    $form.Controls.Add($statusStrip)

    # --- Vùng kéo thả lớn
    $script:DropHover = $false
    $dropPanel = New-Object System.Windows.Forms.Panel
    $dropPanel.Location = New-Object System.Drawing.Point(16, 80)
    $dropPanel.Size = New-Object System.Drawing.Size(728, 86)
    $dropPanel.Anchor = [System.Windows.Forms.AnchorStyles]::Top -bor [System.Windows.Forms.AnchorStyles]::Left -bor [System.Windows.Forms.AnchorStyles]::Right
    $dropPanel.BackColor = [System.Drawing.Color]::FromArgb(238, 245, 255)
    $dropPanel.AllowDrop = $true
    $dropPanel.Add_Paint({
        param($sender, $e)
        $col = if ($script:DropHover) { [System.Drawing.Color]::FromArgb(13, 71, 161) } else { [System.Drawing.Color]::FromArgb(21, 101, 192) }
        $pen = New-Object System.Drawing.Pen($col, 2)
        $pen.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
        $e.Graphics.DrawRectangle($pen, 2, 2, $sender.Width - 5, $sender.Height - 5)
        $pen.Dispose()
    })
    $form.Controls.Add($dropPanel)

    $lblDrop = New-Object System.Windows.Forms.Label
    $lblDrop.Text = "Kéo thả file game .jar / .jad vào đây"
    $lblDrop.ForeColor = [System.Drawing.Color]::FromArgb(21, 101, 192)
    $lblDrop.Font = New-Object System.Drawing.Font("Segoe UI", 11, [System.Drawing.FontStyle]::Bold)
    $lblDrop.Location = New-Object System.Drawing.Point(20, 14)
    $lblDrop.AutoSize = $true
    $dropPanel.Controls.Add($lblDrop)

    $lblDropSub = New-Object System.Windows.Forms.Label
    $lblDropSub.Text = "Nhận nhiều file cùng lúc — tự động chép vào thư viện game của bạn"
    $lblDropSub.ForeColor = [System.Drawing.Color]::FromArgb(80, 100, 130)
    $lblDropSub.Font = New-Object System.Drawing.Font("Segoe UI", 8.8)
    $lblDropSub.Location = New-Object System.Drawing.Point(21, 44)
    $lblDropSub.AutoSize = $true
    $dropPanel.Controls.Add($lblDropSub)

    $btnBrowse = New-Object System.Windows.Forms.Button
    $btnBrowse.Text = "Chọn file game…"
    $btnBrowse.Font = New-Object System.Drawing.Font("Segoe UI", 9.5, [System.Drawing.FontStyle]::Bold)
    $btnBrowse.BackColor = [System.Drawing.Color]::White
    $btnBrowse.ForeColor = [System.Drawing.Color]::FromArgb(21, 101, 192)
    $btnBrowse.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
    $btnBrowse.FlatAppearance.BorderColor = [System.Drawing.Color]::FromArgb(21, 101, 192)
    $btnBrowse.Size = New-Object System.Drawing.Size(148, 36)
    $btnBrowse.Location = New-Object System.Drawing.Point(560, 25)
    $btnBrowse.Anchor = [System.Windows.Forms.AnchorStyles]::Top -bor [System.Windows.Forms.AnchorStyles]::Right
    $btnBrowse.Cursor = [System.Windows.Forms.Cursors]::Hand
    $dropPanel.Controls.Add($btnBrowse)

    # --- Danh sách Game của bạn
    $lblList = New-Object System.Windows.Forms.Label
    $lblList.Text = "Game của bạn (bấm đúp để chơi)"
    $lblList.Font = New-Object System.Drawing.Font("Segoe UI", 9.5, [System.Drawing.FontStyle]::Bold)
    $lblList.ForeColor = [System.Drawing.Color]::FromArgb(38, 50, 68)
    $lblList.Location = New-Object System.Drawing.Point(16, 176)
    $lblList.AutoSize = $true
    $form.Controls.Add($lblList)

    $lv = New-Object System.Windows.Forms.ListView
    $lv.Location = New-Object System.Drawing.Point(16, 200)
    $lv.Size = New-Object System.Drawing.Size(728, 206)
    $lv.Anchor = [System.Windows.Forms.AnchorStyles]::Top -bor [System.Windows.Forms.AnchorStyles]::Bottom -bor [System.Windows.Forms.AnchorStyles]::Left -bor [System.Windows.Forms.AnchorStyles]::Right
    $lv.View = [System.Windows.Forms.View]::Details
    $lv.FullRowSelect = $true
    $lv.GridLines = $true
    $lv.MultiSelect = $false
    $lv.HideSelection = $false
    $lv.AllowDrop = $true
    $lv.BackColor = [System.Drawing.Color]::White
    [void]$lv.Columns.Add("Tên game", 370)
    [void]$lv.Columns.Add("Màn hình", 125)
    [void]$lv.Columns.Add("Lần chơi gần nhất", 210)
    $form.Controls.Add($lv)

    # --- Hàng điều khiển chính (Màn hình, Nick số, Chơi, Xoá)
    $ctrlPanel = New-Object System.Windows.Forms.Panel
    $ctrlPanel.Location = New-Object System.Drawing.Point(16, 414)
    $ctrlPanel.Size = New-Object System.Drawing.Size(728, 92)
    $ctrlPanel.Anchor = [System.Windows.Forms.AnchorStyles]::Bottom -bor [System.Windows.Forms.AnchorStyles]::Left -bor [System.Windows.Forms.AnchorStyles]::Right
    $form.Controls.Add($ctrlPanel)

    $lblSize = New-Object System.Windows.Forms.Label
    $lblSize.Text = "Màn hình:"
    $lblSize.Location = New-Object System.Drawing.Point(0, 10)
    $lblSize.AutoSize = $true
    $ctrlPanel.Controls.Add($lblSize)

    $cbSize = New-Object System.Windows.Forms.ComboBox
    $cbSize.DropDownStyle = [System.Windows.Forms.ComboBoxStyle]::DropDownList
    $cbSize.Location = New-Object System.Drawing.Point(74, 6)
    $cbSize.Size = New-Object System.Drawing.Size(112, 26)
    foreach ($sz in $SIZES) { [void]$cbSize.Items.Add($sz) }
    $cbSize.SelectedIndex = 0
    $ctrlPanel.Controls.Add($cbSize)

    $lblNick = New-Object System.Windows.Forms.Label
    $lblNick.Text = "Nick số:"
    $lblNick.Location = New-Object System.Drawing.Point(202, 10)
    $lblNick.AutoSize = $true
    $ctrlPanel.Controls.Add($lblNick)

    $numNick = New-Object System.Windows.Forms.NumericUpDown
    $numNick.Minimum = 1
    $numNick.Maximum = 20
    $numNick.Value = 1
    $numNick.Location = New-Object System.Drawing.Point(260, 7)
    $numNick.Size = New-Object System.Drawing.Size(60, 26)
    $ctrlPanel.Controls.Add($numNick)

    $btnPlay = New-Object System.Windows.Forms.Button
    $btnPlay.Text = "Chơi"
    $btnPlay.Font = New-Object System.Drawing.Font("Segoe UI", 10, [System.Drawing.FontStyle]::Bold)
    $btnPlay.BackColor = [System.Drawing.Color]::FromArgb(21, 101, 192)
    $btnPlay.ForeColor = [System.Drawing.Color]::White
    $btnPlay.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
    $btnPlay.FlatAppearance.BorderSize = 0
    $btnPlay.Location = New-Object System.Drawing.Point(344, 3)
    $btnPlay.Size = New-Object System.Drawing.Size(128, 34)
    $btnPlay.Cursor = [System.Windows.Forms.Cursors]::Hand
    $ctrlPanel.Controls.Add($btnPlay)

    $btnDel = New-Object System.Windows.Forms.Button
    $btnDel.Text = "Xoá khỏi danh sách"
    $btnDel.BackColor = [System.Drawing.Color]::White
    $btnDel.ForeColor = [System.Drawing.Color]::FromArgb(183, 28, 28)
    $btnDel.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
    $btnDel.FlatAppearance.BorderColor = [System.Drawing.Color]::FromArgb(220, 160, 160)
    $btnDel.Location = New-Object System.Drawing.Point(484, 3)
    $btnDel.Size = New-Object System.Drawing.Size(156, 34)
    $btnDel.Cursor = [System.Windows.Forms.Cursors]::Hand
    $ctrlPanel.Controls.Add($btnDel)

    # --- Hàng nút tiện ích
    $btnFolder = New-Object System.Windows.Forms.Button
    $btnFolder.Text = "Mở thư mục game"
    $btnFolder.BackColor = [System.Drawing.Color]::White
    $btnFolder.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
    $btnFolder.FlatAppearance.BorderColor = [System.Drawing.Color]::FromArgb(195, 205, 220)
    $btnFolder.Location = New-Object System.Drawing.Point(0, 50)
    $btnFolder.Size = New-Object System.Drawing.Size(160, 32)
    $btnFolder.Cursor = [System.Windows.Forms.Cursors]::Hand
    $ctrlPanel.Controls.Add($btnFolder)

    $btnRepair = New-Object System.Windows.Forms.Button
    $btnRepair.Text = "Cài đặt / sửa lỗi"
    $btnRepair.BackColor = [System.Drawing.Color]::White
    $btnRepair.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
    $btnRepair.FlatAppearance.BorderColor = [System.Drawing.Color]::FromArgb(195, 205, 220)
    $btnRepair.Location = New-Object System.Drawing.Point(172, 50)
    $btnRepair.Size = New-Object System.Drawing.Size(155, 32)
    $btnRepair.Cursor = [System.Windows.Forms.Cursors]::Hand
    $ctrlPanel.Controls.Add($btnRepair)

    $btnHelp = New-Object System.Windows.Forms.Button
    $btnHelp.Text = "Hướng dẫn"
    $btnHelp.BackColor = [System.Drawing.Color]::White
    $btnHelp.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
    $btnHelp.FlatAppearance.BorderColor = [System.Drawing.Color]::FromArgb(195, 205, 220)
    $btnHelp.Location = New-Object System.Drawing.Point(339, 50)
    $btnHelp.Size = New-Object System.Drawing.Size(115, 32)
    $btnHelp.Cursor = [System.Windows.Forms.Cursors]::Hand
    $ctrlPanel.Controls.Add($btnHelp)

    # --- Hàm cập nhật giao diện
    $script:SyncingSize = $false

    $UpdateStatus = {
        $jw = Find-JavaW
        if ($jw) {
            $stJava.Text = ("Java: sẵn sàng (" + $jw + ")")
            $stJava.ForeColor = [System.Drawing.Color]::FromArgb(27, 94, 32)
        } else {
            $stJava.Text = "Chưa có Java — bấm Cài đặt / sửa lỗi"
            $stJava.ForeColor = [System.Drawing.Color]::FromArgb(183, 28, 28)
        }
        if (Test-Path -LiteralPath $JAR_PATH) {
            $stEmu.Text = "Giả lập: sẵn sàng"
            $stEmu.ForeColor = [System.Drawing.Color]::FromArgb(27, 94, 32)
        } else {
            $stEmu.Text = "Chưa có bộ giả lập — bấm Cài đặt / sửa lỗi"
            $stEmu.ForeColor = [System.Drawing.Color]::FromArgb(183, 28, 28)
        }
    }

    $RefreshList = {
        param($selectEntry)
        $lv.BeginUpdate()
        try {
            $lv.Items.Clear()
            foreach ($g in $script:Lib) {
                $lvi = New-Object System.Windows.Forms.ListViewItem("" + $g.name)
                [void]$lvi.SubItems.Add("" + $g.size)
                $lastTxt = if ($g.last) { "" + $g.last } else { "Chưa chơi" }
                [void]$lvi.SubItems.Add($lastTxt)
                $lvi.Tag = $g
                [void]$lv.Items.Add($lvi)
                if (($null -ne $selectEntry) -and ($g -eq $selectEntry)) {
                    $lvi.Selected = $true
                    $lvi.EnsureVisible()
                }
            }
            if (($lv.SelectedItems.Count -eq 0) -and ($lv.Items.Count -gt 0)) {
                $lv.Items[0].Selected = $true
            }
        } finally {
            $lv.EndUpdate()
        }
    }

    $AddFiles = {
        param([string[]]$files)
        try {
            $added = 0
            $skipped = 0
            $lastEnt = $null
            foreach ($f in @($files)) {
                if (-not $f) { continue }
                $ext = ([System.IO.Path]::GetExtension($f)).ToLower()
                if (($ext -eq ".jar") -or ($ext -eq ".jad")) {
                    $ent = Import-GameFile $f $script:Lib
                    if ($null -ne $ent) {
                        $added++
                        $lastEnt = $ent
                    }
                } else {
                    $skipped++
                }
            }
            if ($added -gt 0) {
                & $RefreshList $lastEnt
            }
            if (($skipped -gt 0) -and ($added -eq 0)) {
                Show-Warn "Chỉ hỗ trợ file game Java đuôi .jar hoặc .jad."
            }
        } catch {
            Show-Err ("Không thể thêm file game:`r`n" + $_.Exception.Message)
        }
    }

    $PlaySelected = {
        try {
            if ($lv.SelectedItems.Count -eq 0) {
                Show-Warn "Hãy chọn một game trong danh sách hoặc kéo thả file .jar / .jad vào cửa sổ."
                return
            }
            $ent = $lv.SelectedItems[0].Tag
            $nick = [int]$numNick.Value
            if (Start-GameEntry $ent $nick $script:Lib) {
                & $RefreshList $ent
            }
        } catch {
            Show-Err ("Không thể mở game:`r`n" + $_.Exception.Message)
        }
    }

    # --- Sự kiện kéo thả
    $OnDragEnter = {
        param($sender, $e)
        if ($e.Data.GetDataPresent([System.Windows.Forms.DataFormats]::FileDrop)) {
            $e.Effect = [System.Windows.Forms.DragDropEffects]::Copy
            $script:DropHover = $true
            $dropPanel.BackColor = [System.Drawing.Color]::FromArgb(221, 236, 255)
            $dropPanel.Invalidate()
        } else {
            $e.Effect = [System.Windows.Forms.DragDropEffects]::None
        }
    }
    $OnDragLeave = {
        $script:DropHover = $false
        $dropPanel.BackColor = [System.Drawing.Color]::FromArgb(238, 245, 255)
        $dropPanel.Invalidate()
    }
    $OnDragDrop = {
        param($sender, $e)
        $script:DropHover = $false
        $dropPanel.BackColor = [System.Drawing.Color]::FromArgb(238, 245, 255)
        $dropPanel.Invalidate()
        if ($e.Data.GetDataPresent([System.Windows.Forms.DataFormats]::FileDrop)) {
            $dropped = $e.Data.GetData([System.Windows.Forms.DataFormats]::FileDrop)
            & $AddFiles $dropped
        }
    }

    foreach ($ctl in @($form, $dropPanel, $lv)) {
        $ctl.Add_DragEnter($OnDragEnter)
        $ctl.Add_DragLeave($OnDragLeave)
        $ctl.Add_DragDrop($OnDragDrop)
    }

    # --- Sự kiện nút và danh sách
    $btnBrowse.Add_Click({
        try {
            $dlg = New-Object System.Windows.Forms.OpenFileDialog
            $dlg.Title = "Chọn file game Java (.jar / .jad)"
            $dlg.Filter = "Game Java (*.jar;*.jad)|*.jar;*.jad|Tất cả file (*.*)|*.*"
            $dlg.Multiselect = $true
            if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
                & $AddFiles $dlg.FileNames
            }
            $dlg.Dispose()
        } catch {
            Show-Err ("Không thể chọn file:`r`n" + $_.Exception.Message)
        }
    })

    $lv.Add_SelectedIndexChanged({
        try {
            if ($lv.SelectedItems.Count -gt 0) {
                $ent = $lv.SelectedItems[0].Tag
                $script:SyncingSize = $true
                try {
                    $idx = $cbSize.Items.IndexOf("" + $ent.size)
                    if ($idx -ge 0) { $cbSize.SelectedIndex = $idx } else { $cbSize.SelectedIndex = 0 }
                } finally {
                    $script:SyncingSize = $false
                }
            }
        } catch {}
    })

    $lv.Add_DoubleClick($PlaySelected)
    $btnPlay.Add_Click($PlaySelected)

    $cbSize.Add_SelectedIndexChanged({
        if ($script:SyncingSize) { return }
        try {
            if ($lv.SelectedItems.Count -gt 0) {
                $ent = $lv.SelectedItems[0].Tag
                $newSz = "" + $cbSize.SelectedItem
                if ($newSz -and ($ent.size -ne $newSz)) {
                    $ent.size = $newSz
                    $lv.SelectedItems[0].SubItems[1].Text = $newSz
                    Save-Library $script:Lib
                }
            }
        } catch {
            Show-Err ("Không thể lưu kích thước màn hình:`r`n" + $_.Exception.Message)
        }
    })

    $btnDel.Add_Click({
        try {
            if ($lv.SelectedItems.Count -eq 0) {
                Show-Warn "Hãy chọn game muốn xoá khỏi danh sách."
                return
            }
            $ent = $lv.SelectedItems[0].Tag
            $ans = [System.Windows.Forms.MessageBox]::Show(
                ("Xoá game '" + $ent.name + "' khỏi danh sách?`r`n(File game đã chép vào thư viện cũng sẽ bị xoá.)"),
                "Xác nhận xoá",
                [System.Windows.Forms.MessageBoxButtons]::YesNo,
                [System.Windows.Forms.MessageBoxIcon]::Question
            )
            if ($ans -ne [System.Windows.Forms.DialogResult]::Yes) { return }

            [void]$script:Lib.Remove($ent)
            Save-Library $script:Lib

            if ($ent.file -and (Test-Path -LiteralPath $ent.file)) {
                $fullFile = [System.IO.Path]::GetFullPath("" + $ent.file)
                $fullGames = ([System.IO.Path]::GetFullPath($GAMES_DIR)).TrimEnd("\") + "\"
                if ($fullFile.ToLower().StartsWith($fullGames.ToLower())) {
                    Remove-Item -LiteralPath $fullFile -Force -ErrorAction SilentlyContinue
                }
            }
            & $RefreshList $null
        } catch {
            Show-Err ("Không thể xoá game:`r`n" + $_.Exception.Message)
        }
    })

    $btnFolder.Add_Click({
        try {
            if (-not (Test-Path -LiteralPath $GAMES_DIR)) {
                New-Item -ItemType Directory -Path $GAMES_DIR -Force | Out-Null
            }
            Start-Process -FilePath "explorer.exe" -ArgumentList (Quote-Arg $GAMES_DIR)
        } catch {
            Show-Err ("Không thể mở thư mục game:`r`n" + $_.Exception.Message)
        }
    })

    $btnRepair.Add_Click({
        try {
            $scriptSelf = if (Test-Path -LiteralPath $PS1_PATH) { $PS1_PATH } elseif ($script:SelfPath) { $script:SelfPath } else { $PS1_PATH }
            $argRep = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-STA", "-File", (Quote-Arg $scriptSelf), "-Repair")
            Start-Process -FilePath $PS_EXE -ArgumentList $argRep -Verb RunAs -Wait
            & $UpdateStatus
        } catch {
            Show-Err ("Không thể chạy chế độ cài đặt / sửa lỗi (cần quyền Quản trị):`r`n" + $_.Exception.Message)
        }
    })

    $btnHelp.Add_Click({
        $helpTxt = "HƯỚNG DẪN SỬ DỤNG CLOUDBLUE GAME JAVA`r`n`r`n" +
            "1. Tải file game Java điện thoại (đuôi .jar hoặc .jad) về máy.`r`n" +
            "2. Kéo thả file vào khung trên cùng (hoặc bấm 'Chọn file game…').`r`n" +
            "   Bạn cũng có thể bấm chuột phải vào file .jar / .jad rồi chọn 'Chơi bằng CloudBlue Game Java'.`r`n" +
            "3. Chọn kích thước 'Màn hình' phù hợp (mặc định 240x320) và bấm 'Chơi' (hoặc bấm đúp tên game).`r`n" +
            "4. Treo nhiều nick cùng lúc: đổi 'Nick số' (1 đến 20) rồi bấm 'Chơi' — mỗi nick lưu dữ liệu riêng biệt.`r`n" +
            "5. Nếu máy báo thiếu Java hoặc giả lập, bấm 'Cài đặt / sửa lỗi' để tự động khôi phục."
        Show-Info $helpTxt "Hướng dẫn — CloudBlue Game Java"
    })

    # Cửa sổ thứ 2 (menu chuột phải / bấm đúp .jar khi tool đang mở) có thể đã thêm game vào library.json
    # → quay lại cửa sổ này thì đọc lại, để lần lưu sau không ghi đè mất game mới
    $form.Add_Activated({
        try {
            if (-not (Test-Path -LiteralPath $LIB_JSON)) { return }
            $fresh = Read-Library
            $sigNew = (@($fresh) | ForEach-Object { ("" + $_.file) + "|" + $_.size + "|" + $_.last }) -join "`n"
            $sigOld = (@($script:Lib) | ForEach-Object { ("" + $_.file) + "|" + $_.size + "|" + $_.last }) -join "`n"
            if ($sigNew -ne $sigOld) {
                $curFile = ""
                if ($lv.SelectedItems.Count -gt 0) { $curFile = "" + $lv.SelectedItems[0].Tag.file }
                $script:Lib = $fresh
                $sel = $null
                foreach ($g in $script:Lib) { if ($curFile -and (("" + $g.file) -eq $curFile)) { $sel = $g } }
                & $RefreshList $sel
            }
        } catch {}
    })

    & $UpdateStatus
    & $RefreshList $script:InitialEntry

    [void]$form.ShowDialog()
} catch {
    Show-Err ("CloudBlue Game Java gặp lỗi:`r`n" + $_.Exception.Message)
} finally {
    if ($null -ne $mutex) {
        try { $mutex.ReleaseMutex() } catch {}
        try { $mutex.Dispose() } catch {}
    }
}
'''


def render_ps1():
    """Hàm thuần: thay các chỗ giữ chỗ trong GUI_PS1 bằng hằng số Python."""
    out = GUI_PS1
    reps = (
        ("__JRE_URL__", JRE_URL),
        ("__JRE_SHA__", JRE_SHA),
        ("__JRE_SIGNER__", JRE_SIGNER),
        ("__ME_URL__", ME_URL),
        ("__ME_SHA__", ME_SHA),
        ("__APP_DIR__", APP_DIR),
        ("__LIB_DIR__", LIB_DIR),
        ("__GJ_VER__", GJ_VER),
    )
    for k, v in reps:
        out = out.replace(k, v)
    return out


def ps1_bytes():
    """Hàm thuần: mã GUI_PS1 dạng UTF-8 có BOM + CRLF cho PowerShell 4/5."""
    return b"\xef\xbb\xbf" + render_ps1().replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")


def _ssl_ctx():
    ctx = ssl.create_default_context()
    ca = ""
    try:
        import certifi
        ca = certifi.where()
    except Exception:
        ca = ""
    if not ca or not os.path.isfile(ca):
        ca = os.path.abspath(os.path.join(_HERE, "..", "os", "cacert.pem"))
    if ca and os.path.isfile(ca):
        try:
            ctx.load_verify_locations(ca)
        except Exception:
            pass
    return ctx


def _default_download(url, dst, timeout=300, limit=200 << 20):
    req = urllib.request.Request(url, headers={"User-Agent": "CloudBlueGameJava/" + GJ_VER})
    got = 0
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as r, open(dst, "wb") as f:
        while True:
            blk = r.read(262144)
            if not blk:
                break
            got += len(blk)
            if got > limit:
                raise ValueError("file tai ve qua lon")
            f.write(blk)
    return got


def _default_verify_sig(path, signer=JRE_SIGNER):
    if not str(signer or "").strip():
        return False, "BAD:no_signer"
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    cmd = ("$s = Get-AuthenticodeSignature -FilePath $env:CB_SIG_PATH; "
           "if ($s -and ('' + $s.Status) -eq 'Valid' -and $s.SignerCertificate -and $env:CB_SIG_WHO "
           "-and ('' + $s.SignerCertificate.Subject) -match [regex]::Escape($env:CB_SIG_WHO)) "
           "{ Write-Output 'OK' } else { Write-Output ('BAD:' + ('' + $s.Status)) }")
    env = dict(os.environ, CB_SIG_PATH=str(path), CB_SIG_WHO=str(signer))
    try:
        r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", cmd],
                           capture_output=True, timeout=SIG_TIMEOUT_S, env=env,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        out = ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace").strip()
        return (r.returncode == 0 and out.splitlines()[-1].strip() == "OK") if out else False, out[-160:]
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT (%ds)" % SIG_TIMEOUT_S
    except Exception as e:
        return False, str(e)[:160]


def _default_run(argv, timeout):
    try:
        r = subprocess.run([str(x) for x in argv], capture_output=True, timeout=timeout,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        return r.returncode, ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")[-200:]
    except subprocess.TimeoutExpired:
        return 124, "qua thoi gian (%ds)" % timeout
    except Exception as e:
        return 9009, str(e)[:200]


def _default_read_file(path):
    with open(path, "rb") as f:
        return f.read()


def _default_write_file(path, data):
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    with open(path, "wb") as f:
        f.write(raw)


def _default_makedirs(path):
    os.makedirs(path, exist_ok=True)


def _default_remove(path):
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def is_installed(exists=os.path.isfile, read_file=_default_read_file, env=None, glob_fn=glob.glob):
    """Kiểm đủ 4 thành phần: javaw + microemulator.jar đúng sha + CloudBlueGameJava.ps1 + shortcut Public Desktop."""
    try:
        if not find_javaw(exists, env, glob_fn):
            return False
        if not (exists(JAR_PATH) and exists(PS1_PATH) and exists(DESKTOP_LNK)):
            return False
        jar_raw = read_file(JAR_PATH)
        return len(jar_raw) == ME_SIZE and hashlib.sha256(jar_raw).hexdigest().lower() == ME_SHA.lower()
    except Exception:
        return False


def install_win(download=None, verify_sig=None, run=None, exists=None, read_file=None,
                write_file=None, makedirs=None, log=None, env=None, glob_fn=glob.glob,
                remove=None, temp_dir=None):
    """Cài CloudBlue Game Java trên Windows (Java 8 Temurin + MicroEmulator 2.0.4 + GUI_PS1 + đăng ký Windows).
       Mọi thao tác hệ thống đi qua tham số để test được. Không bao giờ ném lỗi → (ok, ver, err)."""
    dl = download or _default_download
    vsig = verify_sig or _default_verify_sig
    run_cmd = run or _default_run
    ex = exists or os.path.isfile
    rf = read_file or _default_read_file
    wf = write_file or _default_write_file
    md = makedirs or _default_makedirs
    lg = log or (lambda m: None)
    rm = remove or _default_remove
    env_map = os.environ if env is None else env
    own_tmp = None
    if temp_dir:
        tdir = temp_dir
    else:
        # thư mục tạm RIÊNG (tên ngẫu nhiên, Python 3.12.4+ đặt ACL chỉ chủ sở hữu) — tránh user thường tráo file
        # MSI trong %TEMP% dùng chung giữa lúc kiểm sha/chữ ký và lúc msiexec chạy bằng quyền SYSTEM
        try:
            own_tmp = tempfile.mkdtemp(prefix="cbgj-")
            tdir = own_tmp
        except Exception:
            tdir = tempfile.gettempdir()
    try:
        return _install_win_steps(dl, vsig, run_cmd, ex, rf, wf, md, lg, rm, env_map, glob_fn, tdir)
    finally:
        if own_tmp:
            try:
                shutil.rmtree(own_tmp, ignore_errors=True)
            except Exception:
                pass


def _install_win_steps(dl, vsig, run_cmd, ex, rf, wf, md, lg, rm, env_map, glob_fn, tdir):
    try:
        # 1. Java 8 Temurin
        javaw = find_javaw(ex, env_map, glob_fn)
        if not javaw:
            msi_path = os.path.join(tdir, MSI_FILE)
            try:
                try:
                    rm(msi_path)
                except Exception:
                    pass
                lg("CloudBlue Game Java: đang tải Java 8 Temurin")
                dl(JRE_URL, msi_path)
                if not ex(msi_path):
                    return False, "", "khong tai duoc bo cai Java"
                msi_raw = rf(msi_path)
                if len(msi_raw) <= JRE_MIN_BYTES:
                    return False, "", "file Java tai ve qua nho (%d byte)" % len(msi_raw)
                got_sha = hashlib.sha256(msi_raw).hexdigest().lower()
                if got_sha != JRE_SHA.lower():
                    return False, "", "sha256 bo cai Java khong khop (%s)" % got_sha[:16]
                # 11.12a: sha256 cố định đã khớp → không kiểm Authenticode (chặt hơn chữ ký, tránh PowerShell timeout trên máy yếu)
                lg("CloudBlue Game Java: sha256 Java đã khớp — bỏ qua kiểm chữ ký Authenticode")
                argv = ["msiexec.exe", "/i", msi_path, "/qn", "/norestart",
                        "ADDLOCAL=FeatureMain,FeatureEnvironment,FeatureJavaHome"]
                rc, out = run_cmd(argv, MSI_TIMEOUT_S)
                if rc not in (0, 3010):
                    return False, "", "msiexec Java tra ma %s %s" % (rc, str(out or "").strip()[:80])
            finally:
                try:
                    rm(msi_path)
                except Exception:
                    pass
            javaw = find_javaw(ex, env_map, glob_fn)
            if not javaw:
                return False, "", "cai Java xong nhung chua thay javaw.exe"

        # 2. MicroEmulator 2.0.4
        md(APP_DIR)
        jar_ok = False
        if ex(JAR_PATH):
            try:
                cur_jar = rf(JAR_PATH)
                jar_ok = (len(cur_jar) == ME_SIZE and hashlib.sha256(cur_jar).hexdigest().lower() == ME_SHA.lower())
            except Exception:
                jar_ok = False
        if not jar_ok:
            jar_tmp = os.path.join(tdir, "cb-microemulator.jar")
            try:
                try:
                    rm(jar_tmp)
                except Exception:
                    pass
                lg("CloudBlue Game Java: đang tải MicroEmulator 2.0.4")
                dl(ME_URL, jar_tmp)
                if not ex(jar_tmp):
                    return False, "", "khong tai duoc microemulator.jar"
                jar_raw = rf(jar_tmp)
                if len(jar_raw) != ME_SIZE:
                    return False, "", "kich thuoc microemulator.jar khong khop (%d byte)" % len(jar_raw)
                got_jar_sha = hashlib.sha256(jar_raw).hexdigest().lower()
                if got_jar_sha != ME_SHA.lower():
                    return False, "", "sha256 microemulator.jar khong khop (%s)" % got_jar_sha[:16]
                wf(JAR_PATH, jar_raw)
            finally:
                try:
                    rm(jar_tmp)
                except Exception:
                    pass

        # 3. Ghi tool + tạo thư mục thư viện
        want_ps1 = ps1_bytes()
        need_write_ps1 = True
        if ex(PS1_PATH):
            try:
                if rf(PS1_PATH) == want_ps1:
                    need_write_ps1 = False
            except Exception:
                need_write_ps1 = True
        if need_write_ps1:
            wf(PS1_PATH, want_ps1)
        md(LIB_DIR + r"\games")

        # 4. Đăng ký Windows (-Register)
        ps_exe = os.path.join(str(env_map.get("SystemRoot") or r"C:\Windows"),
                              "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        rc, out = run_cmd([ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-STA",
                           "-File", PS1_PATH, "-Register"], REG_TIMEOUT_S)
        if rc != 0:
            return False, "", "dang ky CloudBlue Game Java tra ma %s %s" % (rc, str(out or "").strip()[:80])

        # 5. Kiểm đủ thành phần
        if not find_javaw(ex, env_map, glob_fn):
            return False, "", "thieu javaw.exe sau khi cai"
        if not ex(JAR_PATH):
            return False, "", "thieu microemulator.jar sau khi cai"
        jar_chk = rf(JAR_PATH)
        if len(jar_chk) != ME_SIZE or hashlib.sha256(jar_chk).hexdigest().lower() != ME_SHA.lower():
            return False, "", "microemulator.jar sai sha256 sau khi ghi"
        if not ex(PS1_PATH):
            return False, "", "thieu CloudBlueGameJava.ps1 sau khi ghi"
        if not ex(DESKTOP_LNK):
            return False, "", "thieu shortcut Desktop sau khi dang ky"
        return True, GJ_VER, ""
    except Exception as e:
        return False, "", "%s: %s" % (type(e).__name__, str(e)[:160])
