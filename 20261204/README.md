# 20261204 · FastAPI + SQLAlchemy ORM + PostgreSQL 연결 준비

이 폴더는 **FastAPI 웹 API가 ORM(SQLAlchemy)으로 PostgreSQL에 붙도록 기본 뼈대를 만드는 실습**입니다.
앞부분은 ORM 개념 정리, 뒷부분은 실제로 한 작업과 실행 방법입니다.
**5장**에서는 이 뼈대 위에 **커뮤니티 예시(유저·게시물·댓글) DB**를 만들고 API로 연결했습니다.

---

## 1. ORM 개념 정리

### 1-1. ORM이란?

**ORM (Object-Relational Mapping, 객체-관계 매핑)** 은
**파이썬의 클래스·객체**와 **DB의 테이블·행**을 서로 짝지어(매핑) 주는 기술입니다.

| 파이썬 (객체 세계) | DB (관계형 세계) |
|---|---|
| 클래스 `class Memo` | 테이블 `memo` |
| 클래스 속성 `title` | 컬럼 `title` |
| 객체 `Memo(title="a")` 1개 | 행(row) 1개 |
| `db.add(memo)` + `commit()` | `INSERT INTO ...` |
| `select(Memo)` | `SELECT ... FROM memo` |
| `db.delete(memo)` | `DELETE FROM memo WHERE id = ...` |

즉, **SQL 문자열을 직접 쓰지 않고 파이썬 코드로 DB를 다루는 방법**입니다.
ORM이 파이썬 코드를 보고 알맞은 SQL을 대신 만들어 실행합니다.

### 1-2. 지금까지 방식(psycopg 직접 SQL)과 비교

전날까지(`20261203/data_pipeline`)는 `psycopg`로 SQL을 직접 썼습니다.

```python
# ① 직접 SQL (psycopg)
cur.execute("INSERT INTO memo (title, content) VALUES (%s, %s)", ("첫 메모", "내용"))
conn.commit()

# ② ORM (SQLAlchemy)
db.add(Memo(title="첫 메모", content="내용"))
db.commit()
```

| 비교 | 직접 SQL | ORM |
|---|---|---|
| 작성 방식 | SQL 문자열 | 파이썬 클래스/메서드 |
| 결과 | 튜플 `(1, '첫 메모', ...)` | 객체 `memo.title` |
| 오타 발견 | 실행해 봐야 앎 | 에디터 자동완성·타입 검사 |
| DB 교체 (PostgreSQL → MySQL 등) | SQL 다시 손봐야 함 | URL만 바꾸면 대부분 그대로 |
| 복잡한 통계·대량 적재 | **유리** | 불리할 수 있음 (SQL 직접 쓰는 게 낫기도 함) |
| 웹 API의 CRUD | 반복 코드 많음 | **유리** |

> 결론: **둘 중 하나만 쓰는 게 아니라 섞어서 씁니다.**
> 웹 API의 일반 CRUD는 ORM, 대량 적재·복잡한 분석 쿼리는 직접 SQL (`text("...")`).
> SQLAlchemy 안에서도 `text()`로 원시 SQL을 쓸 수 있습니다. (`/health/db` 예제 참고)

### 1-3. ORM의 장단점

- **장점**
  - SQL 인젝션 방어가 기본 (값을 자동으로 바인딩)
  - 테이블 구조가 코드(클래스)로 남아 있어 읽기 쉽고 버전 관리가 됨
  - 반복되는 CRUD 코드가 크게 줄어듦
- **단점 / 주의점**
  - 내부에서 어떤 SQL이 나가는지 모르면 느린 쿼리를 만들 수 있음 (대표 예: **N+1 문제** — 목록 1번 조회 후 각 행마다 추가 조회가 N번 나가는 현상)
  - 그래서 이 실습에서는 `echo=True`로 **실행되는 SQL을 터미널에 항상 출력**하게 했습니다.

### 1-4. SQLAlchemy의 핵심 구성요소

ORM 연결은 아래 4가지 + FastAPI 연결 함수 1개로 이루어집니다. (`app/database.py`)

