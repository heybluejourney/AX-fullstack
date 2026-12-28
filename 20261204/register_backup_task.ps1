# =============================================================================
# register_backup_task.ps1 : auto_backup.ps1(community DB 백업)을 "매일 정해진 시각"에
#                            실행하도록 Windows 작업 스케줄러에 등록한다
# =============================================================================
# 실행 방법 (PowerShell)
#   .\register_backup_task.ps1                 # 매일 12:30 에 실행
#   .\register_backup_task.ps1 -At "18:00"     # 매일 18:00 에 실행
#
# 확인 · 삭제
#   Get-ScheduledTask -TaskName "Community_AutoBackup"                          # 등록됐는지 보기
#   Start-ScheduledTask -TaskName "Community_AutoBackup"                        # 지금 바로 한 번 실행
#   Unregister-ScheduledTask -TaskName "Community_AutoBackup" -Confirm:$false   # 등록 삭제
#
# 작업 스케줄러 화면에서 보려면: 시작 → taskschd.msc → "작업 스케줄러 라이브러리"
# =============================================================================

# param(...) : 실행할 때 바깥에서 넘겨받는 값. 안 넘기면 = 뒤의 기본값을 쓴다
param(
    [string]$At = "12:30"                        # 매일 실행할 시각 (24시간 형식)
)

$ErrorActionPreference = "Stop"                  # 오류가 나면 바로 멈춘다
$TaskName = "Community_AutoBackup"               # 작업 스케줄러에 보일 작업 이름

# 실행할 백업 스크립트의 전체 경로 (이 파일과 같은 폴더)
# $PSScriptRoot : 이 스크립트 파일이 있는 폴더
$Script = Join-Path $PSScriptRoot "auto_backup.ps1"

# ① 무엇을 실행할지 (Action)
#   powershell.exe 로 스크립트를 실행한다
#   -NoProfile              : 사용자 프로필(시작 설정)을 읽지 않는다 → 빠르고 환경이 항상 같다
#   -ExecutionPolicy Bypass : 이 실행에서만 스크립트 실행 제한을 풀어 준다
#   -File                   : 실행할 스크립트 파일
#   -WorkingDirectory       : 실행할 때의 현재 폴더
$Action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Script`"" `
    -WorkingDirectory $PSScriptRoot
#   ↑ 줄 끝의 ` (백틱) : 명령이 다음 줄로 이어진다는 표시 / `" : 문자열 안의 큰따옴표

# ② 언제 실행할지 (Trigger) : 매일(-Daily) 지정한 시각에
$Trigger = New-ScheduledTaskTrigger -Daily -At $At

# ③ 추가 설정 (Settings)
#   -StartWhenAvailable : 그 시각에 PC가 꺼져 있었으면, 켜진 뒤에 놓친 작업을 실행한다
#   -AllowStartIfOnBatteries / -DontStopIfGoingOnBatteries : 노트북 배터리 상태에서도 실행
#   -ExecutionTimeLimit : 1시간이 넘게 걸리면 멈춘다 (멈춰서 안 끝나는 것을 막음)
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)

# ④ 등록 (같은 이름이 있으면 -Force 로 덮어쓴다)
#   현재 로그인한 사용자로 실행된다 (로그인되어 있을 때 실행)
#   | Out-Null : 등록 결과 표를 화면에 찍지 않는다
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger `
    -Settings $Settings -Description "community DB 매일 백업 (최근 5개 보관)" -Force | Out-Null

Write-Host "등록 완료: 매일 $At 에 community DB 백업 → $(Join-Path $PSScriptRoot 'backup')"
