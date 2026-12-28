# PostgreSQL 백업 4가지 방법

오늘 만든 `community` DB(더미 데이터: 유저 5 · 게시물 40 · 댓글 50)를 예로 들어 정리합니다.

| # | 방법 | 단위 | 방식 | 서버 중지 |
|---|---|---|---|---|
| 1 | `pg_dump` | DB 1개 | 논리 백업 (SQL·덤프 파일) | 불필요 |
| 2 | `pg_dumpall` | 서버 전체 + 계정 | 논리 백업 (SQL) | 불필요 |
| 3 | 파일 시스템 복사 | 서버 전체 | 물리 백업 (data 폴더 통째로) | **필요** |
| 4 | `pg_basebackup` + WAL 보관 (PITR) | 서버 전체 | 물리 백업 + 변경 기록 | 불필요 |

- **논리 백업**: 데이터를 `CREATE TABLE ...`, `COPY ...` 같은 **SQL 형태로 꺼내** 저장합니다. 내용을 읽을 수 있고, PostgreSQL 버전이 달라도 복원됩니다.
- **물리 백업**: DB가 디스크에 저장한 **파일 자체를 복사**합니다. 빠르지만 같은 주 버전에서만 복원됩니다.

> 위 표는 논리 2가지(1·2) + 물리 2가지(3·4)입니다. 방식별 전체 정리는 **5장(논리 백업 상세: `pg_dump`, `pg_dumpall`, `COPY`, 논리 복제)**과 **6장(물리 백업 상세: 콜드, 스냅샷, `pg_basebackup`, 수동 온라인, PITR, 전용 도구)**에 있습니다.

---

## 0. 준비

### 0-1. 도구 위치

`pg_dump`, `psql` 같은 도구는 PostgreSQL 설치 폴더에 있습니다. 이 PC에서는 PATH에 잡혀 있지 않으니, 터미널을 열 때마다 아래처럼 잠깐 추가합니다.

```powershell
# PowerShell (현재 터미널 창에서만 유효)
$env:Path += ";C:\Program Files\PostgreSQL\19\bin"
pg_dump --version      # 버전이 나오면 준비 완료
```

```bash
# Git Bash
export PATH="$PATH:/c/Program Files/PostgreSQL/19/bin"
```

### 0-2. 비밀번호

명령을 실행하면 비밀번호를 물어봅니다. 매번 입력하기 싫으면 **현재 터미널에서만** 환경변수로 넣어 둡니다. (파일에 적어서 커밋하지 마세요)

```powershell
$env:PGPASSWORD = "비밀번호"
```

### 0-3. 더미 데이터 상태로 맞추기

```bash
cd 20261204
python -m app.dummy     # 언제 실행해도 똑같은 유저 5 · 게시물 40 · 댓글 50
```

### 0-4. 건수 확인 SQL (백업 전후 비교용)

```sql
SELECT (SELECT count(*) FROM community.users)    AS users,
       (SELECT count(*) FROM community.posts)    AS posts,
       (SELECT count(*) FROM community.comments) AS comments;
-- users 5 | posts 40 | comments 50
```

```bash
psql -U postgres -d community -c "SELECT (SELECT count(*) FROM community.users) u, (SELECT count(*) FROM community.posts) p, (SELECT count(*) FROM community.comments) c;"
```

---

## 1. `pg_dump`: DB 하나를 파일로 내보내기 (가장 많이 씀)

DB 안의 테이블 구조와 데이터를 **SQL 문이나 압축 덤프 파일**로 저장합니다.
서버가 돌아가는 중에도 실행할 수 있고, 실행을 시작한 순간 기준으로 일관된 백업이 나옵니다.

### 백업

```bash
# ① 일반 SQL 파일 (.sql): 메모장으로 열어 볼 수 있음
pg_dump -U postgres -h localhost -d community -f community_backup.sql

# ② 커스텀 형식 (-Fc): 압축되고, 복원할 때 테이블을 골라 되살릴 수 있음 ← 실무 추천
pg_dump -U postgres -h localhost -d community -Fc -f community_backup.dump
```

| 옵션 | 뜻 |
|---|---|
| `-U postgres` | 접속할 사용자 |
| `-h localhost` | 서버 주소 |
| `-d community` | 백업할 DB |
| `-f 파일명` | 저장할 파일 |
| `-Fc` | **F**ormat **c**ustom: 압축된 PostgreSQL 전용 형식 (`pg_restore`로 복원) |

### 출력 형식 4가지 (`-F` 옵션)

`-F`(**F**ormat) 뒤의 글자 하나로 백업 파일의 모양을 정합니다.

| 형식 | 옵션 | 결과물 | 압축 | 복원 도구 | 골라서 복원 | 병렬(`-j`) |
|---|---|---|---|---|---|---|
| plain (기본값) | `-Fp` | `.sql` 텍스트 파일 1개 | ✗ (기본) | `psql -f` | ✗ | ✗ |
| custom | `-Fc` | 전용 형식 파일 1개 | ○ | `pg_restore` | ○ | 복원만 ○ |
| directory | `-Fd` | **폴더** (테이블마다 파일 1개) | ○ | `pg_restore` | ○ | 백업·복원 모두 ○ |
| tar | `-Ft` | `.tar` 묶음 파일 1개 | ✗ | `pg_restore` | ○ | ✗ |

