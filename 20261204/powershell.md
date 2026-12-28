# PowerShell 기초 정리

오늘 만든 자동 백업 스크립트([auto_backup.ps1](auto_backup.ps1), [register_backup_task.ps1](register_backup_task.ps1))에 나온 문법을 예로 들어 정리합니다.
자동 백업 자체의 설명은 [backup.md](backup.md) 7장에 있습니다.

---

## 1. PowerShell이란?

**Windows를 명령어로 다루는 도구**입니다. 두 가지 얼굴이 있습니다.

| | 설명 |
|---|---|
| 셸 | 명령을 입력하면 바로 실행해 주는 창 (cmd, Git Bash와 같은 종류) |
| 스크립트 언어 | 명령을 `.ps1` 파일에 모아 두고 한 번에 실행 (변수, if, 반복문, 함수가 있음) |

| 버전 | 실행 파일 | 특징 |
|---|---|---|
| **Windows PowerShell 5.1** | `powershell.exe` | Windows에 기본 설치. 더 이상 새 기능은 안 나옴 ← **오늘 쓴 것** |
| **PowerShell 7** | `pwsh.exe` | 별도 설치. Windows·macOS·Linux에서 동작. `&&`, `??` 같은 최신 문법 지원 |

```powershell
$PSVersionTable.PSVersion     # 지금 쓰는 PowerShell 버전 확인
```

---

## 2. cmd(명령 프롬프트)와 다른가? → 다릅니다

Windows에는 명령 창이 두 개 있습니다. **cmd는 오래된 것, PowerShell은 그 뒤에 나온 새 것**입니다.

| | cmd (명령 프롬프트) | PowerShell |
|---|---|---|
| 실행 파일 | `cmd.exe` | `powershell.exe` (5.1) / `pwsh.exe` (7) |
| 나온 때 | 1987년 (MS-DOS 명령을 이어받음) | 2006년 |
| 스크립트 파일 | `.bat`, `.cmd` | `.ps1` |
| 명령 결과 | **글자** | **객체** (속성을 가진 데이터) |
| 명령 이름 | `dir`, `copy`, `del` (짧은 단어) | `Get-ChildItem`, `Copy-Item`, `Remove-Item` (동사-명사) |
| 변수 | `set A=1` → `%A%` | `$A = 1` → `$A` |
| 환경변수 | `%PATH%` | `$env:PATH` |
| 할 수 있는 일 | 파일·폴더 정도의 간단한 작업 | Windows 거의 전부 (서비스, 작업 스케줄러, 레지스트리, 네트워크 …) |
| 지금 위치 | 호환용으로 남아 있음 | Windows의 **기본 관리 도구** |

같은 일을 두 가지로 해 보면:

```bat
:: cmd : 변수 만들고 출력
set NAME=community
echo %NAME%
```

```powershell
# PowerShell : 변수 만들고 출력
$Name = "community"
Write-Host $Name
```

- **어느 창인지 구분하는 법**: 프롬프트 앞에 `PS`가 붙어 있으면 PowerShell입니다. (`PS C:\Users\ICT01>`, cmd는 `C:\Users\ICT01>`)
- VS Code 터미널은 기본이 PowerShell이고, 오른쪽 위 `+` 옆 화살표로 cmd·Git Bash로 바꿀 수 있습니다.
- PowerShell 안에서도 `dir`, `cd` 같은 cmd 명령이 대부분 됩니다. **이름만 같은 별칭(줄임말)**이라 옵션은 다릅니다. (예: `dir /s`는 cmd에서만 되고, PowerShell에서는 `dir -Recurse`)
- 오늘 자동 백업을 `.bat`(cmd)가 아니라 `.ps1`로 만든 이유: 날짜 형식 만들기, 파일 정렬, 작업 스케줄러 등록을 PowerShell은 명령 한 줄로 할 수 있기 때문입니다.

---

## 3. 가장 큰 특징: 글자가 아니라 "객체"를 주고받는다