```
 .env ──► URL ──► Engine ──► SessionLocal() ──► Session ──► (add/select/commit) ──► SQL ──► PostgreSQL
                  (커넥션 풀)    (세션 공장)        (작업 단위)
 Base ◄── Memo 같은 모델 클래스들이 상속
```

| 구성요소 | 역할 | 비유 |
|---|---|---|
| **URL** | `postgresql+psycopg://user:pw@host:port/db` — DB 종류·드라이버·접속 정보 | 주소 |
| **Engine** | 실제 연결(커넥션 풀)을 관리. 앱 전체에 **1개** | 전화국 |
| **Session** | 한 번의 작업 단위. 변경을 모았다가 `commit()` 때 한꺼번에 반영 | 장바구니 |
| **Base** | 모든 모델 클래스의 부모. 이걸 상속하면 테이블로 등록됨 | 설계도 양식 |
| **get_db()** | FastAPI 요청 1개당 세션 1개를 열고, 끝나면 닫음 | 대여·반납 |

**드라이버 vs ORM**: `psycopg`는 PostgreSQL과 실제로 통신하는 **드라이버(전화선)**, SQLAlchemy는 파이썬 코드를 SQL로 바꾸는 **통역사**입니다. SQLAlchemy는 내부에서 psycopg를 사용합니다. URL의 `+psycopg` 부분이 "psycopg 3 드라이버를 쓰라"는 뜻입니다.

### 1-5. Session과 트랜잭션 흐름

```python
memo = Memo(title="a")   # 1) 그냥 파이썬 객체 (DB와 무관)
db.add(memo)             # 2) 세션에 "추가 예정"으로 등록 (아직 SQL 안 나감)
db.commit()              # 3) INSERT 실행 + 트랜잭션 확정  ← 이때 DB에 저장
db.refresh(memo)         # 4) DB가 만든 id, created_at을 객체에 다시 채움
```

에러가 나서 `commit()`을 못 하면 변경은 반영되지 않고(rollback), 요청이 끝날 때 `get_db()`의 `finally`에서 세션이 닫힙니다.

### 1-6. 모델(SQLAlchemy) vs 스키마(Pydantic)

FastAPI에서는 "모양"을 두 군데에 정의합니다. 처음엔 중복처럼 보이지만 역할이 다릅니다.

| | `models.py` (SQLAlchemy) | `schemas.py` (Pydantic) |
|---|---|---|
| 무엇의 모양? | **DB 테이블** | **요청/응답 JSON** |
| 누구와 대화? | DB | 클라이언트(브라우저, 앱) |
| 예 | `Memo` (id, title, content, created_at) | `MemoCreate` (title, content만), `MemoRead` (전부) |

나누는 이유: 요청에서 `id`·`created_at`처럼 **DB가 만들어야 하는 값은 받지 않고**, 응답에서는 비밀번호처럼 **숨겨야 할 컬럼을 빼기** 위해서입니다.
`MemoRead`의 `from_attributes=True`는 ORM 객체를 그대로 넘겨도 JSON으로 바꿔 주는 옵션입니다.

### 1-7. SQLAlchemy 2.x 문법 메모

이 실습은 최신 **SQLAlchemy 2.x 스타일**을 씁니다. 인터넷의 옛날 예제(1.x)와 모양이 다르니 주의하세요.

| 옛날 1.x 스타일 | 2.x 스타일 (이 실습) |
|---|---|
| `Base = declarative_base()` | `class Base(DeclarativeBase): pass` |
| `title = Column(String(100), nullable=False)` | `title: Mapped[str] = mapped_column(String(100))` |
| `db.query(Memo).all()` | `db.execute(select(Memo)).scalars().all()` |
| `db.query(Memo).get(1)` | `db.get(Memo, 1)` |

`Mapped[str]` → NOT NULL, `Mapped[str | None]` → NULL 허용으로 **타입 표시만 보고 NULL 여부가 정해집니다.**

---