```bash
# ① plain : 사람이 읽을 수 있는 SQL. 메모장으로 열어 보거나 일부만 잘라 쓰기 좋다
pg_dump -U postgres -d community -Fp -f community.sql
psql    -U postgres -d community_restore -f community.sql

# ② custom : 압축 + 골라서 복원. 파일 1개라 보관·전송이 편하다 ← 일반적인 추천
pg_dump    -U postgres -d community -Fc -f community.dump
pg_restore -U postgres -d community_restore community.dump

# ③ directory : 폴더로 저장. -j 4 = 작업 4개를 동시에 → 큰 DB를 빠르게 백업·복원
pg_dump    -U postgres -d community -Fd -j 4 -f community_dir
pg_restore -U postgres -d community_restore -j 4 community_dir

# ④ tar : 표준 tar 묶음. 다른 도구(tar, 7-Zip)로 열어 볼 수 있다
pg_dump    -U postgres -d community -Ft -f community.tar
pg_restore -U postgres -d community_restore community.tar
```

- `-j`(jobs)는 작업을 몇 개 동시에 돌릴지 정합니다. 테이블이 여러 개이고 DB가 클 때 효과가 있습니다.
- `pg_restore`는 **형식을 알아서 알아봅니다.** 그래서 ②③④는 복원 명령 모양이 같습니다.
- plain 형식은 `pg_restore`로 복원할 수 없고, `psql`로 SQL을 "실행"해서 복원합니다.
- tar 형식은 압축이 안 되고, 테이블 하나의 데이터가 8GB를 넘으면 저장할 수 없습니다. 큰 DB라면 custom이나 directory를 씁니다.

**어떤 형식을 고를까?**

| 상황 | 형식 |
|---|---|
| 내용을 눈으로 확인하거나, 다른 DB(MySQL 등)로 옮기려고 SQL을 손볼 때 | **plain** |
| 보통의 백업 (파일 1개, 압축, 골라서 복원) | **custom** ← 이 문서의 실습에서 쓴 형식 |
| 수십 GB 이상의 큰 DB를 빠르게 | **directory** + `-j` |
| tar 묶음이 꼭 필요할 때 (다른 도구와 호환) | **tar** |

### 일부만 백업

```bash
pg_dump -U postgres -d community -n community -Fc -f only_schema.dump        # community 스키마만 (-n: schema)
pg_dump -U postgres -d community -t community.users -Fc -f only_users.dump   # users 테이블만 (-t: table)
pg_dump -U postgres -d community --schema-only -f structure.sql              # 구조만 (데이터 없이)
pg_dump -U postgres -d community --data-only   -f data.sql                   # 데이터만 (구조 없이)
```

### 복원

```bash
# 복원할 빈 DB 만들기
createdb -U postgres community_restore

# .sql 파일은 psql 로 "실행"
psql -U postgres -d community_restore -f community_backup.sql

# .dump 파일은 pg_restore 로
pg_restore -U postgres -d community_restore community_backup.dump
pg_restore -U postgres -d community_restore -t users community_backup.dump   # users 테이블만 복원
pg_restore -l community_backup.dump                                          # 덤프 안에 뭐가 들었는지 목록 보기
```

- **장점**: 쉽고 파일이 작습니다. 버전이 달라도 복원되며, 테이블 단위로 골라 쓸 수 있습니다.
- **단점**: DB가 크면 느리고, **백업한 순간으로만** 되돌릴 수 있습니다. 로그인 계정(role)과 권한은 빠집니다.

---

## 2. `pg_dumpall`: 서버 전체 + 계정·권한

서버에 있는 **모든 DB**(`budongsan`, `crawling`, `community`, `techmarket` …)와 **계정·권한**을 한꺼번에 SQL로 저장합니다.

### 백업

```bash
pg_dumpall -U postgres -h localhost -f all_backup.sql

# 계정·권한만 (실무 조합: globals 는 pg_dumpall, DB 는 각각 pg_dump -Fc)
pg_dumpall -U postgres --globals-only -f globals.sql
```

### 복원

```bash
psql -U postgres -d postgres -f all_backup.sql
```

- **장점**: 서버 하나를 통째로 다른 PC로 옮길 때 편합니다.
- **단점**: 출력이 SQL 형식 하나뿐이라 테이블을 골라 복원할 수 없고, 모든 DB를 다 저장하므로 느립니다.

---

## 3. 파일 시스템 복사: data 폴더를 통째로 복사

PostgreSQL이 실제로 데이터를 저장하는 **data 폴더**를 복사합니다.
서버가 켜진 채로 복사하면 쓰는 도중의 파일이 복사되어 **깨질 수 있으므로 반드시 서버를 멈추고** 합니다.

