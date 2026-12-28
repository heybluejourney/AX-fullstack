"""
schemas.py : API 로 주고받는 데이터 모양 정의 (Pydantic)

ORM 모델(models.py)과 무엇이 다른가?
  - models.py  (SQLAlchemy) : "DB 테이블" 의 모양      → DB 와 대화할 때 사용
  - schemas.py (Pydantic)   : "요청/응답 JSON" 의 모양 → 클라이언트와 대화할 때 사용
  둘을 나누면 DB 에만 있어야 할 값(예: 비밀번호)을 응답에서 숨기거나,
  요청에서 받으면 안 되는 값(예: id, created_at)을 막을 수 있다.

[Swagger 와의 관계]
  FastAPI 는 이 클래스들을 읽어서 Swagger 문서(/docs)의 "Schemas" 와 요청/응답 예시를 자동으로 만든다.
  - Field(description=...) : Swagger 에서 각 필드 아래에 보이는 설명
  - Field(examples=[...])  : Swagger 의 "Example Value" 와 "Try it out" 기본 입력값

[사용 라이브러리]
  - pydantic (2.14.4) : fastapi 설치 시 함께 설치됨. 데이터 형식 검사(검증) 라이브러리.
  - email-validator (2.4.0) : fastapi[standard] 에 포함. pydantic 의 EmailStr(이메일 형식 검사)이 내부에서 사용.
  ※ datetime 은 파이썬 기본 내장 모듈
"""

# ── 기본 내장 모듈 ──────────────────────────────
from datetime import datetime

# ── 외부 라이브러리 ─────────────────────────────
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class MemoCreate(BaseModel):
    """메모 생성 요청(POST) 때 클라이언트가 보내는 JSON. id·created_at 은 DB 가 만드므로 받지 않는다."""
    # min_length / max_length : 1~100자가 아니면 FastAPI 가 자동으로 422 에러를 돌려준다
    title: str = Field(
        min_length=1, max_length=100,
        description="메모 제목 (1~100자)",
        examples=["ORM 첫 실습"],
    )
    content: str | None = Field(
        default=None,
        description="메모 내용 (생략 가능)",
        examples=["SQLAlchemy 로 PostgreSQL 에 INSERT 해 보기"],
    )


class MemoRead(BaseModel):
    """메모 조회 응답 JSON."""
    # from_attributes=True : ORM 객체(memo.title 처럼 속성으로 접근)를 그대로 넣어도 변환되게 한다.
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="메모 번호 (DB 가 자동 부여)", examples=[1])
    title: str = Field(description="메모 제목", examples=["ORM 첫 실습"])
    content: str | None = Field(description="메모 내용", examples=["SQLAlchemy 로 PostgreSQL 에 INSERT 해 보기"])
    created_at: datetime = Field(description="작성 시각 (DB 의 now() 로 자동 기록)")


class HealthRead(BaseModel):
    """DB 연결 확인(/health/db) 응답 JSON."""
    status: str = Field(description="연결 성공 시 ok", examples=["ok"])
    database: str = Field(description="현재 접속한 DB 이름", examples=["crawling"])
    version: str = Field(description="PostgreSQL 버전", examples=["PostgreSQL 19.0 on x86_64-windows"])


class ErrorRead(BaseModel):
    """에러 응답 JSON. HTTPException(detail=...) 이 이 모양으로 나간다. Swagger 에 404 예시를 보여주기 위해 정의."""
    detail: str = Field(examples=["메모가 없습니다"])


# ═════════════════════════════════════════════════════════════
# 커뮤니티 예시 : 유저 · 게시물 · 댓글
# ═════════════════════════════════════════════════════════════
# 이름 규칙
#   XxxCreate : 생성 요청(POST) 때 받는 JSON
#   XxxUpdate : 수정 요청(PATCH) 때 받는 JSON (보낸 필드만 바꾼다)
#   XxxRead   : 응답으로 돌려주는 JSON
#
# 응답 안에 다른 객체를 "중첩" 할 수 있다.
#   PostRead.author 가 UserBrief 이므로 응답은 {"id":1, ..., "author": {"id":3, "username":"gina"}} 모양이 된다.
#   ORM 의 relationship(post.author) 을 from_attributes=True 가 그대로 따라가서 채워 준다.