## 2. 이번에 한 작업 (과정 설명)

### 2-1. 라이브러리 설치

저장소 루트의 가상환경(`.venv`)에 설치했습니다.

```bash
pip install "fastapi[standard]" sqlalchemy "psycopg[binary]" python-dotenv
# 또는 저장소 전체 환경을 한 번에 (저장소 루트에서 실행)
pip install -r requirements.txt
```

> requirements.txt는 **저장소 루트에 하나만** 둡니다. 모든 날짜 폴더가 루트의 `.venv` 하나를 같이 쓰기 때문입니다.
> 새 패키지를 설치하면 루트에서 `pip freeze > requirements.txt`로 갱신합니다.

| 라이브러리 | 버전 | 역할 |
|---|---|---|
| fastapi | 0.165.1 | 웹 API 프레임워크. `[standard]`로 설치하면 `fastapi dev` 명령어·uvicorn 등이 같이 설치됨 |
| uvicorn | 0.55.0 | FastAPI 앱을 실제로 띄우는 서버 (fastapi[standard]에 포함) |
| pydantic | 2.14.4 | 요청/응답 데이터 검증 (fastapi에 포함) |
| SQLAlchemy | 2.1.9 | ORM |
| psycopg (+binary) | 3.3.9 | PostgreSQL 드라이버 (이미 설치되어 있었음) |
| python-dotenv | 1.2.4 | `.env` 파일 읽기 (이미 설치되어 있었음) |

### 2-2. 폴더 구조

```
20261204/
├── README.md          ← 이 문서  (라이브러리 목록은 저장소 루트의 requirements.txt)
├── backup.md          ← PostgreSQL 백업 4가지 방법 + community DB 백업·복원 실습
├── conftest.py        ← pytest 설정 (어디서 실행해도 app 을 import 할 수 있게)
├── app/
│   ├── __init__.py    ← app 폴더를 파이썬 패키지로 만듦 (상대 import 가능)
│   ├── database.py    ← ① 연결 준비: URL, Engine, SessionLocal, Base, get_db
│   ├── models.py      ← ② ORM 모델: Memo(orm_lab) + User·Post·Comment(community)
│   ├── schemas.py     ← ③ Pydantic 스키마: 요청/응답 JSON 모양
│   ├── main.py        ← ④ FastAPI 앱: 시작 시 테이블 생성 + DB 확인 + 메모 CRUD + 라우터 연결
│   ├── security.py    ← 비밀번호 해시 (내장 hashlib, 5장)
│   ├── seed.py        ← 커뮤니티 예시 데이터 넣기 (5장)
│   ├── dummy.py       ← 백업 실습용 더미 데이터 (유저 5 · 게시물 40 · 댓글 50)
│   └── routers/       ← 커뮤니티 API 를 기능별 파일로 분리 (5장)
│       ├── users.py
│       ├── posts.py
│       └── comments.py
└── tests/
    └── test_community.py  ← 커뮤니티 API·FK·CASCADE·N+1 테스트 (5장)
```

파일을 나눈 순서가 곧 **만드는 순서**입니다: 연결 → 테이블 → 입출력 모양 → API.

### 2-3. ① 접속 정보 (`.env`)

비밀번호를 코드에 쓰지 않기 위해, 저장소 루트의 `.env`(이미 `.gitignore`에 포함)에서 읽습니다.
전날 파이프라인과 **같은 변수 이름**을 그대로 재사용합니다.

```
PGHOST=localhost
PGPORT=5432
PGUSER=postgres
PGPASSWORD=********
PGDATABASE=crawling               ← 전날 크롤링 실습용. 오늘 실습은 이 값을 쓰지 않음
# (선택) ORM_DATABASE=다른DB이름   ← 오늘 실습을 다른 DB에 붙이고 싶을 때만
```

> **오늘 실습은 전용 DB `community`를 씁니다.** (`database.py`: `os.getenv("ORM_DATABASE", "community")`)
> 처음에는 `crawling` DB에 함께 만들었다가, 데이터가 섞이지 않도록 `community` DB를 새로 만들어 옮겼습니다. (5-0 참고)