### 백업

```powershell
# 관리자 권한 PowerShell
# 서비스 이름은 services.msc 또는 Get-Service *postgres* 로 확인 (예: postgresql-x64-19)
Stop-Service postgresql-x64-19
Copy-Item "C:\Program Files\PostgreSQL\19\data" "D:\pg_backup\data_20261204" -Recurse
Start-Service postgresql-x64-19
```

> data 폴더 위치는 `psql -U postgres -c "SHOW data_directory;"`로 확인할 수 있습니다.

### 복원

서버를 멈추고 → 현재 data 폴더를 다른 이름으로 옮기고 → 백업본을 data 자리에 복사한 뒤 → 서버를 켭니다.

- **장점**: 큰 DB도 빠르게 복사됩니다. 설정 파일까지 함께 보관됩니다.
- **단점**: 백업하는 동안 **서비스가 멈춥니다.** 같은 주 버전에서만 복원되고, DB 하나만 골라 백업할 수 없습니다.

---

## 4. `pg_basebackup` + WAL 보관: 원하는 시점으로 되돌리기 (PITR)

PostgreSQL은 모든 변경을 데이터 파일에 쓰기 전에 **WAL(Write-Ahead Log, 변경 기록 파일)**에 먼저 기록합니다.

- **① 기준 백업** (`pg_basebackup`): 어느 시점의 data 폴더 전체
- **② 그 뒤의 WAL**: 기준 백업 이후에 일어난 모든 변경

이 둘을 함께 보관하면 기준 백업에 WAL을 원하는 시각까지만 다시 적용해서 **"오늘 10시 25분, 실수로 DELETE 하기 직전"** 같은 시점으로 복원할 수 있습니다.
이것을 **PITR (Point-In-Time Recovery, 특정 시점 복구)**이라고 합니다.

### ① WAL 보관 설정 (`postgresql.conf`, 설정 후 서버 재시작)

```ini
wal_level = replica                                     # 복구에 필요한 만큼 WAL 기록
archive_mode = on                                       # WAL 보관 켜기
archive_command = 'copy "%p" "D:\\pg_backup\\wal\\%f"'  # WAL 파일이 다 차면 이 폴더로 복사
                                                        #   %p: WAL 파일 경로, %f: 파일 이름
```

### ② 기준 백업 (서버를 켠 채로)

```bash
# -D: 저장 폴더, -Ft: tar 파일로, -z: 압축, -P: 진행률 표시
# -X stream: 백업하는 동안 생긴 WAL 도 함께 받아서 이 백업만으로도 복원 가능하게
pg_basebackup -U postgres -h localhost -D D:/pg_backup/base_20261204 -Ft -z -P -X stream
```

### ③ 복원 (예: 2026-12-04 10:25 시점으로)

1. 서버를 멈추고, 기준 백업을 data 폴더에 풉니다.
2. `postgresql.conf`에 아래 두 줄을 넣습니다.
   ```ini
   restore_command = 'copy "D:\\pg_backup\\wal\\%f" "%p"'   # 보관해 둔 WAL 을 가져오는 방법
   recovery_target_time = '2026-12-04 10:25:00'             # 여기까지만 적용
   ```
3. data 폴더에 **빈 파일 `recovery.signal`**을 만들고 서버를 켭니다. 서버가 WAL을 그 시각까지 다시 적용합니다.

- **장점**: 데이터 손실을 거의 0까지 줄일 수 있고, 서비스를 멈추지 않습니다. 운영 서버의 표준 방식입니다.
- **단점**: 설정이 복잡하고, WAL이 계속 쌓이므로 보관 공간과 정리 정책이 필요합니다.

---

## 5. 논리 백업 방법 상세

위의 1장·2장은 논리 백업의 대표 두 가지입니다. 논리 백업을 **도구별로 모두** 정리하면 다음과 같습니다.

논리 백업의 공통 특징
- 파일 자체가 아니라 **SQL이나 행(row) 단위의 내용**으로 꺼냅니다.
- **DB · 스키마 · 테이블 단위**로 골라서 할 수 있습니다.
- PostgreSQL **버전이 달라도** 복원됩니다 (예: 16 → 19 업그레이드에 사용).
- 데이터를 SQL로 바꾸는 과정이 있어서, DB가 크면 물리 백업보다 느립니다.

### 5-1. `pg_dump`: DB 하나를 통째로 → 명령은 **1장**

- **들어가는 것**: 스키마, 테이블, 데이터, 인덱스, 제약조건(PK·FK), 시퀀스(자동 증가 번호) 현재 값
- **빠지는 것**: 로그인 계정(role), 다른 DB
- **용도**: DB 하나 보관, 다른 서버·다른 버전으로 옮기기

### 5-2. `pg_dumpall`: 서버 전체 + 계정 → 명령은 **2장**

- **들어가는 것**: 서버의 모든 DB(`budongsan`, `crawling`, `community`, `techmarket`) + `CREATE ROLE ...` 같은 계정·권한
- **용도**: 서버 이사. 계정만 필요하면 `--globals-only`