# ── 유저 ─────────────────────────────────────
class UserCreate(BaseModel):
    """회원가입 요청. 비밀번호 원문은 여기서만 받고, DB 에는 해시로 저장한다."""
    # pattern : 정규식. 영문·숫자·밑줄(_)만 허용, 3~30자
    username: str = Field(
        pattern=r"^[A-Za-z0-9_]{3,30}$",
        description="아이디 (영문·숫자·_ 3~30자, 중복 불가)",
        examples=["gina_song"],
    )
    # EmailStr : 이메일 형식인지 검사해 주는 타입 (email-validator 라이브러리 필요 → fastapi[standard] 에 포함)
    email: EmailStr = Field(description="이메일 (중복 불가)", examples=["gina@example.com"])
    password: str = Field(
        min_length=8, max_length=100,
        description="비밀번호 (8~100자). 응답에는 절대 포함되지 않는다",
        examples=["community1234"],
    )


class UserLogin(BaseModel):
    """로그인(비밀번호 확인) 요청."""
    username: str = Field(examples=["gina_song"])
    password: str = Field(examples=["community1234"])


class UserBrief(BaseModel):
    """게시물·댓글 안에 "작성자" 로 짧게 보여줄 때 쓰는 유저 정보."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    username: str = Field(examples=["gina_song"])


class UserRead(UserBrief):
    """유저 조회 응답. UserBrief 를 상속해서 id·username 에 필드를 더한다.
    password_hash 는 여기 없으므로 응답에서 자동으로 빠진다 ← 모델/스키마를 나누는 가장 큰 이유."""
    email: str = Field(examples=["gina@example.com"])
    created_at: datetime


# ── 댓글 ─────────────────────────────────────
class CommentCreate(BaseModel):
    """댓글 작성 요청. 어느 게시물인지는 주소(/posts/{post_id}/comments)로 받는다.
    ※ 로그인 기능이 없는 예제라서 작성자 id 를 직접 받는다. (실무에서는 로그인 토큰에서 꺼낸다)"""
    author_id: int = Field(description="작성자 유저 id", examples=[1])
    content: str = Field(min_length=1, max_length=1000, description="댓글 내용 (1~1000자)", examples=["좋은 글 감사합니다!"])


class CommentRead(BaseModel):
    """댓글 응답."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    post_id: int = Field(examples=[1])
    content: str = Field(examples=["좋은 글 감사합니다!"])
    created_at: datetime
    author: UserBrief = Field(description="작성자 (comment.author relationship 에서 채워짐)")


# ── 게시물 ───────────────────────────────────
class PostCreate(BaseModel):
    """게시물 작성 요청. ※ 로그인 기능이 없는 예제라서 작성자 id 를 직접 받는다."""
    author_id: int = Field(description="작성자 유저 id", examples=[1])
    title: str = Field(min_length=1, max_length=200, description="제목 (1~200자)", examples=["FastAPI 커뮤니티 첫 글"])
    content: str = Field(min_length=1, description="본문", examples=["ORM 으로 게시판을 만들어 봤습니다."])


class PostUpdate(BaseModel):
    """게시물 수정 요청(PATCH). 보낸 필드만 바뀌고, 안 보낸 필드는 그대로 둔다."""
    title: str | None = Field(default=None, min_length=1, max_length=200, examples=["제목 수정"])
    content: str | None = Field(default=None, min_length=1, examples=["본문 수정"])


class PostSummary(BaseModel):
    """게시물 "목록" 의 한 줄. 본문 대신 댓글 수를 보여준다."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    title: str = Field(examples=["FastAPI 커뮤니티 첫 글"])
    view_count: int = Field(description="조회수", examples=[0])
    comment_count: int = Field(description="댓글 수 (SQL 의 COUNT 로 계산)", examples=[2])
    created_at: datetime
    author: UserBrief


class PostRead(BaseModel):
    """게시물 1개 응답 (본문 포함, 댓글 제외)."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    title: str = Field(examples=["FastAPI 커뮤니티 첫 글"])
    content: str = Field(examples=["ORM 으로 게시판을 만들어 봤습니다."])
    view_count: int = Field(examples=[0])
    created_at: datetime
    updated_at: datetime
    author: UserBrief


class PostDetail(PostRead):
    """게시물 상세 응답 = PostRead + 댓글 목록."""
    comments: list[CommentRead] = Field(description="댓글 목록 (작성 순)")
