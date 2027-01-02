# =====================================================================================================
#  cloudblue-tao-iso   (ban 23.11j)
#  TAO FILE ISO "CloudBlue-PC.iso": bo cai Windows TU DONG cho may PC cho thue.
#
#  Chay trong Windows PowerShell (Admin) tren 1 may Windows 10/11 dang co file ISO Windows goc:
#     - nhan 1 hoac nhieu ISO goc (vi du 22H2 + 1511)  ->  1 ISO duy nhat chua ca hai ban
#     - (22.11c) kem them 1 ISO CachyOS (Linux) neu muon: khach / admin doi sang CachyOS tu web (cai tu USB van luon la Windows)
#     - khoi dong may tu ISO / USB do: tu chon o, dem nguoc 30 giay, XOA va cai Windows, tao phan vung cuu ho,
#       cai phan mem CloudBlue, may tu hien len trang quan tri
#  Script KHONG sua file ISO goc, KHONG dung gi toi o dia cua may dang chay (chi tao thu muc lam viec + file ISO moi).
#
#  Tham so (deu co the bo trong - script se hoi):
#     -Iso  "D:\Win10_22H2.iso","D:\Win10_1511.iso"     duong dan ISO goc (hoac thu muc da giai nen); them "D:\cachyos-desktop-linux-260809.iso" = kem CachyOS
#     -Out  "D:\CloudBlue-PC.iso"                       noi ghi ISO moi
#     -Work "D:\cb-work"                                thu muc lam viec (can trong ~2 lan tong dung luong ISO, KHONG co dau cach)
#     -TaiKhoan PC  -MatKhau ""                         tai khoan Windows tao san tren may cho thue. Mac dinh la tai khoan THUONG (khong co quyen Admin):
#                                                       khach khong go / sua duoc phan mem CloudBlue, khong dung duoc phan vung cuu ho; tren may khong con
#                                                       tai khoan quan tri nao dung duoc (moi viec quan tri di qua web).
#     -KhachAdmin                                       de tai khoan khach co quyen Admin (khach tu cai duoc moi phan mem, nhung pha duoc phan mem quan ly)
#     -GiuWork                                          giu thu muc lam viec sau khi xong
#     -Driver "2=D:\drv\lan.zip","2=D:\drv\vga.exe"     driver RIENG cho ban Windows cua ISO thu 2: file .exe .zip .7z .rar .cab hoac thu muc co file .inf.
#                                                       Khong dung tham so nay thi script HOI rieng cho tung ban (keo tha file / thu muc vao cua so).
#     -KhongHoi                                         khong hoi gi (chay tu dong): moi lua chon lay mac dinh; ma dang ky lay tu -MaDangKy / lan chay truoc
#     -Them "D:\cb-them"                                thu muc THEM vao bo cai (bo trong: tu tim thu muc ten cb-them nam canh file ISO):
#                                                         drivers\            driver cho MOI ban Windows (thu muc co file .inf, hoac goi .zip / .exe)
#                                                         drivers\1511\       driver chi cho ban 1511   (tuong tu: drivers\22h2\ ...)
#                                                         firstboot.d\        file .cmd .bat .ps1 chay 1 lan o lan dang nhap dau (firstboot.d\1511\ = chi ban 1511)
#                                                         wallpaper.jpg       anh nen rieng (khong co thi dung anh nen CloudBlue)
#     -KhongIso                                         chi dung cay thu muc, khong dong ISO
#     -KhongKiemMa                                      khong hoi may chu xem ma dang ky con hieu luc khong (mac dinh CO hoi: ma cu thi dung lai ngay,
#                                                       khoi mat cong tao ISO + cai may roi may khong hien len web)
#     -KhoaChung / -KhongKhoaChung                      khoa CAI DAT chung cua Microsoft (khong kich hoat ban quyen), chi de man hinh
#                                                       cai lan dau khong dung lai hoi key. Mac dinh: chi dien cho ban cu hon 1703 (vd 1511).
#  MA DANG KY (cbpc_...): script HOI khi chay - dung dan vao dong lenh, dung gui cho ai.
#
#  23.11g - ISO MAY CHU CLOUD PHONE:  -MayChu
#     Cai Windows nhu tren, roi may TU thanh may chu Cloud Phone: cai gia lap (MuMu / LDPlayer 9), phan mem CloudBlue, khoa Supabase,
#     duong ham Cloudflare phoneN + streamN, tu chay khi bat may, lenh A -> may chu hien tren web quan tri. Nguoi cai CHI go TEN MAY (win9 hoac 9).
#     Tai khoan Windows giu quyen Admin + tu dang nhap; KHONG dung ma dang ky may PC (may chu khong bao gio vao kho may PC cho thue).
#     Script hoi (chi nhap vao cua so, KHONG gui ai): khoa Supabase service_role, ma Cloudflare (tuy chon), gia lap + bo cai gia lap (keo tha).
#     -TenMien cloudblue.vn   -GiaLap mumu | ld | none   -BoCai "D:\MuMuInstaller.exe","D:\tpl_a15.mumudata"   -MayChuConf "D:\may-chu.conf" (tep KHOA=gia tri soan san)
#     ISO ghi ra: CloudBlue-MayChu-MuMu.iso / CloudBlue-MayChu-LD.iso / CloudBlue-MayChu-MayThat.iso (co -GiaLap) hoac CloudBlue-MayChu.iso ; doi bang -Out.
#     ISO may chu CO CHUA KHOA BI MAT: khong gui ai, khong dua len mang.
#  23.11m - ISO may chu: may cai xong KHONG hoi so may chu nua (lay SO trong ten go luc cai: "54 cp" -> win54; khong co so -> so ke tiep);
#     dieu khien tu xa nam o web > DT dam may > May chu (o Cai dat > Dieu khien), khong con o May cho thue; Windows ban cu loi TLS
#     (PowerShell "Could not create SSL/TLS secure channel") -> script cai may chu tu goi web / tai tep bang Python.
#  23.11k - ISO may chu: DIEU KHIEN TU XA nhu may cho thue. ISO kem 1 MA MAY CHU (script tu sinh, tu bao dau bam len web bang khoa Supabase);
#     Windows vua len la may TU HIEN o web > Bang quan tri > DT dam may > May chu (23.11m; truoc la May cho thue) -> Cai dat > "Dieu khien" la
#     vao man hinh may, KE CA khi phan cai may chu chua chay / dang loi. May chu KHONG BAO GIO vao kho cho thue (web chot - can SQL v53).
#     Web chua chay SQL v53 thi ISO van tao duoc, may chi chua hien; chay SQL xong chay lai lenh nay la may da cai tu hien (khong phai cai lai).
#  23.11j - SUA (ISO may chu): cai Windows xong may DUNG o man hinh nen, khong tu cai tiep - tac vu tu chay gan theo "TENMAY\taikhoan"
#     khong chay lai sau khi bo cai doi ten may. Gio dat 2 duong tu chay khong phu thuoc ten may (khoa Run + tac vu theo nhom Administrators),
#     va script cai may chu tu dat lai moi lan chay.
#  23.11i - Ma Cloudflare: huong dan tao tung buoc, dan SAI thi noi ro vi sao + cho dan lai ngay (khong phai chay lai lenh);
#     khoa Supabase da nhap dung duoc luu ngay (ma hoa) - chay lai khong phai dan lai.
#  23.11h - SUA: khoa Supabase kieu moi (sb_secret_...) bi bao "may chu TU CHOI" du khoa dung - PowerShell mac dinh tu xung la trinh duyet
#     ("Mozilla/5.0 ..."), Supabase chan khoa bi mat gui tu trinh duyet. Gio moi yeu cau web gui ten chuong trinh rieng (cloudblue-tao-iso/<ban>).
#  23.11g - DUNG LINK thay cho tep: moi cho nhan tep (-Iso, -Driver "1=...", -BoCai, va cac o keo tha) deu nhan LINK tai
#     (link chia se Google Drive, hoac link tai thang http / https). Script tu tai ve <thu muc lam viec>\dl\tai (lan sau dung lai, khong tai lai).
# =====================================================================================================
param(
  [string[]]$Iso = @(),
  [string]$Out = "",
  [string]$Work = "",
  [string]$TaiKhoan = "PC",
  [string]$MatKhau = "",
  [string]$Nhanh = "main",
  [string]$Nguon = "",
  [string]$MaDangKy = "",
  [switch]$GiuWork,
  [string]$Them = "",
  [string[]]$Driver = @(),
  [switch]$KhongHoi,
  [switch]$KhachAdmin,
  [switch]$KhongIso,
  [switch]$KhongKiemMa,
  [switch]$KhoaChung,
  [switch]$KhongKhoaChung,
  [switch]$MayChu,
  [string]$MayChuConf = "",
  [string]$TenMien = "",
  [string]$GiaLap = "",
  [string[]]$BoCai = @()
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$VER = "23.11m"
$REPO = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue"
$PYURL = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
$TOOLFILES = @("lib/cbsys.py", "lib/cbcore.py", "lib/cbrec.py", "pe/cb_pe.py", "pe/start.cmd", "boot/winpeshl.ini",
               "os/cb_provision.py", "os/provision.cmd", "os/cb_stage.py", "os/unattend.tpl.xml", "os/wallpaper.jpg",
               "agent/pcagent.py", "agent/cbgamejava.py", "agent/pcremote.py", "agent/pcvpn.py", "agent/watch.cmd", "agent/cbpc.cmd", "CAI-DAT.cmd", "cb_build.py",
               "linux/grubx64.efi", "linux/grub.cfg", "linux/cb-install.sh", "linux/cb-post.sh", "linux/cbagent.py", "linux/cbremote.py", "linux/cbcap.py",
               "maychu/may-chu-iso.ps1", "maychu/firstboot.ps1")
$CFAPI = "https://api.cloudflare.com/client/v4"
$UA = "cloudblue-tao-iso/" + $VER          # ten chuong trinh gui kem moi yeu cau web (khong de mac dinh "Mozilla/5.0" cua PowerShell)
$SbWhy = ""
$SrvWhy = ""
$LinkRoot = ""
$T0 = Get-Date
$Mounted = New-Object System.Collections.ArrayList
$Notes = New-Object System.Collections.ArrayList
$MountDir = ""
# oscdimg.exe 2.56 tren may chu ky hieu cua Microsoft (cung dia chi + ma kiem ma goi winget Microsoft.OSCDIMG dung)
$OSC_SHA = "2000160b2c5044691b2f9a0ac308e5207f273d4880a572457af16d05886ba861"
$OscInfo = ""
$OscWhy = New-Object System.Collections.ArrayList
$GetFileErr = ""
$PACKEXT = @(".exe", ".zip", ".7z", ".rar", ".cab")

function Say([string]$m, [string]$c = "Gray") { Write-Host $m -ForegroundColor $c }
function Step([string]$m) { Write-Host ""; Write-Host ("== " + $m) -ForegroundColor Cyan }
function Note([string]$m) { [void]$Notes.Add($m); Write-Host ("   (!) " + $m) -ForegroundColor Yellow }

function Stop-Build([string]$m) {
  Write-Host ""
  Write-Host ("!! DUNG: " + $m) -ForegroundColor Red
  Write-Host "   Chup / chep phan chu tu dong '== ' gan nhat toi day gui ho tro." -ForegroundColor Red
  throw "cb-stop"
}

function Run-Exe([string]$exe, [string[]]$a) {
  # Chay 1 chuong trinh ngoai, in thang ra man hinh, tra ma thoat (khong de chu loi cua no lam dung script). Khong chay duoc -> 9009.
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  $rc = 9009
  try { & $exe @a 2>&1 | ForEach-Object { Write-Host ("   " + $_) }; $rc = $LASTEXITCODE } catch { Write-Host ("   " + $_) }
  $ErrorActionPreference = $old
  return $rc
}

function Test-EnrollKey([string]$url, [string]$anon, [string]$key) {
  # Hoi may chu (ham pc_key_check, SQL v42): ma dang ky nay con dung duoc khong?
  # Tra:  "ok" = con hieu luc ; "bad" = ma cu / sai ; "nokey" = tren web dang tat ma ; "" = khong hoi duoc (mat mang, may chu chua co ham nay...)
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $h = @{ apikey = $anon; Authorization = ("Bearer " + $anon) }
    $body = '{"p_key":"' + $key + '"}'
    $r = Invoke-RestMethod -UserAgent $UA -Method Post -Uri ($url.TrimEnd("/") + "/rest/v1/rpc/pc_key_check") -Headers $h -ContentType "application/json" -Body $body -TimeoutSec 20
    if ($r.ok -eq $true) { return "ok" }
    if (("" + $r.err) -eq "BAD_KEY") { return "bad" }
    if (("" + $r.err) -eq "NO_KEY") { return "nokey" }
    return ""
  } catch { return "" }
}

function Get-File([string]$url, [string]$dst, [string]$agent = "") {
  # Tai 1 file (curl.exe cua Windows truoc, khong duoc thi Invoke-WebRequest). Loi thi ly do nam o $script:GetFileErr.
  $script:GetFileErr = ""
  $dir = Split-Path -Parent $dst
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force $dir | Out-Null }
  if (Test-Path $dst) { Remove-Item -Force $dst }
  $curl = Join-Path $env:SystemRoot "System32\curl.exe"
  if (Test-Path $curl) {
    $a = @("-fsSL", "--retry", "3", "--connect-timeout", "20", "-o", $dst)
    if ($agent) { $a += @("-A", $agent) }
    $a += $url
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $curl @a 2>$null | Out-Null
    $crc = $LASTEXITCODE
    $ErrorActionPreference = $old
    if ($crc -eq 0 -and (Test-Path $dst) -and ((Get-Item $dst).Length -gt 0)) { return $true }
    $script:GetFileErr = "curl ma " + $crc
  }
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $iw = @{ UseBasicParsing = $true; Uri = $url; OutFile = $dst }
    if ($agent) { $iw["UserAgent"] = $agent }
    Invoke-WebRequest @iw
    if ((Test-Path $dst) -and ((Get-Item $dst).Length -gt 0)) { return $true }
    $script:GetFileErr = ($script:GetFileErr + " ; tai ve file rong").Trim(" ;")
    return $false
  } catch {
    $script:GetFileErr = ($script:GetFileErr + " ; " + $_.Exception.Message).Trim(" ;")
    return $false
  }
}

function Run-Quiet([string]$exe, [string[]]$a) {
  # Chay 1 chuong trinh ngoai, KHONG in gi ra man hinh, tra ma thoat.
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  $rc = 1
  try { & $exe @a 2>&1 | Out-Null; $rc = $LASTEXITCODE } catch { $rc = 1 }
  $ErrorActionPreference = $old
  return $rc
}

function Test-There([string]$p) {
  # Test-Path khong nem loi khi duong dan co ky tu la (nguoi dung dan nham).
  if (-not $p) { return $false }
  try { return [bool](Test-Path -LiteralPath $p) } catch { return $false }
}

function Test-IsoPath([string]$p) {
  # File .iso, hoac thu muc (bo cai da giai nen).
  try { if (Test-Path -LiteralPath $p -PathType Container) { return $true } } catch { return $false }
  return [bool]($p -match '\.iso$')
}

function Split-Paths([string]$line) {
  # 1 dong nguoi dung dan / keo tha -> cac duong dan. Keo nhieu file 1 luc thi cac duong dan cach nhau bang dau cach,
  # cai nao co dau cach thi nam trong nhay kep.
  $t = ("" + $line).Trim()
  if (-not $t) { return }
  $one = Clean-Path $t
  if (Test-There $one) { return $one }
  foreach ($mm in [regex]::Matches($t, '"([^"]+)"|(\S+)')) {
    $v = ("" + $mm.Groups[1].Value + $mm.Groups[2].Value).Trim()
    if ($v) { $v }
  }
}