### 5-3. `COPY` / `\copy`: 테이블·쿼리 결과를 CSV로

DB 전체가 아니라 **테이블 하나나 쿼리 결과**를 CSV 같은 파일로 내보내고 다시 불러옵니다.
**구조(CREATE TABLE)는 저장하지 않고 데이터만** 저장합니다.

```sql
-- 내보내기 (psql 에서 실행)
\copy community.posts TO 'posts.csv' WITH (FORMAT csv, HEADER)

-- 쿼리 결과만 내보내기 : 최근 7일 게시물
\copy (SELECT * FROM community.posts WHERE created_at >= now() - interval '7 days') TO 'recent_posts.csv' WITH (FORMAT csv, HEADER)

-- 다시 불러오기 (테이블이 미리 있어야 함)
\copy community.posts FROM 'posts.csv' WITH (FORMAT csv, HEADER)
```

| 옵션 | 뜻 |
|---|---|
| `TO '파일'` / `FROM '파일'` | 내보내기 / 불러오기 |
| `FORMAT csv` | 쉼표로 구분한 CSV 형식 (기본값은 탭 구분 text) |
| `HEADER` | 첫 줄에 컬럼 이름을 쓴다(내보낼 때) / 첫 줄을 건너뛴다(불러올 때) |

| | `COPY` (SQL 명령) | `\copy` (psql 명령) |
|---|---|---|
| 파일 위치 | **DB 서버** 컴퓨터 | **내 컴퓨터** (psql을 실행한 곳) |
| 권한 | 슈퍼유저 또는 `pg_write_server_files` / `pg_read_server_files` 권한 필요 | 그 테이블을 읽고 쓸 권한만 있으면 됨 |

- CSV라서 **엑셀이나 pandas로 바로** 열 수 있습니다. 부분 백업이나 다른 시스템으로 데이터를 넘길 때 좋습니다.
- **외래키 순서**를 지켜야 합니다. 불러올 때 `users → posts → comments` 순서로 해야 하고, 거꾸로 하면 FK 오류가 납니다.
- 참고: `pg_dump`도 내부에서는 이 `COPY`로 데이터를 꺼냅니다 (plain 형식 `.sql` 파일을 열어 보면 `COPY ... FROM stdin;`이 보입니다).

### 5-4. 논리 복제 (logical replication): 변경을 계속 흘려보내기

한 번 저장하고 끝나는 방식이 아니라, **INSERT · UPDATE · DELETE가 일어날 때마다** 그 변경을 행 단위로 다른 DB에 계속 보냅니다.

```sql
-- ① 원본 DB(community)에서 : "이 테이블들의 변경을 내보낸다"
--    (postgresql.conf 에 wal_level = logical 설정 후 서버 재시작 필요)
CREATE PUBLICATION community_pub
    FOR TABLE community.users, community.posts, community.comments;

-- ② 사본 DB에서 : 같은 구조의 테이블을 먼저 만들어 두고 구독
CREATE SUBSCRIPTION community_sub
    CONNECTION 'host=localhost dbname=community user=postgres password=...'
    PUBLICATION community_pub;
```

```bash
# (또는) 변경 내용을 파일로 계속 받아 적기 : 슬롯(받는 위치 기록)을 만들고 받기 시작
pg_recvlogical -U postgres -d community --slot=backup_slot --create-slot -P test_decoding
pg_recvlogical -U postgres -d community --slot=backup_slot --start -f changes.log
```

| 용어 | 뜻 |
|---|---|
| PUBLICATION (발행) | 원본에서 "어떤 테이블의 변경을 내보낼지" 정한 목록 |
| SUBSCRIPTION (구독) | 사본에서 "어느 발행을 받아 올지" 정한 연결 |
| 복제 슬롯 (slot) | 받는 쪽이 어디까지 받았는지 원본이 기억해 두는 표시. 받는 쪽이 멈추면 WAL이 쌓이므로 안 쓰는 슬롯은 지워야 함 |

- 테이블을 골라 복제할 수 있고 **PostgreSQL 버전이 달라도** 됩니다. → 무중단 버전 업그레이드에 많이 씁니다.
- **구조 변경(`ALTER TABLE` 등)은 복제되지 않습니다.** 사본에도 직접 해 줘야 합니다.

> ⚠️ **엄밀히는 백업이 아닙니다.**
> 원본에서 `DELETE FROM comments`를 실수하면 사본에서도 **바로 같이 지워집니다.**
> 오늘 댓글 50개를 지웠다가 `pg_dump` 백업으로 되살린 것 같은 복구는 할 수 없습니다.
> 실시간 사본·데이터 이전용으로 쓰고, 백업은 5-1 ~ 5-3으로 따로 합니다.

### 5-5. 논리 백업 비교

