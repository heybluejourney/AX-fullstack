# community3 — 커뮤니티 DB

PostgreSQL `community3` 데이터베이스에 유저 30명, 게시물 카테고리 5개, 게시물 300개, 댓글 300개를 넣는 시드 스크립트와 검산 스크립트입니다.

## ERD

```
users (30)                posts (300)                 comments (300)
-----------               -------------               ----------------
id PK          1 ──── N   id PK           1 ──── N    id PK
username UQ               user_id FK → users          post_id FK → posts
email UQ                  category_id FK ─┐           user_id FK → users
nickname                  title           │           content
created_at                content         │           created_at
gender ('M'/'F'/NULL)     view_count (>= 0)           is_deleted (기본 FALSE)
                          created_at      │           deleted_at (숨긴 시각, NULL 가능)
users 1 ───────────────────────────────── │ ─── N  comments.user_id
                                          │
posts_category (5)                        │
-------------------                       │
id PK          1 ────────────────────── N ┘  posts.category_id
name UQ

[migrations/003] 게시글 신고
report_reasons (6)        post_reports (시드 0건)
-----------------         ------------------------
code PK        1 ──── N   id PK
label UQ                  post_id FK → posts   (ON DELETE CASCADE)
sort_order                user_id FK → users   (ON DELETE CASCADE)
                          reason_code FK → report_reasons
                          detail (OTHER 이면 필수)
                          created_at
                          UNIQUE (post_id, user_id)  ← 같은 사람은 같은 글 1회만
```

### 카테고리 (`posts_category`)

| id | name | 연결되는 글 (제목 꼬리 기준) |
|---|---|---|
| 1 | default | 분류 규칙에 없는 글, `category_id` 를 생략한 새 글 (`posts.category_id` 의 DEFAULT 값) |
| 2 | 자유게시판 | 같이 하실 분 / 어떻게 생각하세요? |
| 3 | 질문 | 질문 있어요 |
| 4 | 후기 | 후기 남깁니다 / 처음 해봤어요 |
| 5 | 정보공유 | 추천합니다 / 정보 공유 / 꿀팁 정리 |

- `default`(id=1)는 `schema.sql` 이, 2~5 는 `seed.py` 의 `CATEGORIES` 가 넣습니다.
- 시드의 글은 제목 꼬리로 카테고리가 정해집니다(`seed.category_id_of`, 난수 미사용). 시드 기준 default 는 0건입니다.

## 실행 방법

```bash
pip install -r requirements.txt
copy .env.example .env      # .env 안의 PGPASSWORD 를 본인 비밀번호로 수정
python seed.py              # DB 생성(없으면) → 스키마 재생성 → 시드 입력 → 검산까지 자동 실행
python migrate.py           # 이미 시드된 DB에 새 마이그레이션만 적용 (데이터 유지, 이미 적용된 건 건너뜀)
python verify.py            # 검산만 따로 다시 실행
uvicorn main:app --reload   # API 서버 → http://127.0.0.1:8000/docs
python test_api.py          # API 테스트 92항목 (끝나면 seed로 자동 복구)
```

## 마이그레이션

스키마 변경은 `migrations/` 폴더에 `번호_설명.sql` 파일로 추가합니다. `python migrate.py`를 실행하면 아직 적용하지 않은 파일만 파일명 순서대로 적용하고, 적용 기록은 `schema_migrations` 테이블에 남깁니다.

| 버전 | 내용 |
|---|---|
| `001_add_likes` | `likes` 테이블 추가 (같은 유저가 같은 글에 한 번만) |
| `001_add_users_gender` | `users.gender CHAR(1)` 추가. `'M'` = 남성, `'F'` = 여성, `NULL` = 미입력 |
| `002_add_posts_category` | `posts_category` 테이블과 `posts.category_id` 추가 (기존 글은 default 카테고리) |
| `003_add_post_reports` | `report_reasons`(신고 항목 6종), `post_reports`(게시글 신고, 같은 유저는 같은 글 1회) 추가 |
| `004_add_comments_soft_delete` | `comments.is_deleted`, `comments.deleted_at` 추가 (댓글 숨김 soft delete) |

- **새로 세팅하는 경우:** `schema.sql`에 변경이 이미 들어 있으므로 `python seed.py`만 실행하면 됩니다.
- **이미 DB가 있는 경우:** `python migrate.py`로 컬럼을 추가하면 기존 데이터는 유지되고, 기존 유저의 `gender`는 `NULL`로 남습니다. 시드 값(성별 포함)이 필요하면 이어서 `python seed.py`를 실행하세요. 실행하지 않으면 검산 8번이 FAIL 납니다.
- 시드의 성별은 별도 생성기(`random.Random(SEED + 1)`)로 만듭니다. 그래서 기존 유저·게시물·댓글 데이터와 MD5 지문은 바뀌지 않습니다.

