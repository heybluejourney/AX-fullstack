# Git 작업 정리 (2026-12-04)

저장소: https://github.com/ysyy1002/20261204_team.git
작업 폴더: `c:\Users\rudgn\AXService\3Subject\3_4_2`

## 1. 작업 개요

1. 저장소의 `main` 브랜치를 현재 폴더에 클론
2. 나머지 4개 브랜치를 `main`에 순차 머지 (충돌 해결 + 테스트)
3. 머지한 `main`을 원격에 push
4. 완료 후 DB 백업 파일 생성

## 2. 머지 전 상태

| 브랜치 | 내용 | 마이그레이션 파일 (머지 전) |
|---|---|---|
| `main` | 시드·검산 스크립트, FastAPI, likes 테이블 | `001_add_likes.sql` |
| `feature/users-gender` | users 성별(`gender`) 컬럼 | `001_add_users_gender.sql` |
| `kkh` | 게시글 카테고리(`posts_category`) | `001_add_posts_category.sql` |
| `feature/post-reports` | 게시글 신고 API, 마이그레이션 실행기 | `002_add_post_reports.sql` |
| `bora` | 댓글 숨김(soft delete) | `bora_comments_soft_delete.sql` (번호 없음) |

### 사전 분석에서 확인한 문제

- 모든 브랜치가 `main.py`, `schema.sql`, `schemas.py`, `README.md`, `verify.py`, `seed.py`, `test_api.py`를 함께 수정해서 어느 순서로 합쳐도 충돌이 남.
- `migrate.py`는 `main`에 이미 있는데 세 브랜치가 각자 새로 만들어 add/add 충돌.
- 마이그레이션 번호 `001`이 3개 중복, `bora`는 번호 없음. 실행기가 `sorted(glob("*.sql"))`로 적용하므로 번호 정리가 필요.

## 3. 머지 순서와 결과

변경이 작고 독립적인 것부터 합치고, 매 단계마다 `test_api.py`와 `verify.py`를 돌려 확인했습니다.

| 순서 | 브랜치 | 머지 커밋 | 충돌 파일 | 테스트 결과 |
|---|---|---|---|---|
| 1 | `feature/users-gender` | `a40a7bf` | `README.md`, `migrate.py` | API 32/32, 검산 26/26 |
| 2 | `kkh` | `9b4ee7e` | `README.md`, `main.py`, `migrate.py`, `schema.sql`, `seed.py`, `verify.py` | API 54/54, 검산 28/28 |
| 3 | `feature/post-reports` | `f66f89a` | `README.md`, `main.py`, `migrate.py`, `seed.py`, `test_api.py`, `verify.py` | API 74/74, 검산 31/31 |
| 4 | `bora` | `bd4a4dd` | `README.md`, `main.py`, `schema.sql`, `test_api.py`, `verify.py` | API 92/92, 검산 35/35 |

### 단계별 충돌 해결 방침

**1. users-gender**
- `migrate.py`: `main` 버전 유지.
- `README.md`: 양쪽 내용 합침.
- 검산이 24개에서 26개로 늘어 `test_api.py`의 기대값을 `24/24`에서 `26/26`으로 수정.

**2. kkh**
- `migrate.py`: `main` 버전 유지.
- `main.py`: `schemas` import에 카테고리와 좋아요 항목을 모두 포함.
- `schema.sql`: `likes`와 `posts_category`를 모두 유지.
- `seed.py`: 카테고리 시드를 먼저 넣고, users에는 `gender`를 함께 입력.
- `verify.py`: 검산 번호 정리 (5 카테고리, 6 재현성, 7 지문, 8 성별).
- 마이그레이션 파일명을 `001_add_posts_category.sql`에서 `002_add_posts_category.sql`로 변경.
- 검산 28개에 맞춰 `test_api.py` 기대값을 `28/28`로 수정.

**3. post-reports**
- `migrate.py`: 이 브랜치의 `db.apply_migrations` 사용 버전을 채택. `main`의 기존 버전은 같은 로직을 중복해서 갖고 있었고, 이력 컬럼도 달랐음 (`name`에서 `version`으로).
- `schema.sql` 맨 위에서 신고 테이블과 `schema_migrations`를 DROP하고, 스키마 적용 뒤 마이그레이션을 전부 적용하는 구조(`apply_schema`)를 그대로 사용.
- `main.py`, `seed.py`, `verify.py`, `test_api.py`, `README.md`: 양쪽 기능을 모두 유지. 검산 9번(마이그레이션) 추가.
- 마이그레이션 파일명을 `002_add_post_reports.sql`에서 `003_add_post_reports.sql`로 변경.