| | 5-1. `pg_dump` | 5-2. `pg_dumpall` | 5-3. `COPY` / `\copy` | 5-4. 논리 복제 |
|---|---|---|---|---|
| 단위 | DB 1개 | 서버 전체 | 테이블 · 쿼리 결과 | 테이블 (지정) |
| 구조 포함 | ○ | ○ | ✗ (데이터만) | ✗ (데이터 변경만) |
| 계정 · 권한 | ✗ | ○ | ✗ | ✗ |
| 시점 | 실행한 순간 | 실행한 순간 | 실행한 순간 | **실시간 계속** |
| 실수 되돌리기 | ○ | ○ | ○ | ✗ (실수도 복제됨) |
| 주 용도 | 일반 백업 | 서버 이사 | 부분 백업 · 데이터 교환 | 실시간 사본 · 버전 이전 |

---

## 6. 물리 백업 방법 상세

위의 3장·4장은 물리 백업의 대표 두 가지입니다. 물리 백업을 **방식별로 모두** 정리하면 다음과 같습니다.

물리 백업의 공통 특징
- SQL로 꺼내지 않고 **data 폴더의 파일 자체**를 복사합니다.
- **서버 전체(모든 DB)** 단위입니다. `community` DB 하나만 골라서 할 수 없습니다.
- 복원하려면 **PostgreSQL 주 버전(19)과 운영체제가 같아야** 합니다.
- DB가 커도 빠릅니다 (SQL로 바꾸는 과정이 없음).

### 6-1. 콜드 백업: 서버를 멈추고 복사 (오프라인) → 명령은 **3장**

"차갑다(cold)"는 이름처럼 **서버가 꺼진 상태**에서 data 폴더를 복사합니다. 가장 단순하고 확실하지만, 백업하는 동안 서비스가 멈춥니다.

### 6-2. 스냅샷 백업: 디스크·VM 스냅샷 (온라인)

디스크나 가상 머신의 **"순간 사진"** 기능으로 서버를 켠 채 data 폴더를 저장합니다.
(Windows VSS, Linux LVM·ZFS, 클라우드 디스크 스냅샷, VM 스냅샷 등)

- 스냅샷은 **"그 순간 전원이 나간 상태"**와 같습니다. 복원하면 PostgreSQL이 켜지면서 WAL로 스스로 복구(crash recovery)해서 정상 상태로 돌아옵니다.
- **조건**: data 폴더와 WAL(`pg_wal` 폴더)이 **같은 디스크에 있고 한 번에** 찍혀야 합니다. 여러 디스크에 나뉘어 있으면 각각 찍힌 시각이 달라져서 복원이 깨질 수 있습니다.

### 6-3. `pg_basebackup`: 온라인 기준 백업 → 명령은 **4장 ②**

서버를 켠 채로 **PostgreSQL이 직접** data 폴더 전체를 복사해 줍니다.

- 복제 권한(`REPLICATION`)이 있는 계정으로 접속해야 합니다 (`postgres` 슈퍼유저는 기본으로 가능).

### 6-4. 수동 온라인 백업: `pg_backup_start()` / `pg_backup_stop()`

`pg_basebackup`이 내부에서 하는 일을 **손으로** 하는 방식입니다. 복사 도구를 직접 고르고 싶을 때(스토리지 복제, robocopy 등) 씁니다.

```sql
SELECT pg_backup_start('backup_20261204');   -- ① "지금부터 백업 중" 표시
-- ② (이 사이에 다른 도구로 data 폴더 복사)
SELECT * FROM pg_backup_stop();               -- ③ 종료. 돌려주는 backup_label 내용을 백업본에 같이 저장해야 함
```

- 함수 이름은 PostgreSQL 15부터 이 이름입니다. 14 이하는 `pg_start_backup()` / `pg_stop_backup()`입니다.
- ①과 ③은 **같은 접속(세션)** 안에서 실행해야 합니다. 접속이 끊기면 백업이 자동으로 취소됩니다.
- 순서가 하나라도 틀리면 복원할 수 없는 백업이 되므로, 보통은 6-3이나 6-6을 씁니다.

### 6-5. 연속 아카이빙 + PITR: 기준 백업 + WAL 보관 → 설정·복원은 **4장**

6-2·6-3·6-4 중 하나로 만든 **기준 백업**에 그 뒤의 WAL을 이어 붙여, 원하는 시각까지만 다시 적용합니다.

```
기준 백업 (12/04 09:00)  +  WAL 09:00 ─ 09:30 ─ 10:00 ─ 10:25 ─ ✂ ─ 10:30 (실수로 DELETE)
                                                          ▲
                                       recovery_target_time = '10:25' 까지만 다시 적용
```

물리 백업 중 **특정 시점 복원(PITR)이 되는 유일한 방식**입니다. 다른 방식은 백업한 순간으로만 돌아갑니다.

### 6-6. 전용 백업 도구: pgBackRest, Barman

6-3 ~ 6-5를 자동으로 해 주는 외부 도구입니다. 운영 서버에서 많이 씁니다.

