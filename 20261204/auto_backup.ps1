# =============================================================================
# auto_backup.ps1 : 오늘 만든 community DB 자동 백업 스크립트
# =============================================================================
# 하는 일
#   1) pg_dump 로 community DB 를 백업한다 (custom 형식 -Fc, 압축됨)
#   2) 파일 이름 = DB이름_날짜_시간.dump   예) community_20261204_143005.dump
#   3) 이 스크립트 옆의 backup 폴더에 저장한다
#   4) 백업이 5개를 넘으면 최근 5개만 남기고 오래된 것을 지운다
#
# 실행 방법 (PowerShell)
#   .\auto_backup.ps1
#
# 하루 한 번 자동 실행은 register_backup_task.ps1 로 작업 스케줄러에 등록한다.
#
# 필요한 것
#   - PostgreSQL 19 설치 (pg_dump.exe) : 외부 프로그램, 별도 설치 필요
#   - 저장소 루트의 .env 파일 (PGUSER, PGPASSWORD, PGHOST, PGPORT)
#   - 그 외에는 PowerShell 기본 명령만 쓴다 (따로 설치할 모듈 없음)
# =============================================================================

# 백업 대상과 보관 개수 (이 스크립트는 community DB 전용)
$DbName = "community"   # 백업할 DB 이름 (파일 이름 앞부분에도 쓰인다)
$Keep   = 5             # 남겨 둘 백업 파일 개수

# 오류가 나면 그 자리에서 멈추게 한다 (기본값은 오류가 나도 다음 줄로 계속 진행함)
$ErrorActionPreference = "Stop"

# -----------------------------------------------------------------------------
# 1) 경로 정하기
# -----------------------------------------------------------------------------
# pg_dump.exe 가 있는 폴더 (PATH 에 없어서 전체 경로로 부른다)
$PgDump = "C:\Program Files\PostgreSQL\19\bin\pg_dump.exe"

# $PSScriptRoot : 이 스크립트 파일이 있는 폴더 (어디서 실행해도 항상 같은 위치를 가리킨다)
# Join-Path    : 폴더와 이름을 \ 로 이어 붙여 경로를 만든다
$BackupDir = Join-Path $PSScriptRoot "backup"           # 20261204\backup
$EnvFile   = Join-Path $PSScriptRoot "..\.env"          # 저장소 루트의 .env
$LogFile   = Join-Path $BackupDir "backup.log"          # 실행 기록을 남길 파일

# backup 폴더가 없으면 만든다
# Test-Path : 경로가 있는지 확인 (있으면 True) / -not : 참·거짓 뒤집기
if (-not (Test-Path $BackupDir)) {
    New-Item -ItemType Directory -Path $BackupDir | Out-Null   # Out-Null : 화면 출력 숨기기
}

# -----------------------------------------------------------------------------
# 2) 로그 함수 : 화면에 보여 주고, backup.log 에도 한 줄 남긴다
# -----------------------------------------------------------------------------
# 작업 스케줄러로 돌면 화면이 안 보이므로 파일 기록이 있어야 나중에 확인할 수 있다
function Write-BackupLog([string]$Message) {
    $Line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message   # -f : {0},{1} 자리에 값 채우기
    Write-Host $Line                                         # 화면 출력
    Add-Content -Path $LogFile -Value $Line -Encoding UTF8   # 파일 끝에 덧붙이기 (한글 안 깨지게 UTF8)
}

# -----------------------------------------------------------------------------
# 3) .env 에서 접속 정보 읽기
# -----------------------------------------------------------------------------
# pg_dump 는 PGPASSWORD 환경변수가 있으면 비밀번호를 묻지 않는다.
# 비밀번호를 스크립트에 직접 적지 않고 .env 에서 읽어 온다 (화면·로그에는 출력하지 않음)
if (-not (Test-Path $EnvFile)) {
    Write-BackupLog "실패: .env 파일이 없습니다 ($EnvFile)"
    exit 1                                                   # exit 1 : 실패로 끝내기 (0 = 성공)
}

# Get-Content : 파일을 한 줄씩 읽는다 / ForEach-Object : 줄마다 { } 안을 실행, $_ 는 지금 줄
Get-Content $EnvFile -Encoding UTF8 | ForEach-Object {
    # -match : 정규식 검사. "이름=값" 모양인 줄만 고른다. 괄호 부분은 $Matches[1], [2] 로 꺼낸다
    if ($_ -match '^\s*(PGUSER|PGPASSWORD|PGHOST|PGPORT)\s*=\s*(.*?)\s*$') {
        $Value = $Matches[2].Trim('"', "'")                  # 값 양쪽의 따옴표 제거
        # 현재 PowerShell 창(프로세스)에만 환경변수를 설정한다. 창이 닫히면 사라진다
        [Environment]::SetEnvironmentVariable($Matches[1], $Value, "Process")
    }
}

