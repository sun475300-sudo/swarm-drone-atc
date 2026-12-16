# SDACS 발표용 원클릭 데모 실행 스크립트
# 사용법: PowerShell에서 .\scripts\launch_demo.ps1 실행
# 작성일: 2026-05-08

param([switch]$CheckOnly)

$ErrorActionPreference = "Stop"

# ─────────────────────────────────────────────────────────────
# 설정
# ─────────────────────────────────────────────────────────────
$ProjectRoot = Split-Path -Parent $PSScriptRoot

# Python 3 자동 탐지 — 하드코딩 경로 제거(환경마다 설치 위치/버전이 달라 실행 실패의 원인이었음).
# 활성 가상환경을 우선하고 py 런처, PATH, 사용자 설치 경로 순으로 확인합니다.
$Python = $null
if ($env:VIRTUAL_ENV) {
    $venvPython = Join-Path $env:VIRTUAL_ENV "Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPython) { $Python = $venvPython }
}
if (-not $Python -and (Get-Command py -ErrorAction SilentlyContinue)) {
    try { $Python = (& py -3 -c "import sys; print(sys.executable)" 2>$null).Trim() } catch { $Python = $null }
}
if (-not $Python -or -not (Test-Path $Python)) {
    foreach ($cand in @("python", "python3")) {
        $c = Get-Command $cand -ErrorAction SilentlyContinue
        if ($c) { $Python = $c.Source; break }
    }
}
if (-not $Python -or -not (Test-Path $Python)) {
    foreach ($v in @("Python313", "Python312", "Python311", "Python310")) {
        $p = "C:\Users\$env:USERNAME\AppData\Local\Programs\Python\$v\python.exe"
        if (Test-Path $p) { $Python = $p; break }
    }
}
$SimV2 = Join-Path $ProjectRoot "docs\swarm_3d_simulator_v2.html"
$HubPage = Join-Path $ProjectRoot "docs\go.html"

# ─────────────────────────────────────────────────────────────
# 헬퍼 함수
# ─────────────────────────────────────────────────────────────
function Write-Banner($Text) {
    Write-Host ""
    Write-Host "===============================================================" -ForegroundColor Cyan
    Write-Host "  $Text" -ForegroundColor Cyan
    Write-Host "===============================================================" -ForegroundColor Cyan
}

function Get-DemoDashboardProcess([int]$Port, [System.Diagnostics.Process]$Launcher) {
    $listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $listener -or $Launcher.HasExited) { return }
    if ($listener.OwningProcess -eq $Launcher.Id) { return $Launcher }
    # Windows 가상환경은 python.exe 래퍼가 자식 Python에서 서버를 실행할 수 있습니다.
    $child = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess) AND ParentProcessId = $($Launcher.Id)"
    if ($child -and $child.Name -eq "python.exe" -and $child.CommandLine -like "*main.py visualize*") {
        return Get-Process -Id $child.ProcessId -ErrorAction SilentlyContinue
    }
}

# ─────────────────────────────────────────────────────────────
# 1. Python 환경 확인
# ─────────────────────────────────────────────────────────────
Write-Banner "1. Python 환경 확인"
if (-not $Python -or -not (Test-Path $Python)) {
    Write-Host "[ERROR] Python 3을 찾을 수 없습니다." -ForegroundColor Red
    Write-Host "python.org 설치 후 'Add to PATH' 체크, 또는 winget install Python.Python.3.11 실행 필요" -ForegroundColor Yellow
    exit 1
}
& $Python --version
Write-Host "[OK] Python 설치 확인" -ForegroundColor Green

# ─────────────────────────────────────────────────────────────
# 2. 핵심 라이브러리 확인
# ─────────────────────────────────────────────────────────────
Write-Banner "2. 핵심 라이브러리 확인"
$importCheck = & $Python -c "import numpy, simpy, scipy, dash, plotly; print('OK')" 2>&1
if ($importCheck -eq "OK") {
    Write-Host "[OK] numpy, simpy, scipy, dash, plotly 모두 로드 가능" -ForegroundColor Green
} else {
    Write-Host "[ERROR] 라이브러리 누락: $importCheck" -ForegroundColor Red
    Write-Host "pip install -r requirements.txt 실행 필요" -ForegroundColor Yellow
    exit 1
}

