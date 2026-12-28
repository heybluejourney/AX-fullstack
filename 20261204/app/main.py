"""
main.py : FastAPI 앱 (ORM 연결 확인 + Swagger 문서)

실행 방법 (20261204 폴더에서):
    fastapi dev app/main.py

API 문서 (FastAPI 가 코드만 보고 자동으로 만들어 준다)
  - http://127.0.0.1:8000/docs          : Swagger UI  — 화면에서 API 를 직접 호출해 볼 수 있음 (Try it out)
  - http://127.0.0.1:8000/redoc         : ReDoc       — 읽기 전용, 문서 보기에 좋은 형태
  - http://127.0.0.1:8000/openapi.json  : OpenAPI 명세 원본(JSON). 위 두 화면은 이 파일을 그려 주는 것

Swagger 에 보이는 내용은 어디서 오나?
  FastAPI(...) 의 title / description / version / openapi_tags  → 문서 맨 위 소개 + 태그(그룹) 설명
  @app.get(..., tags=, summary=, response_model=, responses=)    → 각 API 의 그룹·한 줄 제목·응답 모양
  라우터 함수의 docstring                                         → 각 API 를 펼쳤을 때 보이는 상세 설명
  schemas.py 의 Field(description=, examples=)                    → 요청/응답 필드 설명과 예시 값

엔드포인트
  GET    /health/db   : DB 연결 확인 (SELECT 1, 접속한 DB 이름·버전)
  POST   /memos       : 메모 생성   (ORM: db.add + commit    → INSERT)
  GET    /memos       : 메모 목록   (ORM: select(Memo)       → SELECT)
  GET    /memos/{id}  : 메모 1개    (ORM: db.get             → SELECT ... WHERE id=)
  DELETE /memos/{id}  : 메모 삭제   (ORM: db.delete + commit → DELETE)

  커뮤니티 예시 (유저·게시물·댓글) 는 routers/ 폴더에 기능별로 나눠 두고 아래에서 include_router 로 붙인다.
    routers/users.py    : /users ...
    routers/posts.py    : /posts ...
    routers/comments.py : /posts/{id}/comments, /comments/{id}

[사용 라이브러리]
  - fastapi (0.165.1) : 파이썬 웹 API 프레임워크. Swagger UI / ReDoc 문서를 자동 생성한다.
                        `fastapi[standard]` 로 설치하면 개발 서버(uvicorn 0.55.0)와
                        `fastapi dev` 명령어가 함께 설치된다.
  - SQLAlchemy (2.1.9): ORM (database.py 상단 참고)
  ※ contextlib 는 파이썬 기본 내장 모듈
"""

# ── 기본 내장 모듈 ──────────────────────────────
from contextlib import asynccontextmanager

# ── 외부 라이브러리 ─────────────────────────────
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

# ── 우리 프로젝트 파일 ──────────────────────────
from .database import Base, engine, get_db
from .models import COMMUNITY_SCHEMA, SCHEMA, Memo
from .routers import comments, posts, users
from .schemas import ErrorRead, HealthRead, MemoCreate, MemoRead


# ─────────────────────────────────────────────
# 앱 시작/종료 시 할 일 (lifespan)
# ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    yield 앞 = 서버가 켜질 때 1번 실행, yield 뒤 = 서버가 꺼질 때 1번 실행.

    create_all() : Base 를 상속한 모든 모델을 보고 "없는 테이블만" CREATE TABLE 한다.
                   (이미 있는 테이블은 건드리지 않음. 컬럼 변경은 반영 안 됨 → 실무에서는 Alembic 사용)
    """
    # engine.begin() : 트랜잭션을 열고, 블록이 끝나면 자동 commit (에러 시 rollback)
    with engine.begin() as conn:
        # create_all 은 스키마는 만들지 않으므로 직접 만든다
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))            # orm_lab   (memo)
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {COMMUNITY_SCHEMA}"))  # community (users·posts·comments)
        # 테이블끼리 FK 로 연결되어 있어도 create_all 이 순서(users → posts → comments)를 알아서 정한다
        Base.metadata.create_all(conn)
    yield
    engine.dispose()  # 서버 종료 시 커넥션 풀 정리


# ─────────────────────────────────────────────
# Swagger 문서 설정
# ─────────────────────────────────────────────
# openapi_tags : Swagger 화면에서 API 를 묶는 "그룹(태그)" 의 순서와 설명.
#                각 라우터에 tags=["memos"] 처럼 붙이면 해당 그룹 아래에 표시된다.
TAGS_METADATA = [
    {"name": "health", "description": "서버와 DB 연결 상태 확인"},
    {"name": "memos", "description": "메모 CRUD — ORM(SQLAlchemy) 동작 확인용 연습 API (`orm_lab.memo` 테이블)"},
    {"name": "users", "description": "커뮤니티 회원 — `community.users` (비밀번호는 해시로 저장)"},
    {"name": "posts", "description": "커뮤니티 게시물 — `community.posts` (users 1 : N posts)"},
    {"name": "comments", "description": "커뮤니티 댓글 — `community.comments` (posts 1 : N comments, users 1 : N comments)"},
]

# description 은 마크다운 문법을 쓸 수 있다 (Swagger 문서 맨 위에 표시)
DESCRIPTION = """
**FastAPI + SQLAlchemy ORM + PostgreSQL** 연결 연습용 API 입니다.

1. 먼저 **health → GET /health/db** 를 실행해서 `"status": "ok"` 가 나오는지 확인하세요.
2. 각 API 를 펼친 뒤 **Try it out → Execute** 를 누르면 실제로 호출됩니다.
3. 서버 터미널에는 ORM 이 만든 SQL 이 출력됩니다 (`echo=True`).