| 기능 | 설명 |
|---|---|
| 전체 / 증분 백업 | 처음엔 전체, 그다음부터는 **바뀐 파일만** 백업 → 빠르고 공간 절약 |
| 압축 · 병렬 처리 | 큰 DB도 빠르게 |
| 보관 기간 관리 | "최근 7일치만 보관"처럼 오래된 백업·WAL 자동 정리 |
| 백업 검증 | 백업 파일이 깨지지 않았는지 확인 |

### 6-7. 물리 백업 비교

| 방법 | 서버 켠 채로 | 특정 시점 복원 | 난이도 |
|---|---|---|---|
| 6-1. 콜드 백업 | ✗ | ✗ | 쉬움 |
| 6-2. 스냅샷 | ○ | △ (WAL 보관 함께 쓰면 ○) | 보통 |
| 6-3. `pg_basebackup` | ○ | △ (WAL 보관 함께 쓰면 ○) | 쉬움 |
| 6-4. 수동 `pg_backup_start/stop` | ○ | △ (WAL 보관 함께 쓰면 ○) | 어려움 |
| 6-5. 기준 백업 + WAL (PITR) | ○ | **○** | 어려움 |
| 6-6. pgBackRest / Barman | ○ | **○** | 보통 (도구 설치 필요) |

> ⚠️ **복제 서버(standby, replica)는 백업이 아닙니다.**
> 원본의 실시간 사본이라서, 원본에서 `DELETE`를 실수하면 복제본에서도 **바로 같이 지워집니다.**
> 복제는 "서버 고장 대비", 백업은 "데이터 실수·손상 대비"로 목적이 다릅니다.

---

## 언제 무엇을 쓰나

| 상황 | 추천 |
|---|---|
| 실습 DB 하나 저장, 다른 PC로 옮기기 | **1. `pg_dump -Fc`** |
| 서버 전체(모든 DB + 계정) 이사 | **2. `pg_dumpall`** (또는 `--globals-only` + DB별 `pg_dump`) |
| 큰 DB를 잠깐 멈추고 통째로 보관 | **3. 파일 시스템 복사** |
| 운영 서비스, 실수 직전으로 되돌리기 | **4. `pg_basebackup` + WAL (PITR)** |

---

## 실습: `pg_dump`로 백업 → 사고 → 복원

0장 준비를 마친 상태에서 순서대로 따라 합니다.

```bash
# 1) 현재 건수 확인 → 5 / 40 / 50
psql -U postgres -d community -c "SELECT (SELECT count(*) FROM community.users) u, (SELECT count(*) FROM community.posts) p, (SELECT count(*) FROM community.comments) c;"

# 2) 백업
pg_dump -U postgres -d community -Fc -f community_backup.dump

# 3) 사고 발생! 유저 1명 삭제 → ON DELETE CASCADE 로 그 유저의 글·댓글도 함께 사라짐
psql -U postgres -d community -c "DELETE FROM community.users WHERE username = 'gina';"
#    다시 건수 확인 → 4 / 30 / ?? (gina 글 10개, 그 글에 달린 댓글과 gina 의 댓글이 사라짐)

# 4-A) 복원 방법 A: 새 DB에 복원해서 확인
createdb -U postgres community_restore
pg_restore -U postgres -d community_restore community_backup.dump
psql -U postgres -d community_restore -c "SELECT (SELECT count(*) FROM community.users) u, (SELECT count(*) FROM community.posts) p, (SELECT count(*) FROM community.comments) c;"
#    → 5 / 40 / 50 이면 성공

# 4-B) 복원 방법 B: 원래 DB에 덮어쓰기
#      --clean: 복원 전에 기존 객체를 지우고 다시 만든다 / --if-exists: 없는 객체를 지울 때 에러 안 냄
pg_restore -U postgres -d community --clean --if-exists community_backup.dump

# 5) 실습 정리
dropdb -U postgres community_restore
python -m app.dummy        # 언제든 처음 상태(5 / 40 / 50)로 되돌리기
```

> ⚠️ 4-B를 할 때는 FastAPI 서버(`fastapi dev`)를 잠시 끄세요. 서버가 DB에 연결되어 있으면 테이블을 지우는 동안 잠금 때문에 기다리거나 실패할 수 있습니다.

### 꼭 기억할 것

- **복원해 보지 않은 백업은 백업이 아니다.** 가끔 새 DB에 복원해서 건수와 내용이 맞는지 확인합니다.
- 백업 파일은 **원본과 다른 디스크나 장소**에 둡니다. 같은 디스크가 고장 나면 둘 다 잃습니다.
- 백업 파일(`.sql`, `.dump`)에는 데이터가 그대로 들어 있습니다. **Git에 커밋하지 않습니다.**

---

## 실행 기록 (2026-12-04)

추천 방식(1번 `pg_dump -Fc`)으로 `community` DB를 백업했습니다.

```bash
pg_dump -U postgres -h localhost -d community -Fc -f backup/community_20261204.dump
```