**4. bora**
- `main.py`: 신고 API와 댓글 복구 API(`POST /comments/{id}/restore`) 모두 유지.
- `verify.py`: 검산 10번(댓글 숨김) 추가.
- `test_api.py`: 카테고리, 신고, 댓글 숨김/복구 테스트를 모두 유지. `/stats` 기대값은 `bora`가 바꾼 형태(전체/보이는/숨김)로 통일. `/verify` 항목 수 기대값은 35.
- 마이그레이션 파일명을 `bora_comments_soft_delete.sql`에서 `004_add_comments_soft_delete.sql`로 변경.

## 4. 최종 마이그레이션 순서

1. `001_add_likes`
2. `001_add_users_gender`
3. `002_add_posts_category`
4. `003_add_post_reports`
5. `004_add_comments_soft_delete`

## 5. push

- `git push origin main`: `bce432e`에서 `bd4a4dd`로 반영. (로컬 `main`이 원격보다 9커밋 앞선 상태였음)
- push 전 `git fetch`로 원격에 새 커밋이 없음을 확인함.

## 6. DB 백업

- 위치: `community3/backups/` (`community3/.gitignore`에 `backups/`가 등록되어 있어 git에는 올라가지 않음)
- `community3_20261204_163450.dump` (PostgreSQL 커스텀 형식, `pg_restore`로 복원)
- `community3_20261204_163450.sql` (평문 SQL)
- 복원 예시:
  ```powershell
  pg_restore -U postgres -d community3 --clean --if-exists backups\community3_20261204_163450.dump
  ```

## 7. 작업 중 겪은 문제와 해결

| 문제 | 원인 | 해결 |
|---|---|---|
| `git checkout main && git pull` 실행 오류 | PowerShell 5.1은 `&&` 미지원 | `;`로 구분하거나 한 줄씩 실행 |
| `verify.py`, `test_api.py`가 `no password supplied`로 실패 | `community3/.env`가 없음 (git에 올라가지 않는 파일) | `.env`를 만들어 PG 접속 정보 입력 |
| `verify.py`가 `gender 칼럼 없음`으로 실패 | DB가 옛 스키마 | `seed.py`(또는 `test_api.py`의 재시드)로 DB 갱신 |
| 머지 후 `/verify 26/26 기대, 28/28 실제` 식의 실패 | 머지로 검산 항목이 늘었는데 테스트 기대값이 고정 | 단계마다 기대값 갱신 |
| README 앞에 BOM이 붙음 | PowerShell `Set-Content -Encoding UTF8` | BOM 제거, 이후 BOM 없는 UTF-8로 저장 |

## 8. 알아둘 점

- **`schema_migrations` 구조 변경:** 컬럼이 `name`(파일명)에서 `version`(확장자 없는 이름)으로 바뀌었습니다. 예전 `main`의 `migrate.py`로 마이그레이션을 적용해 둔 DB는 `python seed.py`로 다시 만들어야 합니다.
- **`001_` 번호 중복:** `001_add_likes`와 `001_add_users_gender`가 아직 같은 번호입니다. 알파벳순으로 정상 적용되어 동작에는 문제가 없습니다. 정리하려면 이미 적용한 DB의 이력 이름과 어긋나지 않게 한꺼번에 바꿔야 합니다.
- **팀원 안내:** 다른 브랜치를 쓰는 팀원은 `main`을 받아 반영해야 합니다. 이미 머지된 4개 원격 브랜치(`bora`, `feature/post-reports`, `feature/users-gender`, `kkh`)는 삭제하지 않고 그대로 남겨 두었습니다.

## 9. 사용한 명령어 (순서대로)

PowerShell 5.1 기준입니다. `&&` 대신 `;`를 쓰거나 한 줄씩 실행하세요.

### 9-1. 클론

```powershell
git clone --branch main https://github.com/ysyy1002/20261204_team.git .
git status -sb
git log --oneline -3
```

### 9-2. 사전 분석 (저장소를 변경하지 않음)