# ─────────────────────────────────────────────────────────────
# 3. 사용 중인 포트를 피해 대시보드 시작
Write-Banner "3. 로컬 포트 선택"
$listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
$DashPort = 8050
while ($DashPort -le 8070 -and $DashPort -in $listeners.Port) { $DashPort++ }
if ($DashPort -gt 8070) { throw "8050~8070 사이에 빈 포트가 없습니다." }
$DashUrl = "http://127.0.0.1:$DashPort"
Write-Host "[OK] $DashUrl" -ForegroundColor Green

# 4. Dash 3D 대시보드 시작 (백그라운드)
# ─────────────────────────────────────────────────────────────
Write-Banner "4. Dash 3D 대시보드 시작"
$dashProc = Start-Process -FilePath $Python `
    -ArgumentList "main.py", "visualize", "--host", "127.0.0.1", "--port", "$DashPort" `
    -WorkingDirectory $ProjectRoot `
    -WindowStyle Hidden `
    -PassThru

try {
    Write-Host "PID: $($dashProc.Id) | 대시보드 시작 대기" -ForegroundColor Gray
    $deadline = (Get-Date).AddSeconds(30)
    $dashboard = $null
    while (-not $dashProc.HasExited -and (Get-Date) -lt $deadline) {
        $dashboard = Get-DemoDashboardProcess $DashPort $dashProc
        if ($dashboard) { break }
        Start-Sleep -Milliseconds 500
    }
    if ($CheckOnly) {
        if (-not $dashboard) { throw "대시보드 시작 실패" }
        $response = Invoke-WebRequest -UseBasicParsing -Uri $DashUrl -TimeoutSec 10
        if ($response.StatusCode -ne 200) { throw "대시보드 HTTP 검사 실패" }
        foreach ($page in @($HubPage, $SimV2)) {
            if (-not (Test-Path -LiteralPath $page -PathType Leaf)) { throw "페이지 없음: $page" }
        }
        Write-Host "[OK] $DashUrl HTTP 200"
        return
    }
} finally {
    if ($CheckOnly) {
        if ($dashboard -and -not $dashboard.HasExited) { Stop-Process -InputObject $dashboard }
        if (-not $dashProc.HasExited -and -not $dashProc.WaitForExit(2000)) { Stop-Process -InputObject $dashProc }
    }
}

if (-not $dashboard) {
    Write-Host "[WARN] 대시보드가 준비되지 않아 HTML 화면만 엽니다." -ForegroundColor Yellow
}

# 5. 브라우저 열기
# ─────────────────────────────────────────────────────────────
Write-Banner "5. 브라우저 열기"
Write-Host "허브 페이지: $HubPage" -ForegroundColor Gray
Start-Process $HubPage
Start-Sleep -Milliseconds 500

Write-Host "3D 시뮬레이터 v2: $SimV2" -ForegroundColor Gray
Start-Process $SimV2
Start-Sleep -Milliseconds 500

if ($dashboard) {
    Write-Host "Dash 대시보드: $DashUrl" -ForegroundColor Gray
    Start-Process $DashUrl
}

# ─────────────────────────────────────────────────────────────
# 6. 발표 시연 메모
# ─────────────────────────────────────────────────────────────
Write-Banner "6. 발표 시연 가이드"
Write-Host @"

[3D 시뮬레이터 v2 단축키]
  1 - Cinematic 카메라 (영화처럼 부드러움)
  2 - ATC 카메라 (관제 시점)
  3 - Data 카메라 (분석용)
  4 - Follow 카메라 (드론 추적)

[시연 추천 순서 5분]
  0:00 - free + Cinematic   "낮은 하늘의 가상 공역입니다"
  1:00 - crossing 시나리오   "교차로처럼 만나도..."
  2:00 - 2키 ATC 시점       "관제소 시점에서 보겠습니다"
  3:00 - wind 시나리오      "바람 조건에서도..."
  4:00 - 4키 Follow + 드론  "한 대만 따라가 보면..."
  5:00 - 3키 Data 시점      "결과 지표가 실시간으로..."

[Dash 대시보드 기능]
  - 시뮬 속도 슬라이더 (0.25x ~ 5x)
  - 바람 효과 ON/OFF 토글
  - APF 벡터 필드 표시 토글
  - 실시간 통계 패널 (충돌/근접/어드바이저리)

[발표 후 정리]
  이번에 시작한 대시보드의 PID를 확인한 뒤 종료하세요.
"@ -ForegroundColor White

if ($dashboard -and -not $dashboard.HasExited) {
    Write-Host "대시보드 종료 명령   Stop-Process -Id $($dashboard.Id)" -ForegroundColor Gray
}
Write-Banner "준비 완료 — 발표 시작하세요!"
Write-Host ""