cmd나 Bash는 명령 결과가 **글자**입니다. PowerShell은 결과가 **객체**(이름·크기·날짜 같은 속성을 가진 데이터)입니다.

```powershell
Get-ChildItem backup          # 파일 목록 → 파일 "객체"들이 나옴
(Get-Item $FilePath).Length   # 파일 객체의 Length(크기) 속성을 바로 꺼냄
$File.Name                    # 이름
$File.FullName                # 전체 경로
$File.LastWriteTime           # 마지막 수정 시각
```

cmd나 Bash라면 `dir`·`ls -l`이 출력한 글자를 잘라서 크기를 찾아야 하지만, PowerShell은 `.Length`처럼 **속성 이름으로 바로** 꺼냅니다.

```powershell
Get-Item .\auto_backup.ps1 | Get-Member    # 이 객체가 가진 속성·기능 목록 보기
```

---

## 4. 명령 이름: 동사-명사 (cmdlet)

PowerShell의 기본 명령을 **cmdlet**(커맨드렛)이라고 부릅니다. 이름이 항상 **동사-명사** 모양이라 이름만 보고도 하는 일을 짐작할 수 있습니다.

| 명령 | 뜻 | 백업 스크립트에서 한 일 |
|---|---|---|
| `Get-Date` | 날짜를 **가져온다** | 파일 이름의 날짜·시간 만들기 |
| `Get-Content` | 파일 내용을 **읽는다** | `.env` 읽기 |
| `Get-ChildItem` | 폴더 안 목록을 **가져온다** | 백업 파일 목록 |
| `Test-Path` | 경로가 있는지 **검사한다** | backup 폴더, `.env` 확인 |
| `New-Item` | 새로 **만든다** | backup 폴더 만들기 |
| `Remove-Item` | **지운다** | 오래된 백업 삭제 |
| `Add-Content` | 파일에 **덧붙인다** | 로그 기록 |
| `Join-Path` | 경로를 **잇는다** | `폴더\파일` 경로 만들기 |
| `Write-Host` | 화면에 **출력한다** | 진행 상황 표시 |
| `Register-ScheduledTask` | 예약 작업을 **등록한다** | 작업 스케줄러 등록 |
| `Unregister-ScheduledTask` | 예약 작업을 **해제한다** | 실습 후 등록 삭제 |

자주 쓰는 동사:

| 동사 | 뜻 |
|---|---|
| `Get` | 조회 |
| `Set` | 변경 |
| `New` | 생성 |
| `Remove` | 삭제 |
| `Start` / `Stop` | 시작 / 중지 |
| `Test` | 검사 (True / False) |

모르는 명령은 이렇게 찾습니다.

```powershell
Get-Command *ScheduledTask*        # 이름에 ScheduledTask 가 들어간 명령 찾기
Get-Help Remove-Item -Examples     # 사용 예시 보기
```

---

## 5. 파이프라인 `|`: 앞의 결과를 뒤로 넘긴다

오래된 백업을 지우는 부분이 대표적인 예입니다.

```powershell
Get-ChildItem $BackupDir -File |                          # ① 파일 목록을 가져와서
    Where-Object { $_.Name -match $Pattern } |            # ② 이름 모양이 맞는 것만 거르고
    Sort-Object Name -Descending |                        # ③ 이름 내림차순(최신이 위)으로 정렬하고
    Select-Object -Skip 5                                 # ④ 위의 5개를 건너뛴 나머지 = 지울 대상
```

- `$_`: 파이프라인으로 지금 넘어온 **객체 하나**입니다. "지금 보고 있는 파일"이라고 생각하면 됩니다.
- 객체가 그대로 넘어가므로, 중간에 글자를 자르거나 바꾸는 작업이 필요 없습니다.