`database.py`는 이 값들로 `URL.create(...)`를 만들어 접속 URL을 조립합니다.
문자열로 직접 이어 붙이지 않은 이유는 비밀번호에 `@`, `:` 같은 특수문자가 있어도 깨지지 않게 하기 위해서입니다.

### 2-4. ② Engine 옵션

```python
engine = create_engine(DATABASE_URL, echo=True, pool_pre_ping=True, pool_size=5, max_overflow=10)
```

| 옵션 | 의미 |
|---|---|
| `echo=True` | 실행되는 SQL을 터미널에 출력 (학습용. 운영에서는 False) |
| `pool_pre_ping=True` | 연결을 쓰기 전에 살아 있는지 확인 → 끊긴 연결 에러 방지 |
| `pool_size=5` | 평소 유지할 연결 수 |
| `max_overflow=10` | 바쁠 때 임시로 더 만들 수 있는 연결 수 |

### 2-5. ③ 테이블 생성 (`create_all`)

서버가 켜질 때(`main.py`의 `lifespan`) 다음을 실행합니다.

1. `CREATE SCHEMA IF NOT EXISTS orm_lab` — 기존 데이터(public 스키마)와 섞이지 않게 연습용 스키마를 따로 만듦
2. `Base.metadata.create_all()` — `Base`를 상속한 모델을 보고 **없는 테이블만** `CREATE TABLE`

> ⚠️ `create_all`은 이미 있는 테이블의 **컬럼 변경은 반영하지 않습니다.**
> 실무에서는 테이블 구조 변경 이력을 관리하는 **Alembic**(마이그레이션 도구)을 씁니다. → 다음 단계 과제

### 2-6. ④ FastAPI와 연결 — 의존성 주입 `Depends(get_db)`

```python
@app.get("/memos")
def list_memos(db: Session = Depends(get_db)):
    ...
```

- 요청이 들어오면 FastAPI가 `get_db()`를 대신 실행해서 **세션을 `db`에 넣어 줌**
- 함수가 끝나면 `get_db()`의 `finally`가 실행되어 **세션을 자동으로 닫음**
- 그래서 라우터 함수 안에서는 세션 열기/닫기를 신경 쓰지 않고 `db`만 쓰면 됩니다

### 2-7. 만든 API

| 메서드 | 주소 | 하는 일 | ORM 코드 → SQL |
|---|---|---|---|
| GET | `/health/db` | DB 연결 확인 | `text("SELECT 1")` (원시 SQL) |
| POST | `/memos` | 메모 생성 | `db.add()` + `commit()` → `INSERT` |
| GET | `/memos` | 목록 | `select(Memo)` → `SELECT` |
| GET | `/memos/{id}` | 1건 조회 (없으면 404) | `db.get(Memo, id)` → `SELECT ... WHERE id=` |
| DELETE | `/memos/{id}` | 삭제 (없으면 404) | `db.delete()` + `commit()` → `DELETE` |

---

## 3. 실행 방법

```bash
cd 20261204
fastapi dev app/main.py
```

- 브라우저에서 **http://127.0.0.1:8000/docs** 를 열면 자동 생성된 API 문서(Swagger UI)가 나오고, 각 API를 `Try it out` 버튼으로 바로 호출해 볼 수 있습니다.
- 먼저 `/health/db`를 호출해서 `"status": "ok"`가 나오면 ORM 연결 성공입니다.
- 터미널에는 `echo=True` 덕분에 ORM이 만든 SQL이 그대로 찍힙니다. **API를 호출할 때마다 어떤 SQL이 나가는지 꼭 확인해 보세요.**

### 3-1. Swagger (API 문서)

FastAPI는 **코드만 보고 API 문서를 자동으로 만들어 줍니다.** 따로 문서 파일을 쓰지 않아도 됩니다.