function Test-NvidiaName([string]$n) {
  # Goi cai VGA NVIDIA (466.77-notebook-win10-64bit-international-whql.exe ...) hoac file script da danh dau nvidia-vga-...
  return [bool](($n -match '^\d{3}\.\d{2}-(notebook|desktop)-.*\.exe$') -or ($n -match '^nvidia-vga-.*\.exe$'))
}

function Count-Inf([string]$dir) {
  if (-not (Test-There $dir)) { return 0 }
  return @(Get-ChildItem -LiteralPath $dir -Recurse -File -Filter *.inf -ErrorAction SilentlyContinue).Count
}

function Test-DriverDrop([string]$p) {
  # Thu nguoi dung keo tha lam driver co dung duoc khong: "" = duoc, con lai = ly do tu choi.
  if (-not (Test-There $p)) { return ("khong thay " + $p) }
  $it = Get-Item -LiteralPath $p
  if ($it.PSIsContainer) {
    if ($it.FullName.TrimEnd("\").Length -le 3) { return ("day la ca o dia - hay keo dung thu muc driver: " + $p) }
    $hit = @(Get-ChildItem -LiteralPath $it.FullName -Recurse -File -ErrorAction SilentlyContinue | Where-Object { ($_.Extension -eq ".inf") -or ($PACKEXT -contains $_.Extension.ToLower()) } | Select-Object -First 1).Count
    if ($hit -eq 0) { return ("thu muc nay khong co file .inf / .exe / .zip nao: " + $p) }
    return ""
  }
  $ext = $it.Extension.ToLower()
  if ($ext -eq ".iso") { return ("day la file ISO, khong phai driver: " + $p) }
  if ($ext -eq ".inf") { return ("file .inf phai di cung cac file khac cua driver - hay keo CA THU MUC chua no: " + $p) }
  if (-not ($PACKEXT -contains $ext)) { return ("chi nhan file .exe .zip .7z .rar .cab hoac thu muc driver: " + $p) }
  return ""
}

function Get-DropText([string]$p) {
  $it = Get-Item -LiteralPath $p
  if ($it.PSIsContainer) { return ($it.Name + "  (thu muc, " + (Count-Inf $it.FullName) + " file .inf)") }
  return ($it.Name + "  (" + [math]::Round($it.Length / 1MB, 1) + " MB)")
}

function Get-DropName([IO.FileInfo]$f) {
  # Ten file khi chep vao bo cai. Goi VGA NVIDIA da bi doi ten (khong con dang 466.77-notebook-...) -> them tien to nvidia-vga-
  # de cb_build.py van nhan ra va cho cai im lang o lan dang nhap dau.
  $n = $f.Name
  if (($f.Extension -eq ".exe") -and (-not (Test-NvidiaName $n))) {
    $co = ""
    try { $co = "" + $f.VersionInfo.CompanyName } catch { $co = "" }
    if ($co -match "NVIDIA") { $n = "nvidia-vga-" + $n }
  }
  return $n
}

function Free-Name([string]$dir, [string]$name) {
  # Duong dan chua co ai dung trong $dir cho ten $name (ten chi giu chu / so / _ . - de cong cu nao cung doc duoc).
  $n = ($name -replace '[^A-Za-z0-9_.-]', '_')
  if (-not $n.Trim("._")) { $n = "driver" }
  $bn = [IO.Path]::GetFileNameWithoutExtension($n)
  $ex = [IO.Path]::GetExtension($n)
  $c = Join-Path $dir $n
  $i = 1
  while (Test-Path -LiteralPath $c) { $i++; $c = Join-Path $dir ($bn + "_" + $i + $ex) }
  return $c
}

function Get-OsTag([string]$osver) {
  # "10.0.19045.4291" -> "22H2" ; "10.0.10586.0" -> "1511"  (chi de hien cho nguoi dung de nhin)
  $b = 0
  if (("" + $osver) -match '^\d+\.\d+\.(\d+)') { $b = [int]$Matches[1] }
  $map = @{ 10240 = "1507"; 10586 = "1511"; 14393 = "1607"; 15063 = "1703"; 16299 = "1709"; 17134 = "1803"; 17763 = "1809"; 18362 = "1903"; 18363 = "1909"; 19041 = "2004"; 19042 = "20H2"; 19043 = "21H1"; 19044 = "21H2"; 19045 = "22H2"; 22000 = "11-21H2"; 22621 = "11-22H2"; 22631 = "11-23H2"; 26100 = "11-24H2"; 26200 = "11-25H2" }
  if ($map.ContainsKey($b)) { return ("" + $map[$b]) }
  return ("build " + $b)
}

function Expand-One([string]$file, [string]$to, [string]$seven) {
  # Giai nen 1 goi driver ra thu muc $to, thu lan luot cac cong cu co tren may. Tra so file .inf lay duoc (0 = khong duoc).
  $ext = [IO.Path]::GetExtension($file).ToLower()
  $tar = Join-Path $env:SystemRoot "System32\tar.exe"
  $exp = Join-Path $env:SystemRoot "System32\expand.exe"
  $rar = ""
  foreach ($pf in @($env:ProgramFiles, ${env:ProgramFiles(x86)})) {
    if ($pf -and (-not $rar) -and (Test-Path (Join-Path $pf "WinRAR\WinRAR.exe"))) { $rar = Join-Path $pf "WinRAR\WinRAR.exe" }
  }
  foreach ($way in @("zip", "cab", "7z", "rar", "tar")) {
    if (($way -eq "zip") -and ($ext -ne ".zip")) { continue }
    if (($way -eq "cab") -and ($ext -ne ".cab")) { continue }
    if (($way -eq "7z") -and (-not $seven)) { continue }
    if (($way -eq "rar") -and (-not $rar)) { continue }
    if (($way -eq "tar") -and (-not (Test-Path $tar))) { continue }
    New-Item -ItemType Directory -Force $to | Out-Null
    if ($way -eq "zip") { try { Expand-Archive -Force -LiteralPath $file -DestinationPath $to } catch { } }
    elseif ($way -eq "cab") { [void](Run-Quiet $exp @("-F:*", $file, $to)) }
    elseif ($way -eq "7z") { [void](Run-Quiet $seven @("x", "-y", ("-o" + $to), $file)) }
    elseif ($way -eq "rar") { [void](Run-Quiet $rar @("x", "-ibck", "-inul", "-y", "-o+", $file, ($to.TrimEnd("\") + "\"))) }
    else { [void](Run-Quiet $tar @("-xf", $file, "-C", $to)) }
    $n = Count-Inf $to
    if ($n -gt 0) { return $n }
  }
  return 0
}

function Expand-DriverPacks([string]$dir) {
  # Goi driver de nguyen file (.zip .cab .7z .rar, hoac .exe tu giai nen) nam ngay trong cb\drivers hoac trong thu muc con cap 1
  # (vi du drivers\1511, hoac _img2 = driver nguoi dung keo tha cho ban Windows cua ISO thu 2)
  #   ->  giai nen ra thu muc cung ten de lay file .inf (bo cai chi nap duoc driver dang .inf).
  # Cong cu: Expand-Archive (.zip), expand.exe (.cab), 7-Zip / WinRAR neu may nay co cai, tar.exe cua Windows.
  # Thu muc da co san file .inf ngay trong no thi khong dung toi (tru thu muc _img: moi file trong do deu la goi nguoi dung dua).
  # Goi VGA NVIDIA KHONG giai nen o day: cb_build.py chuyen no sang firstboot.d de cai im lang o lan dang nhap dau.
  $seven = ""
  $cands = @((Join-Path $env:ProgramFiles "7-Zip\7z.exe"))
  $pf86 = ${env:ProgramFiles(x86)}
  if ($pf86) { $cands += (Join-Path $pf86 "7-Zip\7z.exe") }
  foreach ($c in $cands) { if ((-not $seven) -and (Test-Path $c)) { $seven = $c } }
  $tops = @($dir)
  foreach ($d in @(Get-ChildItem -LiteralPath $dir -Directory)) { $tops += $d.FullName }
  foreach ($t in $tops) {
    $staged = [bool]((Split-Path -Leaf $t) -match '^_img\d+$')
    if ((-not $staged) -and (@(Get-ChildItem -LiteralPath $t -File -Filter *.inf).Count -gt 0)) { continue }
    $packs = @(Get-ChildItem -LiteralPath $t -File | Where-Object { ($PACKEXT -contains $_.Extension.ToLower()) -and ($staged -or ($_.Extension -ne ".exe") -or ($_.Length -gt 1MB)) })
    foreach ($f in $packs) {
      if (Test-NvidiaName $f.Name) { continue }
      $to = Join-Path $t ($f.BaseName -replace '[^A-Za-z0-9_.-]', '_')
      if (Test-Path -LiteralPath $to) { $to = $to + "_x" }
      $ninf = Expand-One $f.FullName $to $seven
      if ($ninf -gt 0) {
        Remove-Item -LiteralPath $f.FullName -Force
        Say ("   da giai nen goi driver " + $f.Name + " (" + $ninf + " file .inf)") "DarkGray"
      } else {
        if (Test-Path -LiteralPath $to) { Remove-Item -LiteralPath $to -Recurse -Force -ErrorAction SilentlyContinue }
        $hint = ""
        if ((-not $seven) -and ($f.Extension -ne ".zip")) { $hint = " (may nay chua cai 7-Zip: cai 7-Zip tu 7-zip.org roi chay lai co the giai nen duoc)" }
        if ($staged) {
          Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue
          Note ("Goi driver " + $f.Name + ": khong lay ra duoc file .inf nao" + $hint + " -> KHONG dua vao bo cai. Cach chac an: tren 1 may dang chay tot ban Windows do (da du driver), mo PowerShell (Admin) chay   dism /online /export-driver /destination:D:\drv   roi keo thu muc D:\drv vao buoc hoi driver.")
        } else {
          Note ("Goi driver " + $f.Name + ": giai nen khong ra file .inf nao" + $hint + " - se KHONG nap duoc kieu driver (neu la bo cai .exe thi dung lenh chay lan dau trong firstboot.d).")
        }
      }
    }
  }
}

function Get-Sha([string]$p) { return (Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower() }

function Clean-Path([string]$p) { return $p.Trim().Trim('"').Trim("'").Trim() }

function Test-FileLocked([string]$p) {
  # File DANG CO ma chuong trinh khac dang giu (vi du may ao Hyper-V dang gan file ISO do) -> $true. Khong co file / mo duoc binh thuong -> $false.
  if (-not $p) { return $false }
  if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { return $false }
  try {
    $fs = [System.IO.File]::Open($p, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
    $fs.Close()
    return $false
  } catch {
    $ex = $_.Exception
    while ($ex) {
      if ($ex -is [System.IO.IOException]) { return $true }      # dang bi giu (sharing violation). Loi khac (file chi-doc...) thi Remove-Item -Force tu lo.
      $ex = $ex.InnerException
    }
    return $false
  }
}

function Get-FreeOut([string]$p) {
  # File ISO dich dang bi giu -> tra ten ben canh chua bi giu: <ten>-2.iso, <ten>-3.iso ... Khong bi giu -> tra nguyen $p. Het 20 ten deu bi giu -> tra chuoi rong.
  if (-not (Test-FileLocked $p)) { return $p }
  $dir = Split-Path -Parent $p
  $leaf = Split-Path -Leaf $p
  $stem = [System.IO.Path]::GetFileNameWithoutExtension($leaf)
  $ext = [System.IO.Path]::GetExtension($leaf)
  for ($i = 2; $i -le 21; $i++) {
    $c = Join-Path $dir ($stem + "-" + $i + $ext)
    if (-not (Test-FileLocked $c)) { return $c }
  }
  return ""
}

function Get-ImageList([string]$file) {
  # Tra danh sach ban (index) trong 1 file install.wim / .esd: Index, Name, Edition, Version, Lang, Arch
  $res = @()
  try {
    $list = @(Get-WindowsImage -ImagePath $file)
    foreach ($it in $list) {
      $d = Get-WindowsImage -ImagePath $file -Index $it.ImageIndex
      $iv = "" + $d.Version
      if ($d.SPBuild -and ($iv.Split(".").Count -lt 4)) { $iv = $iv + "." + $d.SPBuild }
      $lang = "en-US"
      try { if ($d.Languages -and $d.Languages.Count -gt 0) { $lang = "" + $d.Languages[[int]$d.DefaultLanguageIndex] } } catch { }
      $res += [pscustomobject]@{ Index = [int]$it.ImageIndex; Name = "" + $d.ImageName; Edition = "" + $d.EditionId; Version = $iv; Lang = $lang; Arch = [int]$d.Architecture }
    }
    return $res
  } catch {
    Say ("   (Get-WindowsImage loi: " + $_.Exception.Message + " -> doc bang dism)") "DarkGray"
    $res = @()
  }
  $txt = & dism.exe /English /Get-WimInfo "/WimFile:$file" 2>$null
  $idx = @($txt | Where-Object { $_ -match '^Index : (\d+)' } | ForEach-Object { [int]($_ -replace '^Index : ', '') })
  foreach ($i in $idx) {
    $t = & dism.exe /English /Get-WimInfo "/WimFile:$file" "/Index:$i" 2>$null
    $g = { param($k) $l = $t | Where-Object { $_ -match ("^" + $k + " : ") } | Select-Object -First 1; if ($l) { ($l -replace ("^" + $k + " : "), "").Trim() } else { "" } }
    $iv = & $g "Version"
    $spb = & $g "ServicePack Build"
    if ($spb -and ($iv.Split(".").Count -lt 4)) { $iv = $iv + "." + $spb }
    $arch = 0
    if ((& $g "Architecture") -eq "x64") { $arch = 9 }
    $lang = "en-US"
    $ll = $t | Where-Object { $_ -match '\(Default\)' } | Select-Object -First 1
    if ($ll) { $lang = ($ll -replace '\(Default\)', '').Trim() }
    $res += [pscustomobject]@{ Index = $i; Name = (& $g "Name"); Edition = (& $g "Edition"); Version = $iv; Lang = $lang; Arch = $arch }
  }
  return $res
}

function Test-Pe([string]$p) {
  # File chuong trinh Windows (bat dau bang "MZ") va co co hop ly cho oscdimg.exe?
  try {
    $it = Get-Item -LiteralPath $p
    if (($it.Length -lt 16KB) -or ($it.Length -gt 32MB)) { return $false }
    $fs = [IO.File]::OpenRead($it.FullName)
    try { $b0 = $fs.ReadByte(); $b1 = $fs.ReadByte() } finally { $fs.Close() }
    return [bool](($b0 -eq 77) -and ($b1 -eq 90))
  } catch { return $false }
}

function Find-Oscdimg([string]$dl, [string[]]$near) {
  # Tim oscdimg.exe (cong cu dong ISO cua Microsoft): bo ADK da cai -> canh script / canh file ISO -> ban da tai lan truoc -> tai tu may chu Microsoft.
  # Ban tai ve duoc kiem bang ma kiem SHA-256 da ghim (file tren may chu ky hieu cua Microsoft KHONG kem chu ky so nen khong kiem chu ky duoc).
  # Ket qua: duong dan ("" = khong co). $script:OscInfo = lay tu dau ; $script:OscWhy = cac ly do that bai.
  $c = @()
  foreach ($pf in @(${env:ProgramFiles(x86)}, $env:ProgramFiles)) {
    if ($pf) {
      foreach ($arch in @("amd64", "x86")) { $c += (Join-Path $pf ("Windows Kits\10\Assessment and Deployment Kit\Deployment Tools\" + $arch + "\Oscdimg\oscdimg.exe")) }
    }
  }
  if ($PSScriptRoot) { $c += (Join-Path $PSScriptRoot "oscdimg.exe") }
  foreach ($n in $near) { if ($n) { $c += (Join-Path $n "oscdimg.exe") } }
  foreach ($p in $c) {
    if ((Test-There $p) -and (Test-Pe $p)) { $script:OscInfo = "co san tren may: " + $p; return $p }
  }
  $dst = Join-Path $dl "oscdimg.exe"
  if ((Test-There $dst) -and (Test-Pe $dst)) {
    $h = Get-Sha $dst
    $script:OscInfo = "ban da tai lan truoc, ma kiem " + $h.Substring(0, 16) + $(if ($h -eq $OSC_SHA) { " (khop ban Microsoft 2.56)" } else { " (khong phai ban da ghim)" })
    return $dst
  }
  Say "   tai oscdimg.exe (cong cu dong ISO cua Microsoft, ~150KB) tu may chu Microsoft..." "DarkGray"
  foreach ($s in @(@("688CABB065000", $OSC_SHA), @("3D44737265000", ""))) {
    $url = "https://msdl.microsoft.com/download/symbols/oscdimg.exe/" + $s[0] + "/oscdimg.exe"
    $ok = Get-File $url $dst "Microsoft-Symbol-Server/10.0.0.0"
    if (-not $ok) {
      $e1 = $script:GetFileErr
      $ok = Get-File $url $dst
      if (-not $ok) { [void]$script:OscWhy.Add($s[0] + ": tai loi (" + $e1 + " | " + $script:GetFileErr + ")"); continue }
    }
    $len = (Get-Item -LiteralPath $dst).Length
    $h = Get-Sha $dst
    if ($s[1] -and ($h -ne $s[1])) {
      [void]$script:OscWhy.Add($s[0] + ": ma kiem khac ban da ghim (" + $h.Substring(0, 16) + ", " + $len + " byte)")
      Remove-Item -LiteralPath $dst -Force -ErrorAction SilentlyContinue
      continue
    }
    if ((-not $s[1]) -and (-not (Test-Pe $dst))) {
      [void]$script:OscWhy.Add($s[0] + ": file tai ve khong phai chuong trinh Windows (" + $len + " byte)")
      Remove-Item -LiteralPath $dst -Force -ErrorAction SilentlyContinue
      continue
    }
    $sg = "?"
    try { $sg = "" + (Get-AuthenticodeSignature -LiteralPath $dst).Status } catch { $sg = "?" }
    $script:OscInfo = "tai tu msdl.microsoft.com/" + $s[0] + ", " + $len + " byte, ma kiem " + $h.Substring(0, 16) + $(if ($s[1]) { " KHOP ban da ghim" } else { " (ban du phong, khong ghim)" }) + ", chu ky so: " + $sg
    return $dst
  }
  return ""
}

# ----------------------------------------------------------------------------------------------------- link thay cho tep (23.11g)
function Test-Link([string]$t) { return [bool]((("" + $t).Trim().Trim('"')) -match '^(https?|file)://') }

function ConvertTo-DirectUrl([string]$u) {
  # Link chia se Google Drive -> link tai thang ; link khac giu nguyen
  $t = ("" + $u).Trim().Trim('"')
  if ($t -match 'drive\.google\.com/file/d/([A-Za-z0-9_-]{20,})') { return ("https://drive.usercontent.google.com/download?id=" + $Matches[1] + "&export=download&confirm=t") }
  if ($t -match 'drive\.google\.com/.*[?&]id=([A-Za-z0-9_-]{20,})') { return ("https://drive.usercontent.google.com/download?id=" + $Matches[1] + "&export=download&confirm=t") }
  return $t
}

function Get-DefaultWork {
  # Thu muc lam viec khi nguoi dung khong chi dinh: o cung con trong nhieu nhat; uu tien cho lan chay truoc da dung (con giu phan da tai).
  $vols = @(Get-Volume | Where-Object { $_.DriveType -eq "Fixed" -and $_.DriveLetter } | Sort-Object SizeRemaining -Descending)
  if ($vols.Count -eq 0) { return "" }
  $w = "" + $vols[0].DriveLetter + ":\cb-work"
  foreach ($v in $vols) {
    $prev = "" + $v.DriveLetter + ":\cb-work"
    if (Test-Path -LiteralPath (Join-Path $prev "dl")) { $w = $prev; break }
  }
  return $w
}

function Get-LinkName([string]$hdrFile, [string]$url) {
  # Ten tep cua 1 link: may chu bao (Content-Disposition) -> khong co thi lay doan cuoi cua link ; bo ky tu khong dung duoc trong ten tep
  $name = ""
  if (Test-Path -LiteralPath $hdrFile) {
    foreach ($ln in @(Get-Content -LiteralPath $hdrFile)) {
      $l = "" + $ln
      if ($l -match '^\s*content-disposition\s*:') {
        if ($l -match "filename\*\s*=\s*[A-Za-z0-9-]*''([^;]+)") { try { $name = [uri]::UnescapeDataString($Matches[1].Trim()) } catch { $name = "" } }
        elseif ($l -match 'filename\s*=\s*"([^"]+)"') { $name = $Matches[1] }
        elseif ($l -match 'filename\s*=\s*([^;]+)') { $name = $Matches[1].Trim() }
      }
    }
  }
  if (-not $name) {
    $path = (("" + $url) -split '[?#]')[0].TrimEnd("/")
    try { $name = [uri]::UnescapeDataString(($path -split '/')[-1]) } catch { $name = "" }
    if ($url -match 'drive\.(usercontent\.)?google\.com') { $name = "" }
  }
  $name = (("" + $name) -replace '[\\/:*?"<>|]', "_").Trim().Trim(".")
  if (-not $name) { $name = "tai-ve.bin" }
  return $name
}

function Get-DriveFormUrl([string]$htmlFile, [string]$fromUrl) {
  # Tep lon tren Google Drive: thay vi tep, may chu tra ve trang "khong quet duoc virus - van tai?" co form id="download-form".
  # Ham nay lay link tai that tu form do (dia chi action + moi o an: id, export, confirm, uuid...). Khong phai trang do, hoac form
  # tro sang may chu la (khong phai Google, khong cung may chu voi link dang tai) -> "".
  $t = ""
  try {
    if ((Get-Item -LiteralPath $htmlFile).Length -gt 2MB) { return "" }
    $t = [IO.File]::ReadAllText($htmlFile)
  } catch { return "" }
  $fm = [regex]::Match($t, '<form\b[^>]*\bid\s*=\s*"download-form"[^>]*>', "IgnoreCase")
  if (-not $fm.Success) { return "" }
  $am = [regex]::Match($fm.Value, '\baction\s*=\s*"([^"]+)"', "IgnoreCase")
  if (-not $am.Success) { return "" }
  $act = $am.Groups[1].Value.Replace("&amp;", "&")
  if (-not ($act -match '^https://([a-z0-9-]+\.)*(google\.com|googleusercontent\.com)/')) {
    $o1 = [regex]::Match(("" + $fromUrl), '^[a-z]+://[^/?#]*', "IgnoreCase").Value
    $o2 = [regex]::Match($act, '^[a-z]+://[^/?#]*', "IgnoreCase").Value
    if ((-not $o1) -or ($o1 -ne $o2)) { return "" }
  }
  $body = $t.Substring($fm.Index)
  $endAt = $body.IndexOf("</form", [StringComparison]::OrdinalIgnoreCase)
  if ($endAt -gt 0) { $body = $body.Substring(0, $endAt) }
  $pairs = New-Object System.Collections.ArrayList
  foreach ($im in [regex]::Matches($body, '<input\b[^>]*>', "IgnoreCase")) {
    $tag = "" + $im.Value
    if (-not ($tag -match 'type\s*=\s*"hidden"')) { continue }
    $nm = [regex]::Match($tag, '\bname\s*=\s*"([^"]+)"', "IgnoreCase")
    if (-not $nm.Success) { continue }
    $vm = [regex]::Match($tag, '\bvalue\s*=\s*"([^"]*)"', "IgnoreCase")
    $val = ""
    if ($vm.Success) { $val = $vm.Groups[1].Value.Replace("&amp;", "&") }
    [void]$pairs.Add(([uri]::EscapeDataString($nm.Groups[1].Value) + "=" + [uri]::EscapeDataString($val)))
  }
  if ($pairs.Count -eq 0) { return "" }
  $sep = "?"
  if ($act.Contains("?")) { $sep = "&" }
  return ($act + $sep + ($pairs -join "&"))
}

function Get-LinkFile([string]$url, [string]$dir) {
  # Tai 1 tep tu link vao $dir. Tra @{ path ; why } - why khac rong = khong tai duoc (ly do). Khong nem loi.
  # Google Drive voi tep lon: lan dau co the nhan ve trang hoi xac nhan -> tu lay link that trong trang do roi tai lai (1 lan).
  $res = @{ path = ""; why = "" }
  $curl = Join-Path $env:SystemRoot "System32\curl.exe"
  if (-not (Test-Path -LiteralPath $curl)) { $res.why = "may nay khong co curl.exe (Windows qua cu)"; return $res }
  New-Item -ItemType Directory -Force $dir | Out-Null
  $tmp = Join-Path $dir "tai-ve.tmp"
  $hdr = Join-Path $dir "tai-ve.hdr"
  $jar = Join-Path $dir "tai-ve.jar"
  Remove-Item -Force -LiteralPath $tmp, $hdr, $jar -ErrorAction SilentlyContinue
  $direct = ConvertTo-DirectUrl $url
  $quiet = $true
  try { $quiet = [Console]::IsErrorRedirected } catch { $quiet = $true }
  $len = 0
  $got = 0
  $head = New-Object byte[] 256
  foreach ($lan in 1..2) {
    Remove-Item -Force -LiteralPath $tmp, $hdr -ErrorAction SilentlyContinue
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $rc = 9009
    try {
      if ($quiet) { & $curl -L --fail --retry 2 --connect-timeout 30 -sS -b $jar -c $jar -D $hdr -o $tmp $direct 2>&1 | ForEach-Object { Write-Host ("   " + $_) } }
      else { & $curl -L --fail --retry 2 --connect-timeout 30 -b $jar -c $jar "-#" -D $hdr -o $tmp $direct }           # cua so that: de curl ve thanh tien do
      $rc = $LASTEXITCODE
    } catch { Write-Host ("   " + $_) }
    $ErrorActionPreference = $old
    if (($rc -ne 0) -or (-not (Test-Path -LiteralPath $tmp))) {
      Remove-Item -Force -LiteralPath $tmp, $jar -ErrorAction SilentlyContinue
      $res.why = "curl ma " + $rc + " (link sai / chua chia se cong khai / mat mang)"; return $res
    }
    $len = (Get-Item -LiteralPath $tmp).Length
    $fs = [IO.File]::OpenRead($tmp)
    try { $got = $fs.Read($head, 0, 256) } finally { $fs.Close() }
    $htxt = [Text.Encoding]::ASCII.GetString($head, 0, $got).TrimStart().ToLower()
    if (-not ($htxt.StartsWith("<!doctype html") -or $htxt.StartsWith("<html"))) { break }
    $next = ""
    if ($lan -eq 1) { $next = Get-DriveFormUrl $tmp $direct }
    if (-not $next) {
      Remove-Item -Force -LiteralPath $tmp, $jar -ErrorAction SilentlyContinue
      $res.why = "link tra ve TRANG WEB chu khong phai tep (Google Drive: tep chua chia se 'Bat ky ai co link', hoac dang het luot tai)"; return $res
    }
    Say "   (Google Drive hoi xac nhan vi tep lon - tu xac nhan roi tai tiep)" "DarkGray"
    $direct = $next
  }
  Remove-Item -Force -LiteralPath $jar -ErrorAction SilentlyContinue
  $name = Get-LinkName $hdr $url
  $ext = [IO.Path]::GetExtension($name).ToLower()
  if (($ext -eq ".exe") -and (($got -lt 2) -or ($head[0] -ne 0x4D) -or ($head[1] -ne 0x5A))) { Remove-Item -Force -LiteralPath $tmp -ErrorAction SilentlyContinue; $res.why = "tep tai ve khong phai tep .exe that (" + $name + ")"; return $res }
  if (($ext -eq ".iso") -and ($len -lt 50MB)) { Remove-Item -Force -LiteralPath $tmp -ErrorAction SilentlyContinue; $res.why = "tep ISO tai ve qua nho (" + [math]::Round($len / 1MB) + " MB) - link hong?"; return $res }
  $dst = Join-Path $dir $name
  if (Test-Path -LiteralPath $dst) { Remove-Item -Force -LiteralPath $dst }
  Move-Item -LiteralPath $tmp -Destination $dst -Force
  Remove-Item -Force -LiteralPath $hdr -ErrorAction SilentlyContinue
  $res.path = $dst
  return $res
}

function Resolve-Link([string]$url) {
  # Link -> duong dan tep da tai (trong <thu muc lam viec>\dl\tai\<ma link>). Da tai lan truoc thi dung lai. Khong tai duoc -> dung, noi ro.
  $u = ("" + $url).Trim().Trim('"')
  if (-not $script:LinkRoot) {
    if (-not $script:Work) { $script:Work = Get-DefaultWork }
    if (-not $script:Work) { Stop-Build "Khong tim thay o cung nao de lam viec - dung tham so -Work D:\cb-work" }
    $script:LinkRoot = Join-Path (Clean-Path $script:Work) "dl\tai"
  }
  $sha = [BitConverter]::ToString((New-Object Security.Cryptography.SHA1Managed).ComputeHash([Text.Encoding]::UTF8.GetBytes($u))).Replace("-", "").Substring(0, 12).ToLower()
  $dir = Join-Path $script:LinkRoot $sha
  $have = @(Get-ChildItem -LiteralPath $dir -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch '^tai-ve\.(tmp|hdr|jar)$' })
  if ($have.Count -gt 0) {
    Say ("   link da tai lan truoc -> dung lai: " + $have[0].Name + " (" + [math]::Round($have[0].Length / 1MB) + " MB)") "DarkGray"
    return $have[0].FullName
  }
  $short = $u
  if ($short.Length -gt 70) { $short = $short.Substring(0, 67) + "..." }
  Say ("   dang tai tu link: " + $short + "  (tep lon co the mat nhieu phut)") "White"
  $r = Get-LinkFile $u $dir
  if ($r.why) { Stop-Build ("Khong tai duoc tu link - " + $r.why + ". Tai tep bang trinh duyet roi keo tha tep vao cua so (hoac dua duong dan tep).  Link: " + $short) }
  Say ("   da tai: " + (Split-Path -Leaf $r.path) + " (" + [math]::Round((Get-Item -LiteralPath $r.path).Length / 1MB) + " MB)") "Green"
  return $r.path
}

# ----------------------------------------------------------------------------------------------------- ISO may chu Cloud Phone (23.11g)
function Read-Secret([string]$q) {
  # Hoi 1 chuoi bi mat (khong hien khi go / dan).
  $sec = Read-Host $q -AsSecureString
  return ("" + [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))).Trim()
}

function Get-JwtRole([string]$jwt) {
  # Khoa Supabase kieu eyJ...: doc muc "role" (service_role / anon). Khong doc duoc -> "".
  try {
    $part = (("" + $jwt) -split '\.')[1].Replace("-", "+").Replace("_", "/")
    while (($part.Length % 4) -ne 0) { $part += "=" }
    $j = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($part)) | ConvertFrom-Json
    return ("" + $j.role)
  } catch { return "" }
}

function Test-SbKeyShape([string]$key) {
  # "" = dung dang khoa service_role ; khac "" = ly do sai
  $k = ("" + $key).Trim()
  if ($k.Length -lt 30) { return "khoa qua ngan" }
  if ($k.StartsWith("sb_secret_")) { return "" }
  if ($k.StartsWith("sb_publishable_")) { return "day la khoa CONG KHAI (publishable) - can khoa service_role / secret" }
  if ($k.StartsWith("eyJ")) {
    $role = Get-JwtRole $k
    if ($role -eq "service_role") { return "" }
    if ($role) { return ("day la khoa '" + $role + "' - can khoa service_role (Supabase > Project Settings > API Keys > service_role > Reveal)") }
    return "khong doc duoc khoa (copy lai ca khoa)"
  }
  return "khoa service_role bat dau bang eyJ... hoac sb_secret_..."
}

function Get-WebErr($er) {
  # Loi cua Invoke-RestMethod / Invoke-WebRequest -> @{ code ; text }  (text = noi dung may chu tra ve, gon 1 dong). May chu khong tra loi -> code 0.
  $code = 0
  $txt = ""
  try { $code = [int]$er.Exception.Response.StatusCode } catch { $code = 0 }
  try { if ($er.ErrorDetails -and $er.ErrorDetails.Message) { $txt = "" + $er.ErrorDetails.Message } } catch { $txt = "" }
  if ((-not $txt) -and ($code -gt 0)) {
    try {
      $rs = $er.Exception.Response.GetResponseStream()
      try { $rs.Position = 0 } catch { }
      $sr = New-Object IO.StreamReader($rs)
      $txt = $sr.ReadToEnd()
      $sr.Close()
    } catch { $txt = "" }
  }
  $txt = (("" + $txt) -replace '\s+', ' ').Trim()
  if ($txt.Length -gt 300) { $txt = $txt.Substring(0, 300) }
  return @{ code = $code; text = $txt }
}

function Test-SbService([string]$url, [string]$key) {
  # Hoi may chu: khoa nay doc duoc bang may chu khong?  "ok" | "bad" (401 / 403) | "" (khong hoi duoc)
  # Ly do may chu tu choi (da che khoa) nam o $script:SbWhy.
  # PHAI gui ten chuong trinh rieng (-UserAgent): PowerShell mac dinh tu xung la "Mozilla/5.0 ..." -> Supabase coi la TRINH DUYET
  # va tu choi moi khoa sb_secret_... bang ma 401 du khoa dung.
  $script:SbWhy = ""
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $h = @{ apikey = $key; Authorization = ("Bearer " + $key) }
    $r = Invoke-WebRequest -UseBasicParsing -UserAgent $UA -Method Get -Uri ($url.TrimEnd("/") + "/rest/v1/cloud_nodes?select=id&limit=1") -Headers $h -TimeoutSec 20
    if ([int]$r.StatusCode -eq 200) { return "ok" }
    return ""
  } catch {
    $we = Get-WebErr $_
    if (($we.code -eq 401) -or ($we.code -eq 403)) {
      $txt = "" + $we.text
      if ($key) { $txt = $txt.Replace($key, "***") }
      if ($txt.Length -gt 160) { $txt = $txt.Substring(0, 160) }
      $script:SbWhy = ("HTTP " + $we.code + " " + $txt).Trim()
      return "bad"
    }
    return ""
  }
}

function Get-CfWhy([string]$tok, [int]$code, [string]$text) {
  # Vi sao Cloudflare khong nhan ma nay - 1 cau cho nguoi dung (khong in ma ra).
  $t = ("" + $tok).Trim()
  if ($t -match '^eyJ') { return "day la MA CHAY DUONG HAM (eyJ...), khong phai API Token - tao API Token theo 4 buoc o tren" }
  if ($t -match '^[0-9a-fA-F]{37}$') { return "day la Global API Key (37 ky tu), khong phai API Token - tao API Token theo 4 buoc o tren" }
  if ($t -match '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$') { return "day la MA SO (ID dang xxxxxxxx-xxxx-...) cua duong ham / tai khoan, khong phai API Token - tao API Token theo 4 buoc o tren" }
  if ($t -match '^[0-9a-fA-F]{32}$') { return "day la MA SO tai khoan / ten mien (32 ky tu), khong phai API Token - tao API Token theo 4 buoc o tren" }
  if (-not ($t -match '^[A-Za-z0-9_.-]+$')) { return "ma co ky tu la (dan thieu / dan nham thu khac?) - Copy lai ma o trang Cloudflare" }
  if ($code -eq 0) { return "khong goi duoc Cloudflare (mat mang / bi chan?)" }
  $msg = ""
  try {
    $j = $text | ConvertFrom-Json
    $msg = (@($j.errors | ForEach-Object { ("" + $_.code + " " + $_.message).Trim() }) -join "; ")
  } catch { $msg = "" }
  if (-not $msg) { $msg = "" + $text }
  if ($msg.Length -gt 160) { $msg = $msg.Substring(0, 160) }
  if (($code -eq 400) -or ($code -eq 401)) { return ("ma SAI hoac da bi xoa / het han - Cloudflare tra loi HTTP " + $code + ": " + $msg) }
  if ($code -eq 403) { return ("ma SAI hoac THIEU QUYEN (can du 3 quyen: Zone - Zone - Read, Zone - DNS - Edit, Account - Cloudflare Tunnel - Edit) - Cloudflare tra loi HTTP 403: " + $msg) }
  return ("Cloudflare tra loi HTTP " + $code + ": " + $msg)
}

function Test-CfToken([string]$tok, [string]$domain) {
  # Ma Cloudflare: thay ten mien khong (zone) + co quyen duong ham khong (tunnel). Khong nem loi. err = ly do (khong chua ma).
  $res = @{ zone = $false; tunnel = $false; err = "" }
  $h = @{ Authorization = ("Bearer " + ("" + $tok).Trim()) }
  $z = $null
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $z = Invoke-RestMethod -UserAgent $UA -Method Get -Uri ($CFAPI + "/zones?name=" + $domain) -Headers $h -TimeoutSec 20
  } catch {
    $we = Get-WebErr $_
    $res.err = Get-CfWhy $tok $we.code $we.text
    return $res
  }
  $zr = @($z.result)
  if (($z.success -eq $true) -and ($zr.Count -gt 0) -and $zr[0]) {
    $res.zone = $true
    $acc = "" + $zr[0].account.id
    try {
      $t = Invoke-RestMethod -UserAgent $UA -Method Get -Uri ($CFAPI + "/accounts/" + $acc + "/cfd_tunnel?per_page=1") -Headers $h -TimeoutSec 20
      if ($t.success -eq $true) { $res.tunnel = $true }
    } catch { $res.tunnel = $false }
  } else {
    $res.err = "ma nay KHONG THAY ten mien " + $domain + " (o Zone Resources chua chon dung ten mien nay, hoac thieu quyen Zone - Zone - Read)"
  }
  return $res
}

function New-SrvKey {
  # MA MAY CHU (23.11k): cbsv_ + 40 ky tu ngau nhien. Nam trong ISO may chu; may cai xong tu dang ky bang ma nay de hien o web
  # (DT dam may > May chu) cho admin dieu khien tu xa. Web chi giu DAU BAM cua ma.
  $buf = New-Object byte[] 20
  $gen = [Security.Cryptography.RandomNumberGenerator]::Create()
  try { $gen.GetBytes($buf) } finally { $gen.Dispose() }
  return ("cbsv_" + ((@($buf) | ForEach-Object { $_.ToString("x2") }) -join ""))
}
function Get-TextSha([string]$text) {
  $hasher = [Security.Cryptography.SHA256]::Create()
  try { return ((@($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($text))) | ForEach-Object { $_.ToString("x2") }) -join "") } finally { $hasher.Dispose() }
}
function Register-SrvKey([string]$url, [string]$svcKey, [string]$srvKey, [string]$memo) {
  # Bao DAU BAM cua ma may chu len web (ham pc_srv_key cua SQL v53 - chi khoa service_role goi duoc). Ma that KHONG gui di.
  #   "ok" | "nosql" (web chua chay SQL v53) | "bad" (khoa Supabase bi tu choi) | "full" (web da giu qua nhieu ma) | "" (khong goi duoc)
  # Ly do (da che khoa) nam o $script:SrvWhy.
  $script:SrvWhy = ""
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $h = @{ apikey = $svcKey; Authorization = ("Bearer " + $svcKey) }
    $body = (@{ p_hash = (Get-TextSha $srvKey); p_note = $memo } | ConvertTo-Json -Compress)
    $r = Invoke-RestMethod -UserAgent $UA -Method Post -Uri ($url.TrimEnd("/") + "/rest/v1/rpc/pc_srv_key") -Headers $h -ContentType "application/json" -Body $body -TimeoutSec 25
    if ($r -and ($r.ok -eq $true)) { return "ok" }
    if ($r -and (("" + $r.err) -eq "TOO_MANY")) { return "full" }
    $script:SrvWhy = "web tra loi la"
    return ""
  } catch {
    $we = Get-WebErr $_
    $txt = "" + $we.text
    if ($svcKey) { $txt = $txt.Replace($svcKey, "***") }
    if ($srvKey) { $txt = $txt.Replace($srvKey, "***") }
    if ($txt.Length -gt 160) { $txt = $txt.Substring(0, 160) }
    $script:SrvWhy = ("HTTP " + $we.code + " " + $txt).Trim()
    if ($we.code -eq 404) { return "nosql" }
    if (($we.code -eq 401) -or ($we.code -eq 403)) { return "bad" }
    return ""
  }
}
function Set-SrvRemote([string]$url, [string]$svcKey, [string]$srvKey, [bool]$quiet) {
  # Bat DIEU KHIEN TU XA cho ISO may chu: bao ma may chu len web, noi ro ket qua.  Tra "ok" | "nosql" | "bad" | "full" | "chua".
  # Web chua chay SQL v53 (nosql): cho nguoi dung bam Run roi Enter de kiem lai tai cho ($quiet = khong hoi).
  $state = "chua"
  $memo = "tao-iso " + $VER + " " + $env:COMPUTERNAME
  for ($sn = 1; $sn -le 6; $sn++) {
    $sr = Register-SrvKey $url $svcKey $srvKey $memo
    if ($sr -eq "ok") {
      Say "   dieu khien tu xa: DA BAT - Windows vua len la may hien o web > DT dam may > May chu (Cai dat > Dieu khien; khong cho thue)" "Green"
      return "ok"
    }
    if ($sr -eq "nosql") {
      $state = "nosql"
      Say "   (!) DIEU KHIEN TU XA chua bat duoc: web CHUA chay SQL v53 (Supabase > SQL Editor > 'CloudBlue PC v53 - bam Run' > Run)." "Yellow"
      if ($quiet) { break }
      $ansS = ("" + (Read-Host "       Bam Run xong thi Enter = kiem lai ; go B roi Enter = bo qua (ISO van tao duoc, may chi chua tu hien de dieu khien)")).Trim().ToLower()
      if ($ansS -eq "b") { break }
      continue
    }
    if ($sr -eq "bad") { Say ("   (!) dieu khien tu xa: web tu choi khoa Supabase khi bao ma may chu (" + $SrvWhy + ")") "Yellow"; return "bad" }
    if ($sr -eq "full") { Say "   (!) dieu khien tu xa: web dang giu qua nhieu ma may chu - bao ho tro don bot." "Yellow"; return "full" }
    $state = "chua"
    Say ("   (chua bao duoc ma may chu len web: " + $SrvWhy + ")") "DarkGray"
    if ($quiet -or ($sn -ge 2)) { break }
    Start-Sleep -Seconds 3
  }
  return $state
}
function Save-McConf([string]$path, $conf) {
  # Luu cau hinh may chu (khoa Supabase, ma Cloudflare, ma may chu...) ma hoa DPAPI: chi tai khoan Windows nay tren may nay mo lai duoc.
  try {
    $blob = (@{ key = "" + $conf.key; cf = "" + $conf.cf; agree = "" + $conf.agree; emu = "" + $conf.emu; srv = "" + $conf.srv } | ConvertTo-Json -Compress)
    $encM = ConvertTo-SecureString $blob -AsPlainText -Force | ConvertFrom-SecureString
    [IO.File]::WriteAllText($path, ("" + $encM), [Text.Encoding]::ASCII)
    return $true
  } catch { return $false }
}

function Get-EmuDrop([string]$p, [string]$emu = "") {
  # Tep keo tha cho ISO may chu -> ten trong bo cai: mumu-setup.exe | ld-setup.exe | tpl_a12.mumudata | tpl_a15.mumudata ; khong nhan -> why
  if (("" + $emu).Trim().ToLower() -eq "none") {
    return @{ name = ""; why = "che do khong gia lap (EMU=none) khong kem bo cai gia lap" }
  }
  $n = ("" + (Split-Path -Leaf $p)).ToLower()
  if ($n -match '\.mumudata$') {
    if ($n -match '(?<![0-9])(12|15)(?![0-9])') { return @{ name = ("tpl_a" + $Matches[1] + ".mumudata"); why = "" } }
    return @{ name = ""; why = "ten tep may mau phai co so ban Android (vi du tpl_a15.mumudata)" }
  }
  if ($n -match '\.exe$') {
    if ($n -match 'mumu') { return @{ name = "mumu-setup.exe"; why = "" } }
    if ($n -match 'ldplayer|leidian|^ld') { return @{ name = "ld-setup.exe"; why = "" } }
    return @{ name = ""; why = "khong nhan ra bo cai (ten tep phai co chu MuMu hoac LDPlayer)" }
  }
  return @{ name = ""; why = "chi nhan bo cai .exe cua MuMu / LDPlayer va tep may mau .mumudata" }
}

function Read-ConfFile([string]$path) {
  # Tep KHOA=gia tri -> bang bam (dong # la ghi chu)
  $h = @{}
  foreach ($ln in [IO.File]::ReadAllLines($path)) {
    $t = ("" + $ln).Trim()
    if ((-not $t) -or $t.StartsWith("#")) { continue }
    $i = $t.IndexOf("=")
    if ($i -lt 1) { continue }
    $h[$t.Substring(0, $i).Trim()] = $t.Substring($i + 1).Trim()
  }
  return $h
}

# ----------------------------------------------------------------------------------------------------- bat dau
try {
  Write-Host ""
  Write-Host ("  CloudBlue PC - TAO ISO CAI WINDOWS TU DONG (ban " + $VER + ")") -ForegroundColor Green
  if ($MayChu) { Write-Host "  >>> ISO MAY CHU CLOUD PHONE: cai xong Windows, may TU thanh may chu va hien tren web quan tri" -ForegroundColor Yellow }
  Write-Host "  ======================================================" -ForegroundColor Green

  $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
  if (-not $isAdmin) { Stop-Build "Can mo Windows PowerShell bang quyen Admin (chuot phai nut Start > Windows PowerShell (Admin) / Terminal (Admin))." }
  if ($PSVersionTable.PSVersion.Major -lt 5) { Stop-Build "Can Windows PowerShell 5.1 (Windows 10 / 11)." }
  if (-not [Environment]::Is64BitOperatingSystem) { Stop-Build "Can Windows 64-bit." }

  # ---------------------------------------------------------------- 1. ISO goc
  Step "1/8  File ISO Windows goc"
  if (($Iso.Count -eq 0) -and (-not $KhongHoi)) {
    Say "   Keo tha tung file ISO vao cua so nay roi bam Enter (hoac dan duong dan / LINK tai Google Drive). Xong thi bam Enter trong." "White"
    Say "   (CHI file .iso o buoc nay - driver se duoc hoi rieng cho tung ban Windows o buoc 5.)" "DarkGray"
    Say "   Muon kem CachyOS (Linux) de khach tu doi he dieu hanh: keo them file ISO CachyOS (vd cachyos-desktop-linux-260809.iso)." "DarkGray"
    while ($true) {
      $line = "" + (Read-Host ("   ISO thu " + ($Iso.Count + 1) + " (Enter trong = het)"))
      if (-not $line.Trim()) { break }
      $cand = @()
      if (Test-Link $line) { $cand = @(Resolve-Link $line) } else { $cand = @(Split-Paths $line) }
      foreach ($p in $cand) {
        if (-not (Test-There $p)) { Say ("   khong thay: " + $p) "Yellow"; continue }
        if (-not (Test-IsoPath $p)) { Say ("   day KHONG phai file .iso (driver se duoc hoi rieng o buoc 5): " + $p) "Yellow"; continue }
        $Iso += $p
      }
    }
  }
  $Iso = @($Iso | ForEach-Object { if (Test-Link $_) { Resolve-Link $_ } else { Clean-Path $_ } } | Where-Object { $_ })
  if ($Iso.Count -eq 0) { Stop-Build "Chua co file ISO nao." }
  foreach ($p in $Iso) {
    if (-not (Test-There $p)) { Stop-Build ("Khong thay: " + $p) }
    if (-not (Test-IsoPath $p)) { Stop-Build ("Day khong phai file .iso (hoac thu muc bo cai da giai nen): " + $p) }
  }

  # ---------------------------------------------------------------- thu muc THEM (driver chung, lenh chay lan dau, anh nen rieng)
  if (-not $Them) {
    foreach ($p in $Iso) {
      $par = Split-Path -Parent (Get-Item -LiteralPath $p).FullName
      if ($par -and (-not $Them)) {
        $c = Join-Path $par "cb-them"
        if (Test-Path -LiteralPath $c -PathType Container) { $Them = $c }
      }
    }
    if ($Them) { Say ("   Thu muc them (tu tim thay canh file ISO): " + $Them) "White" }
  }
  if ($Them) {
    $Them = Clean-Path $Them
    if (-not (Test-There $Them)) { Stop-Build ("Khong thay thu muc them: " + $Them) }
    if (-not (Test-Path -LiteralPath $Them -PathType Container)) { Stop-Build ("-Them phai la THU MUC (ben trong co drivers\ , firstboot.d\ , wallpaper.jpg), khong phai file: " + $Them + "   Driver dang file .exe / .zip thi script se hoi rieng cho tung ban Windows o buoc 5.") }
  }

  # ---------------------------------------------------------------- driver rieng tung ban Windows dua bang tham so -Driver "<so thu tu ISO>=<duong dan>"
  $DrvArg = @{}
  foreach ($d in $Driver) {
    if (-not (("" + $d) -match '^\s*(\d+)\s*=\s*(.+)$')) { Stop-Build ("-Driver phai co dang  <so thu tu ISO>=<duong dan>  (vi du  2=D:\drv\lan.zip): " + $d) }
    $dk = [int]$Matches[1]
    $dv = Clean-Path $Matches[2]
    if (Test-Link $dv) { $dv = Resolve-Link $dv }
    if (($dk -lt 1) -or ($dk -gt $Iso.Count)) { Stop-Build ("-Driver: khong co ISO thu " + $dk + " (chi co " + $Iso.Count + " ISO).") }
    $why = Test-DriverDrop $dv
    if ($why) { Stop-Build ("-Driver: " + $why) }
    if (-not $DrvArg.ContainsKey($dk)) { $DrvArg[$dk] = @() }
    $DrvArg[$dk] += $dv
  }

  # ---------------------------------------------------------------- thu muc lam viec
  $totalIso = 0
  foreach ($p in $Iso) { $it = Get-Item -LiteralPath $p; if (-not $it.PSIsContainer) { $totalIso += $it.Length } else { $totalIso += 6GB } }
  if (-not $Work) {
    # o cung con trong nhieu nhat; uu tien thu muc lam viec cua lan chay truoc (con giu phan da tai + ma dang ky; cay bo cai cu se duoc don di)
    $Work = Get-DefaultWork
    if (-not $Work) { Stop-Build "Khong tim thay o cung nao de lam viec - dung tham so -Work D:\cb-work" }
  }
  $Work = Clean-Path $Work
  if ($Work -match '\s') { Stop-Build ("Thu muc lam viec khong duoc co dau cach: " + $Work + "  (vi du dung -Work D:\cb-work)") }
  $outName = "\CloudBlue-PC.iso"
  if ($MayChu) {
    # ISO may chu: ten theo gia lap (khi da chon bang -GiaLap) de 2 ban MuMu / LDPlayer khong ghi de len nhau
    $outName = "\CloudBlue-MayChu.iso"
    $glName = ("" + $GiaLap).Trim().ToLower()
    if ($glName -eq "ld") { $outName = "\CloudBlue-MayChu-LD.iso" }
    elseif ($glName -eq "mumu") { $outName = "\CloudBlue-MayChu-MuMu.iso" }
    elseif ($glName -eq "none") { $outName = "\CloudBlue-MayChu-MayThat.iso" }
  }
  if (-not $Out) { $Out = Join-Path (Split-Path -Qualifier $Work) $outName }
  $Out = Clean-Path $Out
  if ($Out -match '\s') { Stop-Build ("Duong dan ISO moi khong duoc co dau cach: " + $Out) }
  # File ISO cu dang bi chuong trinh khac giu (thuong la MAY AO dang gan file do) -> khong ghi de duoc: bao NGAY tu dau va ghi ra ten khac, khoi lam xong het moi loi.
  $o2 = Get-FreeOut $Out
  if (-not $o2) { Stop-Build ("File ISO cu dang bi chuong trinh khac giu (may ao dang gan file nay?): " + $Out + "  -> tat may ao / thao file ISO khoi may ao roi chay lai, hoac dung -Out <duong dan khac>.") }
  if ($o2 -ne $Out) {
    Note ("File ISO cu dang bi chuong trinh khac giu (may ao dang gan file nay?): " + $Out + "  -> lan nay ghi ISO moi ra " + $o2 + " . Nho gan DUNG file moi nay vao may ao.")
    $Out = $o2
  }
  New-Item -ItemType Directory -Force $Work | Out-Null
  $wdrive = (Split-Path -Qualifier $Work).TrimEnd(":")
  Say ("   Thu muc lam viec: " + $Work + "   ISO moi: " + $Out) "DarkGray"
  $IsoRoot = Join-Path $Work "iso"
  $Tool = Join-Path $Work "tool"
  $PyDir = Join-Path $Work "py"
  $Dl = Join-Path $Work "dl"
  $MountDir = Join-Path $Work "mnt"
  foreach ($d in @($Dl)) { New-Item -ItemType Directory -Force $d | Out-Null }

  # don dep lan chay truoc bi do
  if (Test-Path $MountDir) {
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & dism.exe /English /Unmount-Image "/MountDir:$MountDir" /Discard 2>$null | Out-Null
    & dism.exe /English /Cleanup-Wim 2>$null | Out-Null
    $ErrorActionPreference = $old
    Remove-Item -Recurse -Force $MountDir -ErrorAction SilentlyContinue
  }
  # ma dang ky cua lan chay truoc (de bam Enter la dung lai): ban ma hoa DPAPI trong thu muc dl (chi tai khoan Windows nay giai duoc),
  # hoac file enroll.key cua cay bo cai lan truoc con de lai. Doc TRUOC khi don.
  $KeyFile = Join-Path $Dl "ma-dang-ky.dpapi"
  $OldKey = ""
  if (Test-Path -LiteralPath $KeyFile) {
    try {
      $sec0 = ConvertTo-SecureString (("" + (Get-Content -LiteralPath $KeyFile -TotalCount 1)).Trim())
      $OldKey = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec0))
    } catch { $OldKey = "" }
  }
  if (-not (("" + $OldKey) -match '^cbpc_[0-9a-f]{40}$')) {
    $OldKey = ""
    $kf = Join-Path $IsoRoot "cb\enroll.key"
    if (Test-Path -LiteralPath $kf) {
      try {
        $kline = ("" + (Get-Content -LiteralPath $kf -TotalCount 1)).Trim()
        if ($kline -match '^cbpc_[0-9a-f]{40}$') { $OldKey = $kline }
      } catch { $OldKey = "" }
    }
  }
  foreach ($d in @($IsoRoot, $Tool, $PyDir)) { if (Test-Path $d) { Remove-Item -Recurse -Force $d } }
  # cho trong: tinh SAU khi da don cay bo cai cua lan chay truoc
  $free = (Get-PSDrive $wdrive).Free
  $need = [int64]($totalIso * 2.2 + 3GB)
  Say ("   O " + $wdrive + ": con trong " + [math]::Round($free / 1GB, 1) + " GB - can khoang " + [math]::Round($need / 1GB, 1) + " GB") "DarkGray"
  if ($free -lt $need) { Stop-Build ("O " + $wdrive + ": khong du cho trong. Don bot hoac dung -Work <o khac>:\cb-work") }

  # ---------------------------------------------------------------- 2. phan mem CloudBlue
  Step "2/8  Tai phan mem CloudBlue PC"
  if ($Nguon) {
    $Nguon = Clean-Path $Nguon
    foreach ($f in $TOOLFILES) {
      $src = Join-Path $Nguon ($f -replace "/", "\")
      if (-not (Test-Path $src)) { Stop-Build ("Thu muc nguon thieu file " + $f) }
      $dst = Join-Path $Tool ($f -replace "/", "\")
      New-Item -ItemType Directory -Force (Split-Path -Parent $dst) | Out-Null
      Copy-Item -Force $src $dst
    }
    Say ("   lay tu thu muc " + $Nguon) "DarkGray"
  } else {
    $base = $REPO + "/" + $Nhanh + "/winpc"
    $man = Join-Path $Dl "manifest.json"
    if (-not (Get-File ($base + "/manifest.json?t=" + (Get-Random)) $man)) { Stop-Build "Khong tai duoc manifest.json tu GitHub (kiem tra mang)." }
    $mj = Get-Content -Raw -Encoding UTF8 $man | ConvertFrom-Json
    foreach ($f in $TOOLFILES) {
      $dst = Join-Path $Tool ($f -replace "/", "\")
      if (-not (Get-File ($base + "/" + $f + "?t=" + (Get-Random)) $dst)) { Stop-Build ("Khong tai duoc " + $f) }
      $want = $mj.sha256.$f
      if (-not $want) { Stop-Build ("manifest.json khong co ma kiem cua " + $f) }
      if ((Get-Sha $dst) -ne $want) { Stop-Build ("File " + $f + " tai ve khong khop ma kiem (GitHub chua cap nhat xong?) - cho 5 phut roi chay lai lenh.") }
    }
    Say ("   " + $TOOLFILES.Count + " file, ban " + $mj.ver + ", khop ma kiem") "DarkGray"
  }

  # ---------------------------------------------------------------- 3. Python nhung + chung chi
  Step "3/8  Tai Python nhung 3.12 (python.org) + bo chung chi"
  $zip = Join-Path $Dl "python-embed.zip"
  if (-not (Test-Path $zip) -or ((Get-Item $zip).Length -lt 5MB)) {
    if (-not (Get-File $PYURL $zip)) { Stop-Build "Khong tai duoc Python tu python.org (kiem tra mang)." }
  }
  Expand-Archive -Force -Path $zip -DestinationPath $PyDir
  $PyExe = Join-Path $PyDir "python.exe"
  if (-not (Test-Path $PyExe)) { Stop-Build "Giai nen Python loi (thieu python.exe) - xoa thu muc lam viec roi chay lai." }
  $sig = Get-AuthenticodeSignature $PyExe
  if ($sig.Status -ne "Valid" -or -not ($sig.SignerCertificate.Subject -match "Python Software Foundation")) {
    Remove-Item -Force $zip -ErrorAction SilentlyContinue
    Stop-Build ("python.exe tai ve khong co chu ky hop le cua Python Software Foundation (trang thai: " + $sig.Status + ").")
  }
  Say "   python.exe: chu ky Python Software Foundation hop le" "DarkGray"
  $ca = Join-Path $Tool "os\cacert.pem"
  if ((Get-File "https://curl.se/ca/cacert.pem" $ca) -and ((Get-Item $ca).Length -gt 100KB) -and (Select-String -Path $ca -Pattern "BEGIN CERTIFICATE" -Quiet)) {
    Say "   bo chung chi goc (curl.se): co" "DarkGray"
  } else {
    Remove-Item -Force $ca -ErrorAction SilentlyContinue
    Note "Khong tai duoc bo chung chi (cacert.pem) - agent se dung chung chi cua Windows."
  }

  # ---------------------------------------------------------------- 4. dia chi may chu + ma dang ky
  Step "4/8  Dia chi he thong + MA DANG KY"
  $cfgjs = Join-Path $Dl "config.js"
  if (-not (Get-File ($REPO + "/" + $Nhanh + "/blueroblox-site/config.js?t=" + (Get-Random)) $cfgjs)) { Stop-Build "Khong tai duoc config.js cua web tu GitHub." }
  $cj = Get-Content -Raw -Encoding UTF8 $cfgjs
  $SbUrl = ""; $SbKey = ""
  if ($cj -match 'supabaseUrl\s*:\s*"([^"]+)"') { $SbUrl = $Matches[1] }
  if ($cj -match 'supabaseAnonKey\s*:\s*"([^"]+)"') { $SbKey = $Matches[1] }
  if (-not ($SbUrl -match '^https://[a-z0-9]+\.supabase\.co/?$') -or -not $SbKey) { Stop-Build "Khong doc duoc dia chi Supabase trong config.js." }
  Say ("   may chu: " + $SbUrl) "DarkGray"
  $KeyFrom = "tham so"
  if ($MayChu) { $MaDangKy = ""; $KhachAdmin = $true }              # may chu: khong vao danh sach may PC cho thue; tai khoan giu quyen Admin
  if ((-not $MaDangKy) -and (-not $MayChu)) {
    $KeyFrom = ""
    if (-not $KhongHoi) {
      $q = "   MA DANG KY (Enter trong = may cai xong se KHONG tu len web)"
      if ($OldKey) {
        Say "   May nay con giu MA DANG KY cua lan chay truoc: bam Enter de DUNG LAI ma do." "White"
        Say "   (Neu sau lan do ban da bam 'Tao ma dang ky' lan nua tren web thi ma cu HET hieu luc - khi do dan ma moi vao day.)" "DarkGray"
        $q = "   MA DANG KY moi (Enter trong = dung lai ma lan truoc)"
      } else {
        Say "   Vao web > Bang quan tri > May PC > 'Tao ma dang ky' > Copy, roi dan vao day (chuot phai = dan). Ma KHONG hien khi dan." "White"
      }
      $sec = Read-Host $q -AsSecureString
      $MaDangKy = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
      if (("" + $MaDangKy).Trim()) { $KeyFrom = "moi nhap" }
    }
    if ((-not ("" + $MaDangKy).Trim()) -and $OldKey) { $MaDangKy = $OldKey; $KeyFrom = "dung lai cua lan chay truoc" }
  }
  $MaDangKy = ("" + $MaDangKy).Trim()
  if ($MaDangKy -and -not ($MaDangKy -match '^cbpc_[0-9a-f]{40}$')) { Stop-Build "Ma dang ky sai dang (phai la cbpc_ + 40 ky tu). Copy lai tu trang quan tri." }
  # hoi may chu: ma nay con hieu luc khong? (tren web bam 'Tao ma dang ky' lan nua la ma cu het dung - ISO tao bang ma cu thi may cai xong khong len web)
  $KeyState = ""
  if ($MaDangKy -and (-not $KhongKiemMa)) {
    $kTries = 0
    while ($true) {
      $KeyState = Test-EnrollKey $SbUrl $SbKey $MaDangKy
      if ($KeyState -eq "ok") { Say "   ma dang ky: may chu xac nhan CON HIEU LUC" "Green"; break }
      if ($KeyState -eq "") { Say "   (chua hoi duoc may chu ve ma dang ky - bo qua buoc kiem)" "DarkGray"; break }
      $kWhy = "Ma dang ky nay KHONG con hieu luc (tren web da bam 'Tao ma dang ky' lan nua sau khi lay ma nay)."
      if ($KeyState -eq "nokey") { $kWhy = "Tren web dang TAT ma dang ky (chua co ma nao dang mo)." }
      Write-Host ""
      Say ("   !! " + $kWhy) "Red"
      Say "      ISO tao bang ma nay thi may cai xong se KHONG hien len web." "Red"
      $kTries++
      if ($KhongHoi -or ($kTries -ge 3)) { Stop-Build ($kWhy + " Vao web > Bang quan tri > May PC > 'Tao ma dang ky' > Copy, roi chay lai lenh va dan ma moi.") }
      Say "      Vao web > Bang quan tri > May PC > 'Tao ma dang ky' > Copy, roi dan ma MOI vao day (chuot phai = dan). Ma KHONG hien khi dan." "White"
      $sec2 = Read-Host "   MA DANG KY moi" -AsSecureString
      $MaDangKy = ("" + [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec2))).Trim()
      if (-not ($MaDangKy -match '^cbpc_[0-9a-f]{40}$')) { Stop-Build "Ma dang ky sai dang (phai la cbpc_ + 40 ky tu). Copy lai tu trang quan tri." }
      $KeyFrom = "moi nhap"
    }
  }
  if ($MaDangKy) {
    Say ("   ma dang ky: da nhan - " + $KeyFrom + " (khong in ra)") "DarkGray"
    try {
      $enc = ConvertTo-SecureString $MaDangKy -AsPlainText -Force | ConvertFrom-SecureString
      [IO.File]::WriteAllText($KeyFile, ("" + $enc), [Text.Encoding]::ASCII)
    } catch { Say "   (khong luu duoc ma cho lan sau - khong sao)" "DarkGray" }
  } elseif (-not $MayChu) { Note "Khong co ma dang ky: may cai tu ISO nay se khong tu hien len web." }

  # ---------------------------------------------------------------- 4b. cau hinh may chu Cloud Phone (23.11g)
  $Mc = @{ key = ""; cf = ""; agree = ""; emu = ""; tunnel = $false; from = ""; srv = "" }
  $SrvState = "khong"
  $McFiles = @()
  if ($MayChu) {
    Step "4b/8  CAU HINH MAY CHU CLOUD PHONE (khoa bi mat: chi nhap vao cua so nay - KHONG gui ai)"
    if (-not $TenMien) { $TenMien = "cloudblue.vn" }
    $TenMien = $TenMien.Trim().ToLower()
    Say ("   ten mien: " + $TenMien + "   (may chu so N dung phoneN." + $TenMien + " + streamN." + $TenMien + ")") "DarkGray"
    $McSave = Join-Path $Dl "may-chu.dpapi"
    if ($MayChuConf) {
      $MayChuConf = Clean-Path $MayChuConf
      if (-not (Test-There $MayChuConf)) { Stop-Build ("Khong thay tep -MayChuConf: " + $MayChuConf) }
      $cf0 = Read-ConfFile $MayChuConf
      $Mc.key = "" + $cf0["SUPABASE_SERVICE_KEY"]; $Mc.cf = "" + $cf0["CF_API_TOKEN"]; $Mc.agree = "" + $cf0["LE_AGREE"]; $Mc.emu = ("" + $cf0["EMU"]).ToLower()
      $Mc.srv = "" + $cf0["SRV_KEY"]
      if ($cf0["DOMAIN"]) { $TenMien = ("" + $cf0["DOMAIN"]).Trim().ToLower() }
      $Mc.from = "tep -MayChuConf"
    } else {
      $oldMc = $null
      if (Test-Path -LiteralPath $McSave) {
        try {
          $secM = ConvertTo-SecureString (("" + (Get-Content -LiteralPath $McSave -TotalCount 1)).Trim())
          $oldMc = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secM)) | ConvertFrom-Json
        } catch { $oldMc = $null }
      }
      $reuse = $false
      if ($oldMc -and (("" + $oldMc.key).Length -ge 30)) {
        $reuse = $true
        if (-not $KhongHoi) {
          $oldHas = "khoa Supabase"
          if (("" + $oldMc.cf).Length -ge 20) { $oldHas += " + ma Cloudflare" } else { $oldHas += " (CHUA co ma Cloudflare - se hoi tiep)" }
          Say ("   May nay con giu CAU HINH MAY CHU cua lan chay truoc: " + $oldHas + " - da ma hoa.") "White"
          $ansM = ("" + (Read-Host "   Enter = DUNG LAI ; go M roi Enter = nhap moi")).Trim().ToLower()
          if ($ansM -eq "m") { $reuse = $false }
        }
      }
      if ($reuse) {
        $Mc.key = "" + $oldMc.key; $Mc.cf = "" + $oldMc.cf; $Mc.agree = "" + $oldMc.agree; $Mc.emu = "" + $oldMc.emu; $Mc.srv = "" + $oldMc.srv
        $Mc.from = "dung lai cua lan chay truoc"
      } elseif (-not $KhongHoi) {
        Say "   KHOA SUPABASE service_role: Supabase > Project Settings > API Keys > service_role / secret > Reveal > Copy, roi dan vao day." "White"
        Say "   (chuot phai = dan; khoa KHONG hien khi dan. Enter trong = bo qua: cai xong phai dan khoa trong bang CloudBlue tren may chu)" "DarkGray"
        for ($kt = 1; $kt -le 3; $kt++) {
          $kIn = Read-Secret "   Khoa Supabase service_role"
          if (-not $kIn) { break }
          $kWhy = Test-SbKeyShape $kIn
          if (-not $kWhy) {
            $kSt = Test-SbService $SbUrl $kIn
            if ($kSt -eq "bad") { $kWhy = "may chu Supabase TU CHOI khoa nay (khoa cu / sai du an)"; if ($SbWhy) { $kWhy += " - may chu tra loi: " + $SbWhy } }
            elseif ($kSt -eq "ok") { Say "   khoa Supabase: may chu xac nhan DUNG DUOC" "Green" }
            else { Say "   (chua hoi duoc may chu ve khoa - van dung khoa nay)" "DarkGray" }
          }
          if (-not $kWhy) { $Mc.key = $kIn; break }
          Say ("   !! " + $kWhy) "Red"
          if ($kt -ge 3) { Stop-Build ("Khoa Supabase khong dung duoc: " + $kWhy) }
        }
        $Mc.from = "moi nhap"
        if ($Mc.key) { [void](Save-McConf $McSave $Mc) }       # luu ngay: lo dung o cau hoi sau thi chay lai khong phai dan lai khoa
      }
      # ma may chu (dieu khien tu xa) giu cung cau hinh: chay lai dung lai dung ma do -> ISO cu / may da cai van dung duoc
      if ($Mc.key -and (-not ($Mc.srv -match '^cbsv_[0-9a-f]{40}$'))) { $Mc.srv = New-SrvKey; [void](Save-McConf $McSave $Mc) }
      # Ma Cloudflare: hoi khi chua co (ke ca khi dung lai cau hinh cu ma lan truoc chua nhap duoc ma)
      if ((-not $Mc.cf) -and (-not $KhongHoi)) {
        Say "   MA CLOUDFLARE (API Token) de may chu TU tao duong ham phoneN + streamN va chung chi duong thang web. CACH TAO:" "White"
        Say "     1. Mo  https://dash.cloudflare.com/profile/api-tokens  >  Create Token  (Token name: cloudblue-may-chu)" "Gray"
        Say "     2. Policies > Start from scratch > 'Start with an Account policy':  de nguyen Include - All accounts;" "Gray"
        Say "        o 'Search for permission groups' go  Tunnel  >  tick  Cloudflare Tunnel  >  muc Edit (hoac Write)" "Gray"
        Say ("     3. '+ Add new policy' > 'Start with a Zone policy':  Include - " + $TenMien + ";  go DNS > tick DNS > Edit ;  go Zone > tick Zone > Read") "Gray"
        Say "        (giao dien cu: Custom token > Permissions 3 dong:  Account - Cloudflare Tunnel - Edit | Zone - DNS - Edit | Zone - Zone - Read)" "DarkGray"
        Say "     4. Token expiration: No expiration  >  Continue to summary  >  Create Token  >  Copy  (ma chi hien 1 lan)" "Gray"
        Say "     KHONG dung: Global API Key, ma chay duong ham (eyJ...), ma so (ID), ma chi co quyen DNS." "DarkGray"
        Say "   (chuot phai = dan; ma KHONG hien khi dan. Enter trong = bo qua: cai xong phai noi Cloudflare bang tay trong bang CloudBlue nhu truoc gio)" "DarkGray"
        for ($ctn = 1; $ctn -le 6; $ctn++) {
          $cIn = Read-Secret "   Ma Cloudflare"
          if (-not $cIn) { break }
          $ct = Test-CfToken $cIn $TenMien
          if ($ct.zone -and $ct.tunnel) {
            $Mc.cf = $cIn; $Mc.tunnel = $true
            Say "   ma Cloudflare: DUNG DUOC (ten mien + duong ham)" "Green"
            break
          }
          if ($ct.zone) {
            Say "   !! Ma nay thay ten mien nhung KHONG co quyen  Account - Cloudflare Tunnel - Edit  -> may chu se khong tu tao duong ham duoc." "Yellow"
            $ansT = ("" + (Read-Host "      Enter = dan ma KHAC (da them quyen do) ; go D roi Enter = van DUNG ma nay (tu noi Cloudflare bang tay; ma chi dung cho duong thang web)")).Trim().ToLower()
            if ($ansT -eq "d") { $Mc.cf = $cIn; $Mc.tunnel = $false; break }
            continue
          }
          Say ("   !! Ma Cloudflare chua dung duoc: " + $ct.err) "Red"
          Say "      Dan lai ma dung (hoac Enter trong = bo qua ma Cloudflare)." "Yellow"
        }
        if ($Mc.cf) {
          Say "   Chung chi HTTPS mien phi (duong thang web) do Let's Encrypt cap. Dieu khoan: https://letsencrypt.org/repository/" "White"
          $aIn = ("" + (Read-Host "   Go  dong y  roi Enter neu ban dong y (Enter trong = bo qua duong thang web)")).Trim().ToLower()
          if (@("dong y", "dongy") -contains $aIn) { $Mc.agree = "1" } else { $Mc.agree = "" }
          if ($Mc.key) { [void](Save-McConf $McSave $Mc) }
        } else {
          Note "Chua co ma Cloudflare: may chu cai xong se CHO ban noi Cloudflare bang tay (nut 3 trong bang CloudBlue). Muon tu dong: chay lai lenh nay va dan ma."
        }
      }
    }
    if ($Mc.cf -and (-not $Mc.tunnel) -and ($Mc.from -ne "moi nhap")) { $ct2 = Test-CfToken $Mc.cf $TenMien; $Mc.tunnel = [bool]$ct2.tunnel }
    # 23.11k - DIEU KHIEN TU XA: ISO kem MA MAY CHU; bao dau bam cua ma len web de may cai xong tu hien o DT dam may > May chu
    if (-not $Mc.key) { $Mc.srv = "" }
    elseif (-not ($Mc.srv -match '^cbsv_[0-9a-f]{40}$')) { $Mc.srv = New-SrvKey }
    if ($Mc.srv) {
      $SrvState = "chua"
      if ($KhongKiemMa) { Say "   dieu khien tu xa: ISO co kem ma may chu - CHUA bao len web (-KhongKiemMa)" "DarkGray" }
      else { $SrvState = Set-SrvRemote $SbUrl $Mc.key $Mc.srv ([bool]$KhongHoi) }
      if ($SrvState -eq "nosql") { Note "Dieu khien tu xa CHUA bat: web chua chay SQL v53. Chay SQL do roi CHAY LAI lenh nay (Enter = dung lai cau hinh) - may da cai tu ISO nay se tu hien, khong phai cai lai." }
      elseif ($SrvState -ne "ok") { Note "Dieu khien tu xa: chua bao duoc ma may chu len web. Chay lai lenh nay khi mang on - may da cai tu ISO nay se tu hien, khong phai cai lai." }
    } else { Note "ISO may chu KHONG co dieu khien tu xa (can khoa Supabase de bao ma may chu len web)." }
    if ($GiaLap) { $Mc.emu = $GiaLap.Trim().ToLower() }
    if ((-not $Mc.emu) -and (-not $KhongHoi)) {
      Say "   GIA LAP cua may chu:  1 = MuMu (Android 12 + 15 - de xuat)   2 = LDPlayer 9 (Android 9)   3 = Khong gia lap (chi may that)" "White"
      $eIn = ("" + (Read-Host "   Go so roi Enter (Enter trong = 1)")).Trim()
      if ($eIn -eq "2") { $Mc.emu = "ld" } elseif ($eIn -eq "3") { $Mc.emu = "none" } else { $Mc.emu = "mumu" }
    }
    if (($Mc.emu -ne "ld") -and ($Mc.emu -ne "none")) { $Mc.emu = "mumu" }
    if ($Mc.emu -eq "none") {
      Say "   Che do CHI MAY THAT (EMU=none): khong kem bo cai gia lap vao ISO." "Green"
    } else {
      $bcList = @($BoCai | ForEach-Object { if (Test-Link $_) { Resolve-Link $_ } else { Clean-Path $_ } } | Where-Object { $_ })
      if (-not $KhongHoi) {
        Say "   BO CAI GIA LAP kem vao ISO (may chu tu chay bo cai nay): keo tha file .exe tai tu mumuplayer.com / ldplayer.net vao cua so roi Enter (hoac dan LINK tai)." "White"
        Say "   Them duoc tep may mau MuMu (tpl_a12.mumudata / tpl_a15.mumudata - xuat tu may chu dang chay). Enter trong = het / khong kem." "DarkGray"
        while ($true) {
          $lineB = "" + (Read-Host ("   Tep thu " + ($bcList.Count + 1) + " (Enter trong = het)"))
          if (-not $lineB.Trim()) { break }
          $bcand = @()
          if (Test-Link $lineB) { $bcand = @(Resolve-Link $lineB) } else { $bcand = @(Split-Paths $lineB) }
          foreach ($bp in $bcand) { if ($bcList -notcontains $bp) { $bcList += $bp } }
        }
      }
      foreach ($bp in $bcList) {
        if (-not (Test-There $bp)) { Stop-Build ("Khong thay tep: " + $bp) }
        $gd = Get-EmuDrop $bp $Mc.emu
        if ($gd.why) { Stop-Build ("Tep kem cho may chu - " + $gd.why + ": " + $bp) }
        $McFiles = @($McFiles | Where-Object { $_.name -ne $gd.name })
        $McFiles += @{ src = $bp; name = $gd.name }
        Say ("      + " + $gd.name + "  <-  " + (Split-Path -Leaf $bp) + "  (" + [math]::Round((Get-Item -LiteralPath $bp).Length / 1MB) + " MB)") "DarkGray"
      }
      $haveSetup = @($McFiles | Where-Object { $_.name -eq ($Mc.emu + "-setup.exe") }).Count
      if (-not $haveSetup) { Note ("ISO may chu KHONG kem bo cai " + $Mc.emu + ": cai xong Windows, may chu se CHO ban cai gia lap bang tay roi tu lam tiep.") }
    }
    if (-not $Mc.key) { Note "ISO may chu KHONG kem khoa Supabase: cai xong phai dan khoa trong bang CloudBlue tren may chu (nut 2)." }
    if (-not $Mc.cf) { Note "ISO may chu KHONG kem ma Cloudflare: cai xong phai tao + noi duong ham Cloudflare bang tay (nut 3 trong bang CloudBlue)." }
  }

  # ---------------------------------------------------------------- 5. mo ISO goc, doc cac ban Windows
  Step "5/8  Doc cac ban Windows trong ISO goc"
  $src = @()
  $LinuxSrc = $null
  foreach ($p in $Iso) {
    $it = Get-Item -LiteralPath $p
    if ($it.PSIsContainer) { $root = $it.FullName.TrimEnd("\") + "\" }
    else {
      $m = Mount-DiskImage -ImagePath $it.FullName -PassThru
      [void]$Mounted.Add($it.FullName)
      Start-Sleep -Milliseconds 800
      $vol = $m | Get-Volume
      if (-not $vol -or -not $vol.DriveLetter) { Start-Sleep 2; $vol = Get-DiskImage -ImagePath $it.FullName | Get-Volume }
      if (-not $vol -or -not $vol.DriveLetter) { Stop-Build ("Khong mo duoc ISO: " + $p) }
      $root = "" + $vol.DriveLetter + ":\"
    }
    # 22.11c - ISO CachyOS (Linux): \arch\boot\x86_64\vmlinuz-linux-cachyos* + \arch\x86_64\airootfs.sfs -> chep nguyen file ISO vao cb\linux\cachyos.iso
    $kdir = Join-Path $root "arch\boot\x86_64"
    $kern = @()
    if (Test-Path -LiteralPath $kdir) { $kern = @(Get-ChildItem -LiteralPath $kdir -File -Filter "vmlinuz-linux*" -ErrorAction SilentlyContinue) }
    if ($kern.Count -gt 0) {
      $cachy = (@($kern | Where-Object { $_.Name -like "vmlinuz-linux-cachyos*" }).Count -gt 0)
      $sfs = ((Test-Path (Join-Path $root "arch\x86_64\airootfs.sfs")) -or (Test-Path (Join-Path $root "arch\x86_64\airootfs.erofs")))
      if ((-not $cachy) -or (-not $sfs)) { Stop-Build ("ISO Linux nay khong phai ISO CachyOS (can arch\boot\x86_64\vmlinuz-linux-cachyos* + arch\x86_64\airootfs.sfs): " + $p) }
      if ($it.PSIsContainer) { Stop-Build ("CachyOS phai la FILE .iso (khong dung thu muc da giai nen): " + $p) }
      if ($LinuxSrc) { Stop-Build ("Chi kem duoc 1 ISO CachyOS - da co: " + $LinuxSrc.Path) }
      $lver = ""
      if ((Split-Path -Leaf $p) -match '(\d{6})') { $lver = $Matches[1] }
      $LinuxSrc = [pscustomobject]@{ Path = $it.FullName; Bytes = $it.Length; Kernel = ((@($kern | ForEach-Object { $_.Name })) -join ", "); Ver = $lver }
      Say ("   " + (Split-Path -Leaf $p) + ":  ISO CachyOS (Linux) - nhan " + $LinuxSrc.Kernel + " - " + [math]::Round($it.Length / 1GB, 2) + " GB") "White"
      Say "      -> doi sang CachyOS tu web (cai lai tu xa: may UEFI, TAT Secure Boot, co Internet). Cai tu USB van luon la Windows." "DarkGray"
      continue
    }
    # bo cai chuan: \sources\install.wim|esd   ;   ISO 2 kien truc (x86 + x64): \x64\sources\install.wim|esd
    $img = $null
    $std = $false
    foreach ($sub in @("sources", "x64\sources")) {
      foreach ($n in @("install.wim", "install.esd")) {
        $c = Join-Path $root ($sub + "\" + $n)
        if ((-not $img) -and (Test-Path $c)) { $img = $c; $std = ($sub -eq "sources") }
      }
    }
    if (-not $img) {
      Say ("   Noi dung " + $root + ":") "Yellow"
      Get-ChildItem $root | Select-Object -First 25 | ForEach-Object { Say ("      " + $_.Name) "Yellow" }
      $sdir = Join-Path $root "sources"
      if (Test-Path $sdir) {
        Get-ChildItem $sdir -File | Sort-Object Length -Descending | Select-Object -First 6 | ForEach-Object { Say ("      sources\" + $_.Name + "   " + [math]::Round($_.Length / 1MB) + " MB") "Yellow" }
        if (Test-Path (Join-Path $sdir "install.swm")) { Stop-Build ("ISO nay dung anh Windows bi cat nho (install.swm) - ban nay chua ho tro: " + $p) }
      }
      Stop-Build ("ISO nay khong phai bo cai Windows chuan (khong thay sources\install.wim / install.esd): " + $p)
    }
    if ($std) { $std = ((Test-Path (Join-Path $root "sources\boot.wim")) -and (Test-Path (Join-Path $root "boot\boot.sdi")) -and (Test-Path (Join-Path $root "efi\microsoft\boot\efisys.bin"))) }
    $list = @(Get-ImageList $img)
    if ($list.Count -eq 0) { Stop-Build ("Khong doc duoc danh sach ban trong " + $img) }
    $x64 = @($list | Where-Object { $_.Arch -eq 9 })
    if ($x64.Count -eq 0) { Stop-Build ("Chi ho tro Windows 64-bit (x64) - ISO nay khong co ban x64 nao: " + $p) }
    $pick = $x64 | Where-Object { $_.Edition -eq "Professional" } | Select-Object -First 1
    if (-not $pick) { $pick = $x64 | Select-Object -First 1 }
    $bytes = (Get-Item $img).Length
    Say ("   " + (Split-Path -Leaf $p) + ":") "White"
    foreach ($x in $list) {
      $mk = ""
      if ($x.Arch -ne 9) { $mk = "   (32-bit - khong dung)" } elseif ($x.Index -eq $pick.Index) { $mk = "   <-- mac dinh" }
      Say ("      ban so " + $x.Index + ": " + $x.Name + "  (" + $x.Edition + ", " + $x.Version + ")" + $mk) "DarkGray"
    }
    if (($x64.Count -gt 1) -and (-not $KhongHoi)) {
      $ans = ("" + (Read-Host ("   Dung ban so nao? (Enter = " + $pick.Index + ")"))).Trim()
      if ($ans) {
        $sel = $x64 | Where-Object { ("" + $_.Index) -eq $ans } | Select-Object -First 1
        if (-not $sel) { Stop-Build ("ISO nay khong co ban x64 so '" + $ans + "'.") }
        $pick = $sel
      }
    }
    if (-not $std) { Say "      (ISO nay khong co du bo khoi dong chuan o goc - chi lay ban Windows, khong dung lam moi truong cai dat)" "DarkGray" }
    # driver RIENG cho ban Windows nay: tu tham so -Driver, va / hoac nguoi dung keo tha vao cua so
    $isoNo = $src.Count + 1
    $osTag = Get-OsTag $pick.Version
    $drops = @()
    if ($DrvArg.ContainsKey($isoNo)) { $drops += $DrvArg[$isoNo] }
    if (-not $KhongHoi) {
      Say ("   DRIVER rieng cho ban WINDOWS " + $osTag + " nay (" + (Split-Path -Leaf $p) + ") - vi du card mang, VGA:") "White"
      Say "      keo tha FILE driver (.exe .zip) hoac THU MUC driver vao cua so nay roi Enter (hoac dan LINK tai); con cai nua thi keo tiep." "White"
      Say "      Ban nay khong can driver rieng / da keo het thi bam Enter trong." "White"
      while ($true) {
        $line = "" + (Read-Host ("   Driver thu " + ($drops.Count + 1) + " cho ban " + $osTag + " (Enter trong = het)"))
        if (-not $line.Trim()) { break }
        $dcand = @()
        if (Test-Link $line) { $dcand = @(Resolve-Link $line) } else { $dcand = @(Split-Paths $line) }
        foreach ($dp in $dcand) {
          $why = Test-DriverDrop $dp
          if ($why) { Say ("      KHONG nhan: " + $why) "Yellow"; continue }
          if ($drops -contains $dp) { continue }
          $drops += $dp
          Say ("      + " + (Get-DropText $dp)) "DarkGray"
        }
      }
    }
    if ($drops.Count -gt 0) { Say ("      driver rieng cho ban " + $osTag + ": " + $drops.Count + " muc") "DarkGray" }
    # ISO tuy bien hay kem file rieng cua nguoi lam: ghi lai de in vao khung TOM TAT (bo cai CloudBlue KHONG dung cac file nay)
    $extra = @()
    foreach ($n in @("autounattend.xml", "sources\pid.txt", "sources\ei.cfg")) { if (Test-Path (Join-Path $root $n)) { $extra += $n } }
    $oemDir = Join-Path $root 'sources\$OEM$'
    if (Test-Path -LiteralPath $oemDir) {
      $oemFiles = @(Get-ChildItem -LiteralPath $oemDir -Recurse -File)
      $extra += ('$OEM$ (' + $oemFiles.Count + ' file: ' + ((@($oemFiles | Select-Object -First 8 | ForEach-Object { $_.Name })) -join ', ') + ')')
    }
    $src += [pscustomobject]@{ Root = $root; Image = $img; Pick = $pick; Bytes = $bytes; Path = $p; Std = $std; Extra = ($extra -join ' ; '); Drops = $drops; Tag = $osTag }
  }
  if ($src.Count -eq 0) { Stop-Build "Can it nhat 1 ISO WINDOWS (ISO CachyOS chi la ban kem them - cai tu USB luon la Windows)." }
  $stdSrc = @($src | Where-Object { $_.Std })
  if ($stdSrc.Count -eq 0) { Stop-Build "Khong ISO nao co du bo khoi dong chuan o goc (sources\boot.wim + boot\boot.sdi + efi\microsoft\boot\efisys.bin). ISO 2 kien truc (x86 + x64) chi dung duoc lam ban Windows phu - can them 1 ISO Windows 64-bit chuan." }
  $baseSrc = $stdSrc | Sort-Object { try { [version]$_.Pick.Version } catch { [version]"0.0" } } -Descending | Select-Object -First 1
  Say ("   Bo cai goc (moi truong cai dat): " + (Split-Path -Leaf $baseSrc.Path) + "  [" + $baseSrc.Pick.Version + "]") "DarkGray"

  # ---------------------------------------------------------------- 6. dung cay ISO
  Step "6/8  Chep bo cai goc + ghep phan mem CloudBlue (vai phut)"
  $rc = Run-Exe "robocopy.exe" @(($baseSrc.Root.TrimEnd("\") + "\."), $IsoRoot, "/E", "/R:1", "/W:1", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
  if ($rc -ge 8) { Stop-Build ("Chep ISO goc loi (robocopy ma " + $rc + ").") }
  $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
  & attrib.exe -R (Join-Path $IsoRoot "*") /S /D 2>$null | Out-Null
  $ErrorActionPreference = $old
  $wpSrc = ""
  if ($Them) {
    $nThem = 0
    foreach ($pair in @(@("drivers", "cb\drivers"), @("firstboot.d", "cb\os\firstboot.d"))) {
      $from = Join-Path $Them $pair[0]
      if (Test-Path $from) {
        $r3 = Run-Exe "robocopy.exe" @($from, (Join-Path $IsoRoot $pair[1]), "/E", "/R:1", "/W:1", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
        if ($r3 -ge 8) { Stop-Build ("Chep " + $from + " loi (robocopy ma " + $r3 + ").") }
        $nThem += @(Get-ChildItem $from -Recurse -File).Count
      }
    }
    foreach ($n in @("wallpaper.jpg", "wallpaper.jpeg", "wallpaper.png", "wallpaper.bmp")) {
      $c = Join-Path $Them $n
      if ((-not $wpSrc) -and (Test-Path $c)) { $wpSrc = $c }
    }
    if (($nThem -eq 0) -and (-not $wpSrc)) { Note ("Thu muc them khong co drivers\ , firstboot.d\ hay wallpaper.jpg nao: " + $Them) } else { Say ("   them " + $nThem + " file tu " + $Them + " (drivers / firstboot.d)") "DarkGray" }
  }
  # 23.11g - ISO may chu: lenh chay lan dau + thu muc maychu (script cai may chu, cau hinh co khoa, bo cai gia lap, may mau)
  if ($MayChu) {
    $fbd = Join-Path $IsoRoot "cb\os\firstboot.d"
    $mcd = Join-Path $fbd "maychu"
    New-Item -ItemType Directory -Force $mcd | Out-Null
    Copy-Item -Force (Join-Path $Tool "maychu\firstboot.ps1") (Join-Path $fbd "90-cloudblue-may-chu.ps1")
    Copy-Item -Force (Join-Path $Tool "maychu\may-chu-iso.ps1") (Join-Path $mcd "may-chu-iso.ps1")
    $confLines = @("# CloudBlue - cau hinh ISO may chu (CO KHOA BI MAT: khong gui ai, khong dua len mang)", ("DOMAIN=" + $TenMien), ("SUPABASE_URL=" + $SbUrl.TrimEnd("/")),
                   ("SUPABASE_SERVICE_KEY=" + $Mc.key), ("CF_API_TOKEN=" + $Mc.cf), ("LE_AGREE=" + $Mc.agree), ("EMU=" + $Mc.emu))
    [IO.File]::WriteAllLines((Join-Path $mcd "may-chu.conf"), [string[]]$confLines, (New-Object Text.UTF8Encoding($false)))
    foreach ($mf in $McFiles) {
      Say ("   chep " + $mf.name + " vao bo cai...") "DarkGray"
      Copy-Item -LiteralPath $mf.src -Destination (Join-Path $mcd $mf.name) -Force
    }
    Say ("   bo cai may chu Cloud Phone: " + @(Get-ChildItem -LiteralPath $mcd -File).Count + " tep trong cb\os\firstboot.d\maychu") "DarkGray"
  }
  # driver nguoi dung dua rieng cho tung ban Windows -> cb\drivers\_img<so thu tu ISO> ; cb_build.py doi thanh ten ban (1511, 22h2...)
  $isoNo = 0
  foreach ($s in $src) {
    $isoNo++
    $dlist = @($s.Drops)
    if ($dlist.Count -eq 0) { continue }
    $stage = Join-Path $IsoRoot ("cb\drivers\_img" + $isoNo)
    New-Item -ItemType Directory -Force $stage | Out-Null
    foreach ($dp in $dlist) {
      $it = Get-Item -LiteralPath $dp
      if ($it.PSIsContainer) {
        if ((Count-Inf $it.FullName) -gt 0) {
          $r3 = Run-Exe "robocopy.exe" @($it.FullName, (Free-Name $stage $it.Name), "/E", "/XF", "*.iso", "*.wim", "*.esd", "/R:1", "/W:1", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
          if ($r3 -ge 8) { Stop-Build ("Chep thu muc driver " + $it.FullName + " loi (robocopy ma " + $r3 + ").") }
        } else {
          # thu muc chi chua cac goi .exe / .zip: lay tung goi nam ngay trong no
          foreach ($f in @(Get-ChildItem -LiteralPath $it.FullName -File | Where-Object { $PACKEXT -contains $_.Extension.ToLower() })) {
            Copy-Item -LiteralPath $f.FullName -Destination (Free-Name $stage (Get-DropName $f)) -Force
          }
        }
      } else {
        Copy-Item -LiteralPath $it.FullName -Destination (Free-Name $stage (Get-DropName $it)) -Force
      }
    }
    Say ("   da chep " + $dlist.Count + " muc driver rieng cho ban " + $s.Tag) "DarkGray"
  }
  $ddir = Join-Path $IsoRoot "cb\drivers"
  if (Test-Path -LiteralPath $ddir) {
    try { Expand-DriverPacks $ddir } catch { Note ("Giai nen goi driver loi: " + $_.Exception.Message) }
  }
  $images = @()
  foreach ($s in $src) {
    $isBase = ($s.Path -eq $baseSrc.Path)
    $ipath = $s.Image
    if ($isBase) { $ipath = Join-Path $IsoRoot ("sources\" + (Split-Path -Leaf $s.Image)) }
    $images += @{ src = $ipath; base = $isBase; index = $s.Pick.Index; name = $s.Pick.Name; edition = $s.Pick.Edition; version = $s.Pick.Version; lang = $s.Pick.Lang; arch = $s.Pick.Arch }
  }
  $defIdx = -1
  if (($images.Count -gt 1) -and (-not $KhongHoi)) {
    Say "   Ban Windows MAC DINH khi cai tu USB / ISO (luc dem nguoc 30 giay van doi duoc bang phim so):" "White"
    for ($i = 0; $i -lt $images.Count; $i++) { Say ("      " + ($i + 1) + " = " + $images[$i].name + "  [" + $images[$i].version + "]") "DarkGray" }
    $ans = ("" + (Read-Host "   Go so roi Enter (Enter trong = ban moi nhat)")).Trim()
    if ($ans) {
      $k = 0
      if ([int]::TryParse($ans, [ref]$k) -and ($k -ge 1) -and ($k -le $images.Count)) { $defIdx = $k - 1 } else { Stop-Build ("Lua chon ban mac dinh khong hop le: " + $ans) }
    }
  }
  $gk = "auto"
  if ($KhoaChung) { $gk = "on" }
  if ($KhongKhoaChung) { $gk = "off" }
  $infoFile = Join-Path $Dl "build-info.txt"
  Remove-Item -Force $infoFile -ErrorAction SilentlyContinue
  $params = @{ out = $IsoRoot; tool = $Tool; py = $PyDir; images = $images; user = $TaiKhoan; password = $MatKhau; sb_url = $SbUrl; sb_key = $SbKey; enroll_key = $MaDangKy; generic_key = $gk; info = $infoFile; wallpaper = $wpSrc; default_index = $defIdx; user_admin = [bool]$KhachAdmin }
  if ($LinuxSrc) { $params.linux = @{ src = $LinuxSrc.Path; name = "CachyOS Linux (KDE)"; version = $LinuxSrc.Ver } }
  if ($MayChu) { $params.role = "server"; $params.ask_code = $false; $params.name_prefix = "win"; $params.code_wait = 900; $params.enroll_key = "" + $Mc.srv }      # bo cai chi hoi TEN MAY (cho 15 phut), khong hoi so may
  $pj = Join-Path $Dl "params.json"
  [IO.File]::WriteAllText($pj, ($params | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding($false)))
  $rc = Run-Exe $PyExe @("-I", "-B", (Join-Path $Tool "cb_build.py"), "layout", $pj)
  Remove-Item -Force $pj -ErrorAction SilentlyContinue
  if ($rc -ne 0) { Stop-Build ("Sap xep bo cai loi (cb_build ma " + $rc + ").") }

  # ---------------------------------------------------------------- 7. chen bo cai vao boot.wim
  Step "7/8  Chen bo cai CloudBlue vao moi truong cai dat (boot.wim)"
  $wim = Join-Path $IsoRoot "sources\boot.wim"
  $cnt = @(Get-ImageList $wim).Count
  $bidx = 1
  if ($cnt -ge 2) { $bidx = 2 }
  New-Item -ItemType Directory -Force $MountDir | Out-Null
  $rc = Run-Exe "dism.exe" @("/English", "/Mount-Image", "/ImageFile:$wim", "/Index:$bidx", "/MountDir:$MountDir")
  if ($rc -ne 0) { Stop-Build ("Khong mo duoc boot.wim (dism ma " + $rc + "). Tat phan mem diet virus roi chay lai.") }
  $okPatch = $false
  try {
    $cbm = Join-Path $MountDir "cb"
    foreach ($sub in @("py", "lib", "pe")) {
      $r2 = Run-Exe "robocopy.exe" @((Join-Path $IsoRoot ("cb\" + $sub)), (Join-Path $cbm $sub), "/E", "/R:1", "/W:1", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
      if ($r2 -ge 8) { throw ("chep " + $sub + " loi") }
    }
    $ini = Join-Path $MountDir "Windows\System32\winpeshl.ini"
    if (Test-Path $ini) { Copy-Item -Force $ini ($ini + ".goc"); Note "boot.wim goc da co san winpeshl.ini (ban ISO tuy bien) - da thay bang cua CloudBlue, ban cu luu thanh winpeshl.ini.goc." }
    Copy-Item -Force (Join-Path $Tool "boot\winpeshl.ini") $ini
    if (-not (Test-Path (Join-Path $cbm "py\python.exe")) -or -not (Test-Path (Join-Path $cbm "pe\cb_pe.py"))) { throw "thieu file sau khi chep" }
    $okPatch = $true
  } catch {
    Say ("   loi: " + $_) "Red"
  }
  if ($okPatch) {
    $rc = Run-Exe "dism.exe" @("/English", "/Unmount-Image", "/MountDir:$MountDir", "/Commit")
    if ($rc -ne 0) { $okPatch = $false }
  }
  if (-not $okPatch) {
    Run-Exe "dism.exe" @("/English", "/Unmount-Image", "/MountDir:$MountDir", "/Discard") | Out-Null
    Stop-Build "Chen boot.wim that bai."
  }
  Remove-Item -Recurse -Force $MountDir -ErrorAction SilentlyContinue
  $rc = Run-Exe $PyExe @("-I", "-B", (Join-Path $Tool "cb_build.py"), "check", $IsoRoot)
  if ($rc -ne 0) { Stop-Build "Cay ISO thieu file (xem cac dong THIEU o tren)." }

  # ---------------------------------------------------------------- tu kiem tren may nay (CHI DOC, khong doi gi)
  Step "Tu kiem tren may nay (chi doc o dia, KHONG doi gi)"
  $t1 = Run-Exe $PyExe @("-I", "-B", (Join-Path $IsoRoot "cb\lib\cbsys.py"), "--selftest")
  Write-Host ""
  $t2 = Run-Exe $PyExe @("-I", "-B", "-u", (Join-Path $IsoRoot "cb\pe\cb_pe.py"), "--dry-run", $IsoRoot)
  $selfOk = (($t1 -eq 0) -and ($t2 -eq 0))
  if (-not $selfOk) { Note ("Tu kiem chua dat (doc o dia: ma " + $t1 + ", chay thu bo cai: ma " + $t2 + ") - gui phan chu o tren cho ho tro TRUOC khi dung ISO.") }

  # ---------------------------------------------------------------- 8. dong ISO
  $isoDone = $false
  if (-not $KhongIso) {
    Step "8/8  Dong file ISO (vai phut)"
    $near = @()
    foreach ($p in $Iso) { try { $near += (Split-Path -Parent (Get-Item -LiteralPath $p).FullName) } catch { } }
    if ($Them) { $near += $Them }
    $osc = Find-Oscdimg $Dl $near
    if (-not $osc) {
      Note ("Khong lay duoc oscdimg.exe (cong cu dong ISO): " + ((@($OscWhy) | ForEach-Object { "" + $_ }) -join " ; ") + ". Cay bo cai da dung xong o thu muc iso - gui khung nay cho ho tro.")
    } else {
      Say ("   oscdimg: " + $OscInfo) "DarkGray"
      $o2 = Get-FreeOut $Out                                      # vua bi giu trong luc dang lam (may ao vua bat lai...) -> doi ten, khong de hong ca lan chay
      if (-not $o2) { Stop-Build ("File ISO dich dang bi chuong trinh khac giu: " + $Out + "  -> tat may ao / thao file ISO roi chay lai (cay bo cai da dung xong, lan sau nhanh hon).") }
      if ($o2 -ne $Out) { Note ("File ISO " + $Out + " dang bi chuong trinh khac giu -> ghi ISO moi ra " + $o2); $Out = $o2 }
      if (Test-Path -LiteralPath $Out) { Remove-Item -Force -LiteralPath $Out }
      $bios = Join-Path $IsoRoot "boot\etfsboot.com"
      $efi = Join-Path $IsoRoot "efi\microsoft\boot\efisys.bin"
      if (-not (Test-Path $efi)) { Stop-Build "Bo cai goc thieu efi\microsoft\boot\efisys.bin." }
      if (Test-Path $bios) { $bd = "-bootdata:2#p0,e,b" + $bios + "#pEF,e,b" + $efi } else { $bd = "-bootdata:1#pEF,e,b" + $efi }
      $rc = Run-Exe $osc @("-m", "-o", "-u2", "-udfver102", $bd, "-lCLOUDBLUE_PC", $IsoRoot, $Out)
      if ($rc -ne 0 -or -not (Test-Path $Out)) { Stop-Build ("Dong ISO loi (oscdimg ma " + $rc + "). oscdimg: " + $OscInfo) }
      $isoDone = $true
    }
  }

  # ---------------------------------------------------------------- tom tat
  $mins = [math]::Round(((Get-Date) - $T0).TotalMinutes, 1)
  Write-Host ""
  Write-Host "================= TOM TAT (chep ca khung nay gui ho tro) =================" -ForegroundColor Green
  Write-Host ("tao-iso " + $VER + " - xong sau " + $mins + " phut")
  foreach ($s in $src) {
    Write-Host ("  ISO goc: " + (Split-Path -Leaf $s.Path) + " -> " + $s.Pick.Name + " [" + $s.Pick.Edition + " " + $s.Pick.Version + "] ban so " + $s.Pick.Index + ", " + [math]::Round($s.Bytes / 1GB, 2) + " GB")
    if ($s.Extra) { Write-Host ("     file rieng cua ISO nay (khong dung toi): " + $s.Extra) }
  }
  if ($LinuxSrc) { Write-Host ("  ISO CachyOS: " + (Split-Path -Leaf $LinuxSrc.Path) + " -> cb\linux\cachyos.iso, " + [math]::Round($LinuxSrc.Bytes / 1GB, 2) + " GB (nhan " + $LinuxSrc.Kernel + ")") }
  if (Test-Path $infoFile) {
    Get-Content -Encoding UTF8 $infoFile | ForEach-Object { if (("" + $_) -match '^\(!\)') { Write-Host ("  " + $_) -ForegroundColor Yellow } else { Write-Host ("  " + $_) } }
  }
  Write-Host ("  Chen boot.wim (ban so " + $bidx + "): OK")
  Write-Host ("  Tu kiem: doc o dia = " + $(if ($t1 -eq 0) { "DAT" } else { "CHUA DAT (" + $t1 + ")" }) + " ; chay thu bo cai = " + $(if ($t2 -eq 0) { "DAT" } else { "CHUA DAT (" + $t2 + ")" }))
  if ($MayChu) {
    $mcNames = (@($McFiles | ForEach-Object { $_.name }) -join ", ")
    if (-not $mcNames) { $mcNames = "KHONG" }
    Write-Host ("  MAY CHU CLOUD PHONE: gia lap " + $Mc.emu + " | tep kem: " + $mcNames + " | ten mien " + $TenMien) -ForegroundColor Green
    Write-Host ("     khoa Supabase: " + $(if ($Mc.key) { "CO (" + $Mc.from + ")" } else { "KHONG" }) + " | ma Cloudflare: " + $(if ($Mc.cf) { "CO" + $(if ($Mc.tunnel) { " - tu tao duong ham" } else { " - KHONG co quyen duong ham" }) } else { "KHONG" }) + " | Let's Encrypt: " + $(if ($Mc.agree -eq "1") { "da dong y" } else { "chua" }))
    $srvTxt = "KHONG (ISO khong kem khoa Supabase)"
    if ($Mc.srv) {
      $srvTxt = "ISO co ma may chu, nhung CHUA bao duoc len web - chay lai lenh nay khi mang on"
      if ($SrvState -eq "ok") { $srvTxt = "CO - Windows vua len la may hien o web > DT dam may > May chu, bam Cai dat > Dieu khien" }
      elseif ($SrvState -eq "nosql") { $srvTxt = "CHUA - web chua chay SQL v53 (chay SQL roi chay lai lenh nay)" }
    }
    Write-Host ("     dieu khien tu xa: " + $srvTxt) -ForegroundColor $(if ($SrvState -eq "ok") { "Green" } else { "Yellow" })
    Write-Host "     (!) ISO NAY CHUA KHOA BI MAT - KHONG gui ai, KHONG dua len mang." -ForegroundColor Yellow
  }
  if (-not $MayChu) { Write-Host ("  Ma dang ky: " + $(if ($MaDangKy) { "CO (" + $KeyFrom + ")" + $(if ($KeyState -eq "ok") { " - may chu xac nhan con hieu luc" } else { " - CHUA kiem duoc voi may chu" }) } else { "KHONG" })) }
  if ($OscInfo) { Write-Host ("  oscdimg: " + $OscInfo) }
  if (@($OscWhy).Count -gt 0) { Write-Host ("  oscdimg (cach thu khong duoc): " + ((@($OscWhy) | ForEach-Object { "" + $_ }) -join " ; ")) }
  if ($isoDone) { Write-Host ("  ISO: " + $Out + "  (" + [math]::Round((Get-Item $Out).Length / 1GB, 2) + " GB)") -ForegroundColor Green }
  else { Write-Host ("  ISO: CHUA dong - cay bo cai o " + $IsoRoot) -ForegroundColor Yellow }
  foreach ($n in $Notes) { Write-Host ("  (!) " + $n) -ForegroundColor Yellow }
  Write-Host "==========================================================================" -ForegroundColor Green
  if ($isoDone -and $selfOk) {
    Write-Host ""
    Write-Host "  BUOC KE: thu tren 1 MAY THU / may ao truoc (may do se bi XOA SACH):" -ForegroundColor White
    Write-Host "    - ghi ISO ra USB bang Rufus (hoac chep vao USB Ventoy), cam vao may, khoi dong tu USB"
    Write-Host "    - man hinh dem nguoc 30 giay ghi ro o nao se bi xoa; bam X de huy"
    if ($MayChu) {
      Write-Host "    - Windows bung xong, bo cai hoi TEN MAY: go SO may chu (vd 54, win54 hoac 54 cp) roi Enter = may chu win54. Bo trong = tu lay so ke tiep. Sau do KHONG hoi gi nua." -ForegroundColor White
      if ($SrvState -eq "ok") { Write-Host "    - Windows vua len 1-2 phut: may hien o web > Bang quan tri > DT dam may > May chu - bam Cai dat > Dieu khien de xem / go may tu xa." -ForegroundColor White }
      Write-Host "    - sau do KHONG can lam gi: may tu khoi dong lai vai lan, tu cai gia lap + CloudBlue (30-45 phut) roi hien o web > Bang quan tri > May chu."
      Write-Host "    - viec tay duy nhat con lai: mo cong modem TCP 8188 + so may chu (man hinh may chu + tep CloudBlue-may-chu.txt tren Desktop ghi ro)."
    }
  }
  if ($isoDone -and -not $GiuWork) {
    foreach ($d in @($IsoRoot, $PyDir, $Tool)) { Remove-Item -Recurse -Force $d -ErrorAction SilentlyContinue }
  }
} catch {
  if ("" + $_.Exception.Message -ne "cb-stop") {
    Write-Host ""
    Write-Host ("!! LOI KHONG NGO: " + $_.Exception.Message) -ForegroundColor Red
    Write-Host ("   dong " + $_.InvocationInfo.ScriptLineNumber + ": " + ("" + $_.InvocationInfo.Line).Trim()) -ForegroundColor Red
    Write-Host "   Chup man hinh nay gui ho tro." -ForegroundColor Red
  }
} finally {
  if ($MountDir -and (Test-Path $MountDir) -and (Test-Path (Join-Path $MountDir "Windows"))) {
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & dism.exe /English /Unmount-Image "/MountDir:$MountDir" /Discard 2>$null | Out-Null
    $ErrorActionPreference = $old
  }
  foreach ($m in $Mounted) { try { Dismount-DiskImage -ImagePath $m | Out-Null } catch { } }
}