| 항목 | 결과 |
|---|---|
| 백업 파일 | `20261204/backup/community_20261204.dump` (14,600 bytes) |
| 들어 있는 것 (`pg_restore -l`) | 스키마 2 (community, orm_lab) · 테이블 4 · 데이터 · PK/UNIQUE · 인덱스 3 · FK 3 · 시퀀스 값 |
| 복원 검증 | 임시 DB `community_verify`에 `pg_restore` → 유저 5 · 게시물 40 · 댓글 50, 게시물 내용 해시(md5)까지 원본과 **일치** → 임시 DB 삭제 |
| Git | `.gitignore`에 `*.dump`, `20261204/backup/` 추가 → 커밋되지 않음 |

---

## 7. 자동 백업: 매일 1번 `pg_dump` + 최근 5개만 보관

1장의 `pg_dump -Fc`를 **PowerShell 스크립트**로 만들고, **Windows 작업 스케줄러**가 매일 정해진 시각에 실행하게 합니다.
대상은 오늘 만든 `community` DB 하나입니다.

### 7-1. 파일 구성

| 파일 | 역할 |
|---|---|
| [auto_backup.ps1](auto_backup.ps1) | 백업 1번 실행 → 오래된 백업 정리 → 로그 기록 |
| [register_backup_task.ps1](register_backup_task.ps1) | `auto_backup.ps1`을 작업 스케줄러에 "매일 실행"으로 등록 |
| `backup/` | 백업 파일(`.dump`)과 실행 기록(`backup.log`)이 쌓이는 폴더 (Git 제외) |

### 7-2. 규칙

| 규칙 | 내용 |
|---|---|
| 주기 | 하루 1번 (작업 스케줄러 `-Daily`) |
| 파일 이름 | `DB이름_날짜_시간.dump` → 예) `community_20261204_143700.dump` |
| 저장 위치 | `20261204/backup/` |
| 보관 개수 | **5개**. 6개째가 생기면 가장 오래된 것부터 삭제 |
| 형식 | custom (`-Fc`) → 압축, `pg_restore`로 복원 |

### 7-3. `auto_backup.ps1`이 하는 일 (순서)

```
① 경로 정하기        pg_dump.exe 위치, backup 폴더(없으면 만듦), .env 위치
② .env 읽기          PGUSER · PGPASSWORD · PGHOST · PGPORT 를 환경변수로 (비밀번호는 출력 안 함)
③ 파일 이름 만들기    Get-Date -Format "yyyyMMdd_HHmmss" → community_20261204_143700.dump
④ pg_dump 실행       -Fc (custom) -w (비밀번호 묻지 않음 → 자동 실행 중 멈추지 않게)
⑤ 성공 확인          $LASTEXITCODE 가 0 이 아니면 반쯤 만들어진 파일을 지우고 실패로 끝냄
⑥ 오래된 백업 삭제    이름 내림차순 정렬 → 앞 5개 건너뛰고 나머지 삭제
⑦ 로그 기록          backup/backup.log 에 한 줄씩 (스케줄러로 돌면 화면이 안 보이므로)
```

핵심 부분만 보면:

```powershell
$Stamp    = Get-Date -Format "yyyyMMdd_HHmmss"          # 지금 시각 → 20261204_143700
$FileName = "${DbName}_${Stamp}.dump"                    # community_20261204_143700.dump

& $PgDump -h $env:PGHOST -p $env:PGPORT -U $env:PGUSER -d $DbName -Fc -w -f $FilePath

# 이 스크립트가 만든 이름 모양만 골라서, 최신 5개를 빼고 나머지를 지운다
Get-ChildItem $BackupDir -File |
    Where-Object { $_.Name -match "^community_\d{8}_\d{6}\.dump$" } |
    Sort-Object Name -Descending |                       # 이름에 날짜·시간이 있어서 이름순 = 시간순
    Select-Object -Skip 5 |
    Remove-Item
```

- 삭제 대상은 **스크립트가 만든 이름 모양(`community_8자리_6자리.dump`)만**입니다. 손으로 만든 `community_20261204.dump`는 지우지 않습니다.
- 정렬을 파일 수정 시각이 아닌 **이름**으로 하는 이유: 파일을 복사하거나 옮기면 수정 시각이 바뀔 수 있지만, 이름은 바뀌지 않습니다.

### 7-4. 수동 실행

```powershell
cd 20261204
powershell -ExecutionPolicy Bypass -File .\auto_backup.ps1
```

```
[2026-12-04 14:32:16] 백업 시작: community → community_20261204_143216.dump
[2026-12-04 14:32:16] 백업 완료: community_20261204_143216.dump (14,631 bytes)
[2026-12-04 14:32:16] 오래된 백업 삭제: community_20261204_142235.dump
[2026-12-04 14:32:16] 끝 (보관 개수 최대 5 개)
```

- `-ExecutionPolicy Bypass`: Windows는 기본으로 `.ps1` 실행을 막아 두므로, 이번 실행에서만 허용합니다.

### 7-5. 작업 스케줄러 등록 · 확인 · 삭제