| 명령 | 하는 일 | 예 |
|---|---|---|
| `Where-Object` | 조건에 맞는 것만 거르기 | `Where-Object { $_.Length -gt 1000 }` |
| `Sort-Object` | 정렬 | `Sort-Object Name -Descending` |
| `Select-Object` | 골라내기 (앞 N개, 건너뛰기, 속성만) | `Select-Object -First 3`, `Select-Object Name, Length` |
| `ForEach-Object` | 하나씩 처리 | `ForEach-Object { $_.Name }` |
| `Measure-Object` | 개수·합계 | `Measure-Object -Property Length -Sum` |

---

## 6. 기본 문법

| 문법 | 예시 | 뜻 |
|---|---|---|
| 변수 | `$DbName = "community"` | 이름 앞에 `$` |
| 타입 | `[int]$Keep`, `[string]$At` | 대괄호 안에 자료형 |
| 문자열 안 변수 | `"${DbName}_${Stamp}.dump"` | **큰따옴표** 안에서는 변수 값이 들어감 |
| 글자 그대로 | `'$DbName'` | **작은따옴표** 안에서는 `$DbName`이라는 글자 그대로 |
| 문자열 안 식 | `"$($File.Name)"` | `$( )` 안의 식을 계산해서 넣음 |
| 서식 | `"[{0}] {1}" -f $Time, $Msg` | `{0}`, `{1}` 자리에 값을 차례로 채움 |
| 환경변수 | `$env:PGPASSWORD` | `$env:` 뒤에 환경변수 이름 |
| 매개변수 | `param([string]$At = "12:30")` | 실행할 때 `-At "14:37"`처럼 값을 넘겨받음 |
| 함수 | `function Write-BackupLog($Message) { ... }` | 직접 만든 명령 |
| 줄 이어쓰기 | 줄 끝의 `` ` `` (백틱) | 다음 줄까지 한 명령 |
| 이스케이프 | `` `" `` | 문자열 안의 큰따옴표 (Bash의 `\"`) |
| 주석 | `# 설명` | 실행하지 않는 메모 |
| 참·거짓 | `$true`, `$false`, `$null` | 참, 거짓, 값 없음 |

조건문과 반복문:

```powershell
if (-not (Test-Path $BackupDir)) {          # backup 폴더가 없으면
    New-Item -ItemType Directory -Path $BackupDir
}

foreach ($File in $OldFiles) {              # 지울 파일을 하나씩
    Remove-Item $File.FullName
}
```

---

## 7. 비교 연산자: 기호가 아니라 글자

`==`, `!=`, `>` 대신 **`-` + 영어 약자**를 씁니다. (`>`는 파일로 저장하는 기호로 이미 쓰이기 때문)

| PowerShell | 뜻 | 다른 언어 |
|---|---|---|
| `-eq` | 같다 (**eq**ual) | `==` |
| `-ne` | 다르다 (**n**ot **e**qual) | `!=` |
| `-gt` / `-ge` | 크다 / 크거나 같다 (**g**reater **t**han / **e**qual) | `>` / `>=` |
| `-lt` / `-le` | 작다 / 작거나 같다 (**l**ess **t**han / **e**qual) | `<` / `<=` |
| `-like` | 와일드카드에 맞는다 | `"*.dump"` |
| `-match` | 정규식에 맞는다 | Python `re.search` |
| `-and` / `-or` / `-not` | 그리고 / 또는 / 아니다 | `&&` / `\|\|` / `!` |

```powershell
if ($LASTEXITCODE -ne 0) { ... }            # 종료 코드가 0이 아니면 = 실패하면
```

- 문자열 비교는 기본으로 **대소문자를 구분하지 않습니다.** (`"A" -eq "a"` → True)

---

## 8. 외부 프로그램 실행

```powershell
& $PgDump -h $env:PGHOST -d $DbName -Fc -f $FilePath   # & : 경로(문자열)에 있는 프로그램 실행
$LASTEXITCODE                                           # 방금 실행한 외부 프로그램의 종료 코드 (0 = 성공)
$?                                                      # 방금 명령이 성공했으면 True
```