| 주소 | 내용 |
|---|---|
| http://127.0.0.1:8000/docs | **Swagger UI**: 화면에서 API를 직접 호출해 볼 수 있음 |
| http://127.0.0.1:8000/redoc | **ReDoc**: 읽기 전용, 문서 보기에 좋은 형태 |
| http://127.0.0.1:8000/openapi.json | **OpenAPI 명세 원본(JSON)**: 위 두 화면은 이 파일을 그려 주는 것 |

> **Swagger와 OpenAPI의 관계**: OpenAPI는 "API를 설명하는 표준 형식(JSON)", Swagger UI는 그 JSON을 보기 좋은 웹 화면으로 그려 주는 도구입니다.

**Swagger 화면의 각 부분이 코드 어디서 오는지**

| Swagger에 보이는 것 | 코드 위치 |
|---|---|
| 맨 위 제목·버전·소개 글 | `main.py`의 `FastAPI(title=, version=, description=)` |
| API 그룹(health, memos)과 그룹 설명 | `openapi_tags=TAGS_METADATA` + 라우터의 `tags=["memos"]` |
| API 목록의 한 줄 제목 | 라우터의 `summary="메모 생성"` |
| API를 펼쳤을 때 상세 설명 | 라우터 함수의 docstring (`"""..."""`) |
| 응답 모양 (200/201) | `response_model=MemoRead` |
| 404 응답 표시 | `responses={404: {"model": ErrorRead, ...}}` |
| 422 응답 표시 | Pydantic 검증이 있으면 FastAPI가 자동으로 추가 |
| 필드 설명·예시 값 (Example Value) | `schemas.py`의 `Field(description=, examples=)` |

`swagger_ui_parameters`로 화면 옵션도 바꿨습니다: API 목록만 펼친 상태로 시작(`docExpansion`), "Try it out" 버튼 없이 바로 실행 가능(`tryItOutEnabled`), 응답 시간 표시(`displayRequestDuration`).

### 연결 확인 결과 (2026-12-04)

FastAPI의 `TestClient`로 전체 흐름을 실행해 확인했습니다.

| 확인 | 결과 |
|---|---|
| `GET /health/db` | `status: ok`, DB `community`, PostgreSQL 19.0 |
| `POST /memos` | 201, id·created_at이 DB에서 자동 생성됨, 한글 정상 저장 |
| `GET /memos`, `GET /memos/{id}` | 200 |
| `POST /memos` 빈 제목 | 422 (Pydantic 검증이 막음) |
| `DELETE /memos/{id}` 후 다시 조회 | 204 → 404 |
| `/docs`, `/redoc` | 200, 태그 2개(health·memos)·summary·예시 값·404 응답이 문서에 표시됨 |

---

## 4. 다음 단계

- [ ] **Alembic**으로 마이그레이션 관리 (`create_all` 대체)
- [ ] 전날 만든 `core` 스키마 테이블(청약 정보)을 ORM 모델로 옮겨서 조회 API 만들기
- [x] `relationship()`으로 테이블 간 관계(1:N) 매핑하고 N+1 문제 직접 확인 → 5장
- [x] 라우터를 파일별로 분리 (`APIRouter`) → 5장
- [ ] JWT 로그인 토큰 발급 → 글·댓글 작성자를 `author_id` 대신 토큰에서 꺼내기, 본인 글만 수정·삭제
- [ ] (선택) 비동기 버전: `create_async_engine` + `AsyncSession`

---

## 5. 커뮤니티 예시 DB : 유저 · 게시물 · 댓글

### 5-0. 전용 DB `community`

실습마다 DB를 나누면 서로의 테이블이 섞이지 않고, 필요 없으면 DB째 지울 수 있습니다.

```sql
-- postgres DB에 접속해서 1번만 실행 (CREATE DATABASE 는 트랜잭션 밖에서만 가능 → autocommit)
CREATE DATABASE community ENCODING 'UTF8' TEMPLATE template0;
```

| DB | 스키마.테이블 | 용도 |
|---|---|---|
| `community` | `orm_lab.memo` | ORM 연결 연습 (2~3장) |
| `community` | `community.users / posts / comments` | 커뮤니티 예시 (5장) |
| `crawling` | `public.*` | 전날까지의 크롤링 실습 (오늘 만든 `orm_lab`·`community` 스키마는 삭제함) |