```powershell
git fetch --all --prune                                  # 원격 브랜치 최신화
git branch -r                                            # 원격 브랜치 목록
git log --graph --oneline --all --decorate -40           # 브랜치 갈라진 구조 확인
git diff --stat --name-status origin/main...origin/<브랜치>   # 브랜치별 변경 파일
git ls-files                                             # main 추적 파일 목록
git ls-tree -r origin/<브랜치> --name-only community3/migrations   # 브랜치별 마이그레이션 파일

# 두 브랜치를 합쳤을 때 충돌 파일을 미리 시뮬레이션 (작업 트리를 건드리지 않음)
git merge-tree --write-tree --name-only origin/<브랜치A> origin/<브랜치B>
```

### 9-3. 머지 (브랜치마다 반복)

머지 순서: `feature/users-gender` → `kkh` → `feature/post-reports` → `bora`

```powershell
git checkout main
git pull
git merge origin/<브랜치>            # 충돌이 나면 아래 9-4로
git status -sb                       # UU / AA 로 표시된 파일이 충돌 파일
```

### 9-4. 충돌 해결

```powershell
# 충돌 표식이 남은 파일 찾기
Select-String -Path *.py,*.sql,README.md -Pattern '^(<<<<<<<|=======$|>>>>>>>)'

# 한쪽 버전을 통째로 채택할 때
git checkout --ours migrate.py        # 현재 브랜치(main) 쪽 (users-gender, kkh 머지 때)
git checkout --theirs migrate.py      # 머지하려는 브랜치 쪽 (post-reports 머지 때)

# 충돌 내용 보기
git diff <파일>                        # 충돌 구간만 표시

# 마이그레이션 파일명 번호 정리 (이력 보존을 위해 git mv 사용)
git mv migrations/001_add_posts_category.sql migrations/002_add_posts_category.sql
git mv migrations/002_add_post_reports.sql   migrations/003_add_post_reports.sql
git mv migrations/bora_comments_soft_delete.sql migrations/004_add_comments_soft_delete.sql
```

양쪽 기능을 모두 살려야 하는 파일(`main.py`, `schema.sql`, `seed.py`, `verify.py`, `test_api.py`, `README.md`)은 에디터에서 `<<<<<<<`, `=======`, `>>>>>>>` 표식을 지우고 두 쪽 내용을 합쳤습니다.

### 9-5. 테스트

저장소 루트에서 실행했습니다. `community3/.env`에 PostgreSQL 접속 정보가 있어야 합니다.

```powershell
python community3\verify.py        # 검산 (DB 현재 상태를 검사)
python community3\test_api.py      # API 테스트 (시작 시 seed.py 로 DB 초기화, 끝나면 복구)
python community3\migrate.py       # 미적용 마이그레이션만 적용 (이미 최신이면 "적용할 마이그레이션 없음")
```

DB가 옛 스키마이면 `verify.py`가 컬럼 오류로 실패합니다. 이때는 `python community3\seed.py` 또는 `test_api.py`가 DB를 새 스키마로 다시 만듭니다.

### 9-6. 머지 커밋

```powershell
git add -A .
git status -sb
git commit -m "Merge branch '<브랜치>' (...)"
git log --oneline -3
```

커밋 메시지 끝에는 `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` 줄을 붙였습니다.

### 9-7. push

```powershell
git fetch origin                   # 원격에 새 커밋이 없는지 확인
git status -sb                     # main...origin/main [ahead 9]
git push origin main
```

### 9-8. DB 백업

```powershell
# community3\.env 값을 환경변수(PGHOST, PGPORT, PGUSER, PGPASSWORD)로 읽은 뒤 실행
New-Item -ItemType Directory -Force backups
& 'C:\Program Files\PostgreSQL\18\bin\pg_dump.exe' -h localhost -p 5432 -U postgres -d community3 -F c -f backups\community3_<시각>.dump
& 'C:\Program Files\PostgreSQL\18\bin\pg_dump.exe' -h localhost -p 5432 -U postgres -d community3 --encoding=UTF8 --no-owner -f backups\community3_<시각>.sql
```

### 9-9. 참고: 자주 쓰는 보조 명령

```powershell
git merge --abort                  # 머지를 취소하고 머지 전 상태로 되돌림
git diff --name-only --diff-filter=U   # 아직 해결 안 된 충돌 파일만 표시
git log --oneline --graph -12      # 머지 결과 히스토리 확인
```

## 10. 최종 상태

- 로컬 `main`과 `origin/main` 일치 (`bd4a4dd`)
- 테스트: `test_api.py` 92/92, `verify.py` 35/35 통과