`.env`는 `community3/.env` → 상위 폴더 `.env` 순서로 찾습니다. `pw=비밀번호` 같은 짧은 키(`pw`, `password`, `user`, `host`, `port`)도 인식합니다.

## API (FastAPI)

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/stats` | 테이블별 건수 (댓글은 전체 / 보이는 / 숨김) |
| GET | `/verify` | 검산 35항목 실행 결과 |
| GET | `/users?page=&size=` | 유저 목록 |
| GET | `/users/{id}` | 유저 상세 (게시물 수·댓글 수 포함) |
| GET | `/users/{id}/posts` | 유저가 쓴 게시물 |
| POST | `/users` | 유저 생성 (중복 시 409). `gender`는 `"M"`/`"F"`/생략 가능, 그 외 값은 422 |
| GET | `/categories` | 카테고리 목록 |
| POST | `/categories` | 카테고리 생성 (이름 중복 시 409) |
| GET | `/posts?page=&size=&user_id=&category_id=&q=` | 게시물 목록 (작성자·카테고리 필터, 제목/본문 검색) |
| GET | `/posts/{id}` | 게시물 상세 + 댓글 목록 |
| POST | `/posts` | 게시물 작성 (`category_id` 생략 시 default, 없는 카테고리면 404) |
| PATCH | `/posts/{id}` | 게시물 수정 (제목·본문·`category_id`) |
| DELETE | `/posts/{id}` | 게시물 삭제 (댓글도 함께 삭제) |
| GET | `/posts/{id}/comments?include_deleted=` | 댓글 목록 (기본: 숨김 제외, `true`면 숨김 포함) |
| POST | `/posts/{id}/comments` | 댓글 작성 |
| DELETE | `/comments/{id}` | 댓글 **숨김** (soft delete, 이미 숨김이면 409) |
| POST | `/comments/{id}/restore` | 숨긴 댓글 복구 (숨김 상태가 아니면 409) |
| POST | `/posts/{id}/likes` | 좋아요 (body: `user_id`, 이미 눌렀으면 409) |
| DELETE | `/posts/{id}/likes/{user_id}` | 좋아요 취소 (기록 없으면 404) |
| GET | `/report-reasons` | 신고 항목 목록 (욕설·비방·스팸·광고·음란물·개인정보 노출·기타) |
| POST | `/posts/{id}/reports` | 게시글 신고 (본문 `user_id`, `reason_code`, `detail`) |
| GET | `/posts/{id}/reports` | 게시글 신고 내역 |

게시물 응답에는 `like_count`가 포함됩니다. `likes` 테이블은 `(post_id, user_id)` 복합 PK라서 같은 사람이 같은 글에 한 번만 누를 수 있습니다.

- 게시물 응답에는 `category_id` 와 `category`(카테고리 이름)가 포함됩니다.
- 게시물을 조회해도 조회수는 올라가지 않습니다. 올라가면 시드 데이터가 바뀌어 검산이 깨지기 때문입니다.
- API로 데이터를 추가·수정·삭제하면 `/verify`가 실패합니다. 이때는 `python seed.py`로 시드 상태로 되돌리면 됩니다.

## 마이그레이션 동작 방식

- 스키마 변경은 `migrations/NNN_설명.sql` 파일로 추가합니다. 파일명 순서대로 적용되고, 적용 이력은 `schema_migrations` 테이블에 남습니다.
- `python seed.py` : `schema.sql`(기본 3테이블)을 새로 만든 뒤 마이그레이션을 전부 적용 → 시드 입력
- `python migrate.py` : 아직 적용하지 않은 마이그레이션만 한 트랜잭션으로 적용 (기존 데이터 유지, 여러 번 실행해도 안전)
- 마이그레이션으로 새 테이블을 만들면 `schema.sql` 맨 위 DROP 목록에도 추가해야 `seed.py` 초기화 때 이전 데이터가 남지 않습니다.

### 003 게시글 신고 규칙

| 상황 | 응답 |
|---|---|
| 정상 신고 | 201 |
| 같은 유저가 같은 글을 다시 신고 | 409 (DB `UNIQUE(post_id, user_id)` 로도 막힘) |
| 본인 글 신고 | 400 |
| 없는 게시물 / 유저 | 404 |
| 없는 신고 항목, `OTHER`인데 `detail` 없음 | 422 (`OTHER` 규칙은 DB CHECK 제약으로도 막힘) |

게시물이나 유저를 지우면 관련 신고도 함께 지워집니다. 신고는 기존 3테이블을 건드리지 않으므로 시드 지문(MD5)은 그대로입니다.

## 댓글 숨김 (soft delete)

댓글을 지워도 행은 DB에 그대로 남고, `is_deleted = TRUE`와 `deleted_at = 숨긴 시각`만 기록됩니다.

- 게시물 상세, 댓글 목록, `comment_count`(게시물·유저)에서는 숨긴 댓글이 빠집니다.
- `include_deleted=true`(관리자용)를 붙이면 숨긴 댓글도 함께 볼 수 있습니다.
- DB에 CHECK 제약 `chk_comments_soft_delete`가 있어서, 숨김 여부와 숨긴 시각이 서로 맞지 않는 데이터는 저장되지 않습니다.
- 숨긴 댓글을 복구하면 시드 상태로 그대로 돌아가므로 `/verify`도 다시 통과합니다.
- 게시물을 지우는 경우는 지금처럼 실제로 삭제되고, 달린 댓글도 함께 삭제됩니다.
- 이미 데이터가 들어 있는 DB에 컬럼만 추가하려면 `python migrate.py`를 실행하세요. [migrations/004_add_comments_soft_delete.sql](migrations/004_add_comments_soft_delete.sql)이 적용되며, 여러 번 실행해도 안전합니다.

## 누가 실행해도 같은 데이터가 들어가는 이유

| 장치 | 내용 |
|---|---|
| 고정 시드 | `random.Random(20261204)` 전용 생성기만 사용 (전역 `random` 미사용) |
| 고정 시각 | `datetime.now()` 대신 `BASE_TIME = 2026-01-01 09:00:00` 기준 계산 |
| id 직접 지정 | 1~30 / 1~5(카테고리) / 1~300 / 1~300 을 직접 넣어 시퀀스 상태와 무관 |
| 매번 초기화 | `schema.sql` 이 DROP 후 CREATE → 몇 번 실행해도 누적되지 않음 |
| 단일 트랜잭션 | 중간 오류 시 전부 롤백, 일부만 들어간 상태가 남지 않음 |
| 시간대 무관 | `TIMESTAMP`(시간대 없음) 사용 → PC 시간대 설정과 무관 |

## 검산 항목 (`verify.py`)

1. **건수** — users 30 / posts 300 / comments 300
2. **무결성** — 고아 FK 0건, username·email 중복 0건, id 범위 1~N
3. **시간 순서** — 가입 전 게시물 0건, 게시물보다 앞선 댓글 0건
4. **교차 합계** — 유저별 게시물 수 합 = 300, 게시물별 댓글 수 합 = 300, 유저별 댓글 수 합 = 300, view_count 합계 DB = 파이썬
5. **카테고리** — posts → posts_category 고아 FK 0건, 카테고리별 게시물 수 DB = 파이썬
6. **재현성** — `generate_data()` 2회 실행 결과 완전 동일
7. **내용 지문(MD5)** — 테이블 전체 내용 지문이 `DB 계산값 = 파이썬 계산값 = 코드에 고정된 기대값`
8. **성별** — `gender` NULL 0건, 유저별 `gender` DB = `generate_genders()`
9. **마이그레이션** — 미적용 마이그레이션 0개, 신고 항목 6종(순서 포함), 시드 직후 신고 0건
10. **댓글 숨김** — 시드 직후 숨김 0건, 보이는 댓글 + 숨김 댓글 = 300, `is_deleted`와 `deleted_at` 짝 일치, 숨긴 시각 ≥ 작성 시각

7번의 고정 기대값 때문에 다른 PC에서 실행해도 데이터가 한 글자라도 다르면 FAIL이 납니다.

| 테이블 | 기대 지문 (MD5) |
|---|---|
| users | `3c69559200ab8f02d3959dfd9956f8f1` |
| posts | `385852e2e15bd795bf715be864624f25` |
| comments | `e3ab17fe323237f6238d66e2f386a7bc` |

※ posts 지문에는 `category_id` 가 포함되지 않습니다(카테고리 연결은 검산 5번에서 따로 확인).

## 기존 DB에 카테고리 추가 (마이그레이션)

`schema.sql` 은 DROP 후 재생성이라 데이터가 지워집니다. 이미 쌓인 DB를 유지하려면 `python migrate.py` 를 실행하세요.
`migrations/002_add_posts_category.sql` 이 `posts_category` 와 default 카테고리를 만들고, 기존 게시물을 모두 default 에 연결한 뒤 `posts.category_id` 를 NOT NULL + FK 로 만듭니다. 여러 번 실행해도 안전합니다.