**커뮤니티 예시 사용 순서** : `POST /users` (회원가입) → `POST /posts` (글쓰기) → `POST /posts/{id}/comments` (댓글) → `GET /posts/{id}` (상세)
"""

app = FastAPI(
    title="ORM 연결 연습 API",
    description=DESCRIPTION,
    version="0.2.0",
    openapi_tags=TAGS_METADATA,
    lifespan=lifespan,
    # Swagger UI 화면 옵션
    #   docExpansion="list"       : 처음 열었을 때 API 목록만 펼쳐 보이기
    #   tryItOutEnabled=True      : "Try it out" 버튼을 누르지 않아도 바로 입력·실행 가능
    #   displayRequestDuration    : 실행 후 응답에 걸린 시간 표시
    swagger_ui_parameters={
        "docExpansion": "list",
        "tryItOutEnabled": True,
        "displayRequestDuration": True,
    },
)

# 404 응답을 Swagger 에 표시하기 위한 공통 설정
# responses= 에 넣으면 문서에 "이 API 는 404 도 돌려줄 수 있다" 와 그 모양(ErrorRead)이 보인다.
NOT_FOUND = {404: {"model": ErrorRead, "description": "해당 id 의 메모가 없음"}}


# ─────────────────────────────────────────────
# DB 연결 확인
# ─────────────────────────────────────────────
@app.get("/health/db", tags=["health"], summary="DB 연결 확인", response_model=HealthRead)
def health_db(db: Session = Depends(get_db)):
    """
    `SELECT 1` 을 실행해 DB 에 접속되는지 확인하고, 접속한 DB 이름과 PostgreSQL 버전을 돌려줍니다.
    """
    # (위 docstring 은 Swagger 에서 API 를 펼쳤을 때 설명으로 보인다)
    # Depends(get_db) : FastAPI 가 get_db() 를 대신 호출해서 세션을 db 에 넣어 준다 (의존성 주입).
    # text("...")     : ORM 대신 원시 SQL 을 직접 실행하고 싶을 때 쓰는 방법.
    db.execute(text("SELECT 1"))  # 실패하면 여기서 예외 발생 → 500 에러
    row = db.execute(text("SELECT current_database(), version()")).one()
    return {"status": "ok", "database": row[0], "version": row[1].split(",")[0]}


# ─────────────────────────────────────────────
# CRUD 예제
# ─────────────────────────────────────────────
# response_model : 반환값을 이 Pydantic 모양으로 변환·검증해서 JSON 으로 보낸다. (Swagger 응답 예시도 이걸로 생성)
# summary        : Swagger 목록에 보이는 한 줄 제목
@app.post(
    "/memos",
    tags=["memos"],
    summary="메모 생성",
    response_model=MemoRead,
    status_code=status.HTTP_201_CREATED,
)
def create_memo(payload: MemoCreate, db: Session = Depends(get_db)):
    """
    새 메모를 저장합니다. `id` 와 `created_at` 은 DB 가 자동으로 채웁니다.

    - ORM: `db.add(memo)` → `db.commit()` → **INSERT**
    - 제목이 비어 있거나 100자를 넘으면 **422** 에러
    """
    memo = Memo(**payload.model_dump())  # model_dump() : Pydantic 객체 → dict  → ** 로 풀어서 전달
    db.add(memo)       # 세션에 "추가 예정" 으로 등록 (아직 SQL 실행 X)
    db.commit()        # 이때 INSERT 실행 + 트랜잭션 확정
    db.refresh(memo)   # DB 가 만든 id, created_at 값을 다시 읽어 객체에 채움
    return memo


@app.get("/memos", tags=["memos"], summary="메모 목록", response_model=list[MemoRead])
def list_memos(db: Session = Depends(get_db)):
    """
    모든 메모를 id 순서로 돌려줍니다.

    - ORM: `select(Memo).order_by(Memo.id)` → **SELECT**
    """
    # .scalars() → 결과 행에서 Memo 객체만 꺼냄,  .all() → 리스트로
    stmt = select(Memo).order_by(Memo.id)
    return db.execute(stmt).scalars().all()


@app.get(
    "/memos/{memo_id}",
    tags=["memos"],
    summary="메모 1개 조회",
    response_model=MemoRead,
    responses=NOT_FOUND,
)
def get_memo(memo_id: int, db: Session = Depends(get_db)):
    """
    id 로 메모 1개를 조회합니다. 없으면 **404**.

    - ORM: `db.get(Memo, memo_id)` → **SELECT ... WHERE id = ?**
    """
    memo = db.get(Memo, memo_id)  # 기본키로 1건 조회. 없으면 None
    if memo is None:
        raise HTTPException(status_code=404, detail="메모가 없습니다")
    return memo


@app.delete(
    "/memos/{memo_id}",
    tags=["memos"],
    summary="메모 삭제",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
)
def delete_memo(memo_id: int, db: Session = Depends(get_db)):
    """
    id 로 메모를 삭제합니다. 성공하면 내용 없이 **204**, 없으면 **404**.

    - ORM: `db.delete(memo)` → `db.commit()` → **DELETE**
    """
    memo = db.get(Memo, memo_id)
    if memo is None:
        raise HTTPException(status_code=404, detail="메모가 없습니다")
    db.delete(memo)  # 삭제 예정 등록
    db.commit()      # DELETE 실행


# ─────────────────────────────────────────────
# 커뮤니티 예시 라우터 연결
# ─────────────────────────────────────────────
# include_router : 다른 파일에서 만든 APIRouter 의 API 들을 이 앱에 등록한다.
# (각 router 에 prefix·tags 를 이미 정해 두었으므로 여기서는 붙이기만 하면 된다)
app.include_router(users.router)
app.include_router(posts.router)
app.include_router(comments.router)