테이블은 서버를 켜거나 `python -m app.seed`를 실행하면 `create_all`이 자동으로 만듭니다.

### 5-1. ERD (테이블 관계)

스키마 `community`에 테이블 3개를 만들고 **외래키(FK)** 로 연결했습니다.

```
┌─────────────────────┐ 1        N ┌─────────────────────┐ 1        N ┌─────────────────────┐
│ users               │───────────<│ posts               │───────────<│ comments            │
├─────────────────────┤            ├─────────────────────┤            ├─────────────────────┤
│ id            PK    │            │ id            PK    │            │ id            PK    │
│ username      UQ    │            │ author_id     FK ───┼─► users.id │ post_id       FK ───┼─► posts.id
│ email         UQ    │            │ title               │            │ author_id     FK ───┼─► users.id
│ password_hash       │            │ content             │            │ content             │
│ created_at          │            │ view_count  (기본 0) │            │ created_at          │
└─────────────────────┘            │ created_at          │            └─────────────────────┘
          │ 1                      │ updated_at          │                       N │
          │                        └─────────────────────┘                         │
          └────────────────────────────────────────────────────────────────────────┘
```

| 관계 | FK 컬럼 | ON DELETE | 뜻 |
|---|---|---|---|
| users 1 : N posts | `posts.author_id → users.id` | CASCADE | 유저를 지우면 그 유저의 글도 삭제 |
| posts 1 : N comments | `comments.post_id → posts.id` | CASCADE | 글을 지우면 달린 댓글도 삭제 |
| users 1 : N comments | `comments.author_id → users.id` | CASCADE | 유저를 지우면 그 유저의 댓글도 삭제 |

FK 컬럼에는 모두 인덱스(`index=True`)를 걸었습니다. "이 글의 댓글", "이 유저의 글"처럼 FK로 찾는 일이 가장 많기 때문입니다.

### 5-2. ORM 에서 관계를 표현하는 두 가지

```python
class Post(Base):
    author_id: Mapped[int] = mapped_column(ForeignKey("community.users.id", ondelete="CASCADE"))  # ① DB 의 FK 컬럼
    author: Mapped["User"] = relationship(back_populates="posts")                                  # ② 파이썬에서 따라가는 길
```

| | ① `ForeignKey` | ② `relationship` |
|---|---|---|
| 정체 | **진짜 컬럼** (DB에 저장됨) | 컬럼 아님. **ORM 전용 속성** |
| 하는 일 | 없는 유저 id가 들어가지 못하게 DB가 막음 | `post.author.username`, `user.posts` 처럼 객체로 이동 |
| `back_populates` | — | 양쪽(`Post.author` ↔ `User.posts`)을 짝지어서 한쪽을 바꾸면 반대쪽도 바뀜 |

`relationship`의 옵션 `cascade="all, delete-orphan", passive_deletes=True`는 "삭제는 DB의 `ON DELETE CASCADE`에 맡겨라"는 뜻입니다. ORM이 하위 행을 하나씩 SELECT·DELETE하지 않으므로 SQL이 1번만 나갑니다.

### 5-3. 비밀번호 저장 (`security.py`)

- 비밀번호 원문은 저장하지 않고 **PBKDF2-SHA256 해시**(내장 `hashlib`)로 `password_hash`에 저장합니다. 유저마다 다른 salt를 씁니다.
- 응답 스키마 `UserRead`에는 `password_hash`가 없으므로 **응답에서 자동으로 빠집니다** (1-6에서 말한 모델/스키마 분리의 이유).
- 실무에서는 `bcrypt`·`argon2` 같은 전용 라이브러리를 많이 씁니다.

### 5-4. N+1 문제와 해결 (`routers/posts.py`)