# 값이 비어 있으면 기본값을 쓴다 (-not $env:X : X가 없거나 빈 문자열이면 True)
if (-not $env:PGUSER) { $env:PGUSER = "postgres" }
if (-not $env:PGHOST) { $env:PGHOST = "localhost" }
if (-not $env:PGPORT) { $env:PGPORT = "5432" }

# -----------------------------------------------------------------------------
# 4) 백업 파일 이름 만들기 : DB이름_날짜_시간.dump
# -----------------------------------------------------------------------------
# Get-Date -Format : 지금 시각을 원하는 모양의 글자로. yyyy=연 MM=월 dd=일 HH=시(24시간) mm=분 ss=초
$Stamp    = Get-Date -Format "yyyyMMdd_HHmmss"               # 예) 20261204_143005
$FileName = "${DbName}_${Stamp}.dump"                        # ${변수} : 문자열 안에 변수 값 넣기
$FilePath = Join-Path $BackupDir $FileName

# -----------------------------------------------------------------------------
# 5) pg_dump 실행
# -----------------------------------------------------------------------------
Write-BackupLog "백업 시작: $DbName → $FileName"

# & : 문자열로 된 경로의 프로그램을 실행하는 연산자 (경로에 공백이 있어서 필요)
#   -h 서버주소  -p 포트  -U 사용자  -d 백업할 DB
#   -Fc : custom 형식 (압축 + pg_restore 로 골라서 복원 가능)
#   -f  : 저장할 파일
#   -w  : 비밀번호를 묻지 않는다 (자동 실행 중에 입력을 기다리며 멈추는 것을 막음)
& $PgDump -h $env:PGHOST -p $env:PGPORT -U $env:PGUSER -d $DbName -Fc -w -f $FilePath

# $LASTEXITCODE : 방금 실행한 외부 프로그램의 종료 코드 (0 = 성공, 그 외 = 실패)
if ($LASTEXITCODE -ne 0) {                                   # -ne : 같지 않다 (not equal)
    Write-BackupLog "실패: pg_dump 종료 코드 $LASTEXITCODE"
    # 실패하면 반쯤 만들어진 파일이 남을 수 있으니 지운다 (잘못된 파일이 정상 백업을 밀어내지 않게)
    if (Test-Path $FilePath) { Remove-Item $FilePath }
    exit 1
}

# 만들어진 파일 크기 확인 (Length = 바이트 수, "N0" = 천 단위 쉼표)
$Size = (Get-Item $FilePath).Length
Write-BackupLog ("백업 완료: {0} ({1} bytes)" -f $FileName, $Size.ToString("N0"))

# -----------------------------------------------------------------------------
# 6) 오래된 백업 지우기 : 최근 $Keep 개만 남긴다
# -----------------------------------------------------------------------------
# 이 스크립트가 만든 이름 모양(DB이름_8자리_6자리.dump)만 대상으로 한다
#   → 손으로 만든 다른 백업 파일이나 다른 DB 백업은 건드리지 않는다
# [regex]::Escape : DB 이름에 정규식 특수문자가 있어도 글자 그대로 비교하게 만든다
$Pattern = "^" + [regex]::Escape($DbName) + "_\d{8}_\d{6}\.dump$"   # \d{8} : 숫자 8개

$OldFiles = Get-ChildItem -Path $BackupDir -File |           # backup 폴더의 파일 목록
    Where-Object { $_.Name -match $Pattern } |               # 이름 모양이 맞는 것만
    Sort-Object Name -Descending |                           # 이름 내림차순 = 최신이 위로 (이름에 날짜·시간이 있어서)
    Select-Object -Skip $Keep                                # 위에서 $Keep 개는 건너뛰고 나머지 = 지울 대상

foreach ($File in $OldFiles) {                               # 지울 파일을 하나씩
    Remove-Item $File.FullName                               # FullName : 전체 경로
    Write-BackupLog "오래된 백업 삭제: $($File.Name)"         # $( ) : 문자열 안에서 식 계산
}

Write-BackupLog "끝 (보관 개수 최대 $Keep 개)"
exit 0                                                       # 성공으로 끝내기