```powershell
# 등록 : 매일 14:37 에 실행 (같은 이름이면 덮어씀)
powershell -ExecutionPolicy Bypass -File .\register_backup_task.ps1 -At "14:37"

# 확인 : 마지막 실행 시각 · 결과 · 다음 실행 시각
Get-ScheduledTaskInfo -TaskName "Community_AutoBackup" | Select-Object LastRunTime, LastTaskResult, NextRunTime

# 지금 바로 한 번 실행
Start-ScheduledTask -TaskName "Community_AutoBackup"

# 삭제
Unregister-ScheduledTask -TaskName "Community_AutoBackup" -Confirm:$false
```

| `LastTaskResult` | 뜻 |
|---|---|
| `0` | 성공 |
| `267011` (0x41303) | 아직 한 번도 실행되지 않음 |
| `1` | 스크립트가 실패로 끝남 → `backup/backup.log` 마지막 줄 확인 |

등록할 때 넣은 설정:

| 설정 | 뜻 |
|---|---|
| `-Daily -At "14:37"` | 매일 14:37 |
| `-StartWhenAvailable` | 그 시각에 PC가 꺼져 있었으면, 켜진 뒤 놓친 작업을 실행 |
| `-ExecutionTimeLimit 1시간` | 1시간이 넘으면 강제 종료 (멈춘 채로 남지 않게) |
| `-NoProfile` | PowerShell 시작 설정을 읽지 않음 → 매번 같은 환경 |

> 작업 스케줄러 화면: 시작 → `taskschd.msc` → "작업 스케줄러 라이브러리"에서 `Community_AutoBackup`

### 7-6. RPO · RTO: 백업 주기를 정하는 기준

| | RPO (Recovery Point Objective) | RTO (Recovery Time Objective) |
|---|---|---|
| 뜻 | **목표 복구 시점** | **목표 복구 시간** |
| 질문 | 데이터를 **얼마만큼까지 잃어도** 되나? | **얼마 안에** 다시 서비스해야 하나? |
| 정하는 것 | 백업 **주기** | 복원 **방법 · 속도** |

```
   마지막 백업            사고 발생                  서비스 복구
       │◀──── RPO ────▶│◀──────── RTO ────────▶│
       │ 이 사이 데이터는 │   이 동안 서비스 멈춤    │
       │ 잃어버림        │                        │
```

이번 자동 백업에 대입하면:

- **RPO는 최대 24시간입니다.** 하루 1번 백업하므로 백업 직전에 사고가 나면 거의 하루치를 잃습니다. 1시간마다 백업하면 1시간, WAL 보관(4장 PITR)을 쓰면 거의 0까지 줄일 수 있습니다.
- **RTO는 몇 초입니다.** 14KB짜리 DB라서 `pg_restore` 한 줄이면 됩니다. DB가 수십 GB면 몇 시간이 걸릴 수 있어서 directory 형식과 `-j`(병렬)를 고려합니다.
- **5개 보관**은 하루 1번 기준으로 **최근 5일 전까지** 되돌아갈 수 있다는 뜻입니다.

### 7-7. 실습 기록 (2026-12-04)

| 단계 | 결과 |
|---|---|
| 수동으로 7번 연속 실행 | 백업 5개만 남고 오래된 2개 삭제, `community_20261204.dump`(손으로 만든 것)는 그대로 ✅ |
| 14:37로 작업 스케줄러 등록 | 14:37:00에 자동 실행, `LastTaskResult = 0`, 다음 실행 12/05 14:37 ✅ |
| 자동 실행 결과 | `community_20261204_143700.dump` 생성 + 가장 오래된 `..._142236.dump` 삭제 ✅ |
| 정리 | 실습이 끝나서 `Unregister-ScheduledTask`로 **등록 삭제** (스크립트 파일은 남겨 둠) |

### 7-8. 주의할 점

- **`.ps1` 파일은 UTF-8 BOM으로 저장합니다.** Windows PowerShell 5.1은 BOM이 없는 UTF-8 파일의 한글 주석·메시지를 깨뜨립니다. VS Code 오른쪽 아래 인코딩에서 `UTF-8 with BOM`을 고르면 됩니다.
- **비밀번호는 스크립트에 적지 않고 `.env`에서 읽습니다.** 화면과 로그에도 출력하지 않습니다.
- **PC가 꺼져 있거나 로그아웃 상태면 실행되지 않습니다.** 현재 로그인한 사용자 권한으로 등록했기 때문입니다. 서버에서 항상 돌리려면 "사용자가 로그온할 때만 실행" 대신 "로그온 여부에 관계없이 실행"으로 등록합니다.
- **백업이 원본과 같은 디스크에 있습니다.** 디스크가 고장 나면 둘 다 잃으므로, 실제로 쓸 때는 다른 디스크·NAS·클라우드로 복사합니다.
- **가끔 복원해 봅니다.** 자동으로 쌓이기만 하고 한 번도 복원해 보지 않은 백업은 믿을 수 없습니다 (복원 방법은 위의 실습 4-A).