게시물 목록에서 각 글의 작성자 이름을 보여줄 때, 옵션 없이 쓰면 글마다 `SELECT ... FROM users`가 한 번씩 나갑니다 (1 + N번).
`.options(selectinload(Post.author))`를 붙이면 작성자를 `WHERE id IN (...)`으로 **한 번에** 가져와 **항상 2번**으로 끝납니다.
`test_post_list_has_no_n_plus_1` 테스트가 실제로 SQL 개수를 세어 2번인지 확인합니다.

> 직접 해 보기: `posts.py`의 `selectinload(Post.author)` 줄을 주석 처리하고 `GET /posts`를 호출하면, 터미널(`echo=True`)에 users 조회 SQL이 글 개수만큼 찍히는 것을 볼 수 있습니다.

댓글 수는 `LEFT OUTER JOIN comments` + `GROUP BY posts.id` + `COUNT(comments.id)`로 한 SQL 안에서 계산합니다.

### 5-5. 커뮤니티 API

| 메서드 | 주소 | 하는 일 |
|---|---|---|
| POST | `/users` | 회원가입 (아이디·이메일 중복이면 409) |
| POST | `/users/login` | 아이디·비밀번호 확인 (틀리면 401, 토큰 발급은 안 함) |
| GET | `/users`, `/users/{id}` | 유저 목록 (`skip`·`limit`) / 1명 |
| DELETE | `/users/{id}` | 유저 삭제 → 글·댓글도 CASCADE 삭제 |
| POST | `/posts` | 글쓰기 (`author_id` 유저가 없으면 404) |
| GET | `/posts` | 글 목록 — 작성자·댓글 수 포함, `?author_id=`로 특정 유저 글만 |
| GET | `/posts/{id}` | 글 상세 — 조회수 +1, 댓글 목록 포함 |
| PATCH | `/posts/{id}` | 글 수정 — 보낸 필드만 수정, `updated_at` 자동 갱신 |
| DELETE | `/posts/{id}` | 글 삭제 → 댓글도 CASCADE 삭제 |
| POST | `/posts/{id}/comments` | 댓글 쓰기 |
| GET | `/posts/{id}/comments` | 댓글 목록 |
| DELETE | `/comments/{id}` | 댓글 삭제 |

> 로그인 토큰이 없는 예제라서 글·댓글 작성 시 `author_id`를 요청 JSON으로 직접 받습니다. (4장 다음 단계: JWT)

### 5-6. 실행 방법

```bash
cd 20261204
python -m app.seed             # 예시 데이터 (유저 gina·minsu·yuna, 글 4개, 댓글 6개, 비밀번호 community1234)
python -m app.seed --reset     # community 데이터를 비우고 처음부터 다시 넣기
python -m app.dummy            # 백업 실습용 더미 (비우고 유저 5 · 게시물 40 · 댓글 50, 매번 같은 데이터)
fastapi dev app/main.py        # 서버 실행 → http://127.0.0.1:8000/docs
python -m pytest tests -v      # 테스트 (실제 DB 사용, 테스트가 만든 유저는 끝나면 삭제)
```

Swagger에서 `POST /users` → `POST /posts` → `POST /posts/{id}/comments` → `GET /posts/{id}` 순서로 호출해 보면 관계가 연결되는 흐름을 볼 수 있습니다.

### 5-7. 확인 결과 (2026-12-04)

| 확인 | 결과 |
|---|---|
| `community` 스키마에 users·posts·comments 생성, FK 3개 모두 `ON DELETE CASCADE` | 통과 |
| 회원가입 응답에 비밀번호 없음 / 중복 409 / 형식 오류 422 / 로그인 200·401 | 통과 |
| 글 → 댓글 2개 → 목록 댓글 수 2 → 상세 조회수 +1 → 수정 → 삭제 시 댓글도 삭제 | 통과 |
| 유저 삭제 시 그 유저의 글도 삭제 | 통과 |
| 게시물 목록 SELECT 2번 (N+1 없음) | 통과 |
| `python -m app.seed --reset` | 유저 3 · 게시물 4 · 댓글 6 입력, 한글 정상 |

`pytest`: **6 passed**