- 경로에 공백이 있으면(`C:\Program Files\...`) 그냥 쓸 수 없어서 `&`(호출 연산자)를 붙입니다.
- cmdlet의 성공 여부는 `$?`, `pg_dump.exe` 같은 외부 프로그램은 `$LASTEXITCODE`로 확인합니다.

---

## 9. 실행 정책 (Execution Policy)

Windows는 보안 때문에 기본적으로 **`.ps1` 파일 실행을 막아 둡니다.** (인터넷에서 받은 스크립트가 몰래 실행되는 것을 막기 위함)

```powershell
Get-ExecutionPolicy                                         # 지금 정책 확인 (기본: Restricted)
powershell -ExecutionPolicy Bypass -File .\auto_backup.ps1  # 이번 실행에서만 허용
```

| 정책 | 뜻 |
|---|---|
| `Restricted` | 스크립트 실행 안 됨 (Windows 기본값) |
| `RemoteSigned` | 내 PC에서 만든 건 실행, 인터넷에서 받은 건 서명이 있어야 실행 |
| `Bypass` | 아무것도 막지 않음 |

- `-ExecutionPolicy Bypass`를 실행할 때 붙이면 **이번 한 번만** 적용되고, 컴퓨터 설정은 바뀌지 않습니다.
- 작업 스케줄러에도 이 옵션을 넣어 등록했습니다.

---

## 10. 자주 겪는 함정

| 함정 | 해결 |
|---|---|
| 오류가 나도 다음 줄로 계속 진행함 | 맨 위에 `$ErrorActionPreference = "Stop"` |
| 5.1에서 한글 주석·메시지가 깨짐 | `.ps1`을 **UTF-8 with BOM**으로 저장 (VS Code 오른쪽 아래 인코딩) |
| `&&`, `\|\|`를 쓰면 오류 (5.1) | `;`로 잇거나 `A; if ($?) { B }` |
| 현재 폴더 스크립트가 실행 안 됨 | `.\auto_backup.ps1`처럼 `.\`를 붙임 |
| 화면 출력이 지저분함 | 끝에 `\| Out-Null` |
| `Set-Content`로 저장한 파일 한글이 깨짐 | `-Encoding UTF8`을 붙임 |
| `Remove-Item`이 "정말 지울까요?" 묻고 멈춤 | `-Confirm:$false` (꼭 지울 것이 맞을 때만) |

---

## 11. Bash와 비교

| 할 일 | PowerShell | Bash (Git Bash) | cmd |
|---|---|---|---|
| 목록 보기 | `Get-ChildItem` (별칭 `ls`, `dir`) | `ls` | `dir` |
| 파일 읽기 | `Get-Content` (별칭 `cat`) | `cat` | `type` |
| 복사 | `Copy-Item` (별칭 `cp`) | `cp` | `copy` |
| 지우기 | `Remove-Item` (별칭 `rm`) | `rm` | `del` |
| 거르기 | `Where-Object { $_.Name -match "x" }` | `grep x` | `findstr x` |
| 변수 | `$a = 1` | `a=1` | `set a=1` |
| 환경변수 | `$env:PATH` | `$PATH` | `%PATH%` |
| 예약 실행 | 작업 스케줄러 (`Register-ScheduledTask`) | cron | `schtasks` |
| 스크립트 파일 | `.ps1` | `.sh` | `.bat`, `.cmd` |

---

## 한 줄 정리

- **cmd**: 오래된 Windows 명령 창. 결과가 글자이고, 간단한 작업용입니다.
- **PowerShell**: 새 Windows 명령 창이자 스크립트 언어입니다. 결과가 **객체**이고, 명령이 **동사-명사**, 파이프라인 `|`으로 객체를 넘깁니다.
- 자동 백업처럼 Windows에서 **날짜·파일 정리·예약 실행**을 엮는 작업은 PowerShell이 가장 편합니다.
