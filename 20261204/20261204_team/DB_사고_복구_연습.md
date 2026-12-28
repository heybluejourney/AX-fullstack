# DB 사고 재현 및 백업 복구 연습

작성일: 2026-12-04

## 1. 목적

의도적으로 DB 사고를 일으킨 뒤 백업(`pg_dump` 결과)으로 복구하는 과정을 연습하고, 그 순서와 명령어를 기록한다.

## 2. 안전 원칙

- 원본 `community3`는 건드리지 않는다. 사고는 복제본 `community3_incident`에서만 일으킨다.
- `incident.py`는 대상 DB 이름이 `_incident`로 끝나지 않으면 실행을 거부한다.
- 연습이 끝나면 `python incident.py --drop`으로 복제본을 지운다.

## 3. 사용한 파일

| 파일 | 설명 |
|---|---|
| `community3/incident.py` | 사고 재현 스크립트 |
| `community3/backups/community3_20261204_163450.dump` | 복구에 쓴 백업 (pg_dump 커스텀 형식) |
| `community3/backups/community3_20261204_163450.sql` | 같은 시점의 평문 SQL 백업 |

## 4. 사고 시나리오 (`python incident.py --list`)

| 이름 | 사고 내용 |
|---|---|
| `delete_all` | WHERE 없는 DELETE (댓글 300개 삭제) |
| `update_all` | WHERE 없는 UPDATE (게시글 제목 전체 덮어쓰기) |
| `cascade_delete` | 유저 10명 삭제로 게시글/댓글이 CASCADE 삭제됨 |
| `drop_table` | `posts` 테이블 DROP |
| `truncate` | `TRUNCATE users CASCADE`로 연관 테이블 전부 비움 |
| `corrupt_data` | 에러 없이 조회수/이메일 오염 |
| `lock_block` | ACCESS EXCLUSIVE 락으로 다른 세션 차단 |

## 5. 복구 연습 순서

PowerShell 기준이며, 작업 폴더는 `community3`이다. 비밀번호는 `.env`에서 읽으므로 `PGPASSWORD`가 환경변수에 있어야 한다.

```powershell
cd community3
$env:PGPASSWORD = '<.env의 비밀번호>'
$PGBIN = 'C:\Program Files\PostgreSQL\18\bin'
```

### 5-1. 사고 발생
```powershell
python incident.py truncate      # 원본을 복제한 뒤 users CASCADE 비우기
```
확인 (사고 후):
```powershell
& "$PGBIN\psql.exe" -h localhost -U postgres -d community3_incident -c "select (select count(*) from users) users, (select count(*) from posts) posts, (select count(*) from comments) comments"
```

### 5-2. 백업으로 복구
```powershell
& "$PGBIN\pg_restore.exe" -h localhost -p 5432 -U postgres -d community3_incident --clean --if-exists --no-owner backups\community3_20261204_163450.dump
```
- `--clean --if-exists`: 기존 객체를 지우고 다시 만든다. 테이블이 사라진 경우에도 오류 없이 동작한다.
- `--no-owner`: 소유자 정보를 무시한다.
- 종료코드 0이면 성공이다.

### 5-3. 복구 검증
```powershell
python verify.py                                  # 원본 DB 기준 검산 (연습 DB로 하려면 PGDATABASE=community3_incident)
```
```powershell
$env:PGDATABASE='community3_incident'; python verify.py
```

### 5-4. 테이블이 사라진 사고 (`drop_table`)도 같은 방식
```powershell
python incident.py drop_table
& "$PGBIN\pg_restore.exe" -h localhost -p 5432 -U postgres -d community3_incident --clean --if-exists --no-owner backups\community3_20261204_163450.dump
```

### 5-5. 정리
```powershell
python incident.py --reset   # 사고 전 상태로 다시 복제
python incident.py --drop    # 연습 DB 삭제
```

## 6. 실제 실행 결과 (2026-12-04)

| 시나리오 | 사고 후 | 복구 후 |
|---|---|---|
| `truncate` | users 0 / posts 0 / comments 0 | users 30 / posts 300 / comments 300 |
| `drop_table` | users 30 / posts **없음** / comments 300 | users 30 / posts 300 / comments 300 |

- 두 경우 모두 `pg_restore` 종료코드는 0이었다.
- 복구 후 FK 제약은 9개였다.
- 원본 `community3`은 users 30 / posts 300 / comments 300으로 변하지 않았다.

## 7. 알아둘 점

- 복구 가능한 시점은 백업을 뜬 시점뿐이다. 그 이후 변경분은 되살릴 수 없다. 변경분까지 복구하려면 WAL 아카이빙과 PITR이 필요하다.
- `pg_restore --clean`은 대상 DB의 현재 데이터를 덮어쓴다. 운영 DB에서는 복제본이나 새 DB에 먼저 복원해서 확인한 뒤 옮긴다.
- 일부 테이블만 복구하려면 `pg_restore -t posts -d <DB> <dump>`를 쓴다. 이 경우 FK 순서와 제약을 따로 확인해야 한다.
- `.sql` 백업은 `psql -d <DB> -f backups\community3_20261204_163450.sql`로 복원한다.
- 백업은 사고를 내기 전에 미리 떠 둬야 한다. 백업 명령은 `GIT_작업_정리.md` 9장에 있다.
