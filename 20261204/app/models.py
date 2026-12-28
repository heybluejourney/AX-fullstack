"""
models.py : ORM 모델 정의 (파이썬 클래스 = DB 테이블)

  클래스 1개    → 테이블 1개
  클래스 속성   → 컬럼
  객체 1개      → 행(row) 1개

  1) 연습용 테이블 `orm_lab.memo`  — 연결이 잘 되는지 확인용 (테이블 1개, 관계 없음)
  2) 커뮤니티 예시 `community.users / posts / comments` — 테이블 3개를 외래키(FK)로 연결
기존 데이터(public 스키마 등)와 섞이지 않도록 각각 별도 스키마에 둔다.

처음 나오는 개념
  - ForeignKey   : 다른 테이블의 PK 를 가리키는 컬럼 (DB 의 REFERENCES 제약조건)
  - relationship : FK 를 따라가서 "연결된 객체" 를 속성처럼 꺼내 쓰게 해 주는 ORM 기능
                   (post.author.username, user.posts 처럼 SQL JOIN 없이 접근)

[사용 라이브러리] SQLAlchemy (2.1.9) — 설치 방법은 database.py 상단 참고
  ※ datetime 은 파이썬 기본 내장 모듈
"""

# ── 기본 내장 모듈 ──────────────────────────────
from datetime import datetime

# ── 외부 라이브러리 ─────────────────────────────
from sqlalchemy import ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

# ── 우리 프로젝트 파일 ──────────────────────────
from .database import Base

# 연습용 스키마 이름 (main.py 에서 앱 시작 시 CREATE SCHEMA IF NOT EXISTS 로 만든다)
SCHEMA = "orm_lab"


class Memo(Base):
    """메모 테이블. 아래 클래스는 다음 SQL 과 같은 뜻이다.

    CREATE TABLE orm_lab.memo (
        id          SERIAL PRIMARY KEY,
        title       VARCHAR(100) NOT NULL,
        content     TEXT,
        created_at  TIMESTAMP NOT NULL DEFAULT now()
    );
    """

    __tablename__ = "memo"                 # 실제 DB 테이블 이름
    __table_args__ = {"schema": SCHEMA}    # 어느 스키마에 만들지

    # Mapped[타입] : 파이썬에서 쓸 타입 (int, str, str | None ...)
    #   → `| None` 이 붙으면 NULL 허용, 안 붙으면 NOT NULL 로 자동 결정된다.
    # mapped_column(...) : DB 컬럼의 세부 옵션
    id: Mapped[int] = mapped_column(primary_key=True)   # 정수 PK → PostgreSQL 이 자동 증가 번호 부여
    title: Mapped[str] = mapped_column(String(100))      # VARCHAR(100) NOT NULL
    content: Mapped[str | None] = mapped_column(Text)    # TEXT, NULL 허용
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now()  # 값을 안 주면 DB 가 now() 로 채운다 (DEFAULT now())
    )

    def __repr__(self) -> str:
        # print(memo) 했을 때 보기 좋게 출력되도록
        return f"<Memo id={self.id} title={self.title!r}>"


# ═════════════════════════════════════════════════════════════
# 커뮤니티 예시 : 유저(users) · 게시물(posts) · 댓글(comments)
# ═════════════════════════════════════════════════════════════
#
#   ┌──────────┐ 1      N ┌──────────┐ 1      N ┌────────────┐
#   │  users   │─────────<│  posts   │─────────<│  comments  │
#   └──────────┘          └──────────┘          └────────────┘
#        │ 1                                          N │
#        └──────────────────────────────────────────────┘
#
#   - 유저 1명은 게시물을 여러 개 쓴다          (users 1 : N posts,    posts.author_id    → users.id)
#   - 게시물 1개에는 댓글이 여러 개 달린다      (posts 1 : N comments, comments.post_id   → posts.id)
#   - 유저 1명은 댓글을 여러 개 쓴다            (users 1 : N comments, comments.author_id → users.id)
#
# 연습용 memo 와 섞이지 않게 별도 스키마 `community` 에 만든다.
COMMUNITY_SCHEMA = "community"


class User(Base):
    """회원 테이블.

    CREATE TABLE community.users (
        id             SERIAL PRIMARY KEY,
        username       VARCHAR(30)  NOT NULL UNIQUE,
        email          VARCHAR(255) NOT NULL UNIQUE,
        password_hash  VARCHAR(200) NOT NULL,
        created_at     TIMESTAMP    NOT NULL DEFAULT now()
    );
    """

    __tablename__ = "users"
    __table_args__ = {"schema": COMMUNITY_SCHEMA}

    id: Mapped[int] = mapped_column(primary_key=True)
    # unique=True : 같은 값이 두 번 들어가지 못하게 DB 가 막는다 (UNIQUE 제약조건)
    username: Mapped[str] = mapped_column(String(30), unique=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    # 비밀번호 "원문" 은 절대 저장하지 않고, 해시(되돌릴 수 없게 변환한 값)만 저장한다 (security.py 참고)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # ── relationship : 컬럼이 아니라 "연결된 객체로 바로 가는 길" ──
    #   user.posts    → 이 유저가 쓴 Post 객체 리스트
    #   user.comments → 이 유저가 쓴 Comment 객체 리스트
    # back_populates : 반대편(Post.author)과 짝을 맺어서, 한쪽을 바꾸면 다른 쪽도 같이 바뀌게 한다.
    # cascade="all, delete-orphan" : 유저를 지우면 그 유저의 게시물·댓글도 ORM 이 같이 지운다.
    # passive_deletes=True : 하위 행 삭제를 ORM 이 하나씩 SELECT/DELETE 하지 않고,
    #                        DB 의 ON DELETE CASCADE 에 맡긴다 (SQL 이 훨씬 적게 나감).
    posts: Mapped[list["Post"]] = relationship(
        back_populates="author", cascade="all, delete-orphan", passive_deletes=True
    )
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="author", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r}>"


class Post(Base):
    """게시물 테이블.

    CREATE TABLE community.posts (
        id          SERIAL PRIMARY KEY,
        author_id   INTEGER NOT NULL REFERENCES community.users(id) ON DELETE CASCADE,
        title       VARCHAR(200) NOT NULL,
        content     TEXT NOT NULL,
        view_count  INTEGER NOT NULL DEFAULT 0,
        created_at  TIMESTAMP NOT NULL DEFAULT now(),
        updated_at  TIMESTAMP NOT NULL DEFAULT now()
    );
    CREATE INDEX ix_community_posts_author_id ON community.posts (author_id);
    """

    __tablename__ = "posts"
    __table_args__ = {"schema": COMMUNITY_SCHEMA}

    id: Mapped[int] = mapped_column(primary_key=True)
    # ForeignKey("스키마.테이블.컬럼") : 외래키(FK). users.id 에 실제로 있는 값만 들어갈 수 있다.
    # ondelete="CASCADE" : DB 차원에서 유저가 삭제되면 그 유저의 게시물도 같이 삭제
    # index=True : author_id 로 검색("이 유저가 쓴 글")이 잦으므로 인덱스를 만든다
    author_id: Mapped[int] = mapped_column(
        ForeignKey(f"{COMMUNITY_SCHEMA}.users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    view_count: Mapped[int] = mapped_column(server_default="0")  # DEFAULT 0
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # onupdate=func.now() : ORM 으로 UPDATE 할 때마다 수정 시각을 자동으로 now() 로 바꾼다
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    # post.author   → 글쓴이 User 객체 1개
    # post.comments → 이 글에 달린 Comment 객체 리스트 (order_by 로 작성 순 정렬)
    author: Mapped["User"] = relationship(back_populates="posts")
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Comment.id",
    )

    def __repr__(self) -> str:
        return f"<Post id={self.id} title={self.title!r}>"


class Comment(Base):
    """댓글 테이블.

    CREATE TABLE community.comments (
        id          SERIAL PRIMARY KEY,
        post_id     INTEGER NOT NULL REFERENCES community.posts(id) ON DELETE CASCADE,
        author_id   INTEGER NOT NULL REFERENCES community.users(id) ON DELETE CASCADE,
        content     TEXT NOT NULL,
        created_at  TIMESTAMP NOT NULL DEFAULT now()
    );
    """

    __tablename__ = "comments"
    __table_args__ = {"schema": COMMUNITY_SCHEMA}

    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(
        ForeignKey(f"{COMMUNITY_SCHEMA}.posts.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[int] = mapped_column(
        ForeignKey(f"{COMMUNITY_SCHEMA}.users.id", ondelete="CASCADE"), index=True
    )
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    post: Mapped["Post"] = relationship(back_populates="comments")
    author: Mapped["User"] = relationship(back_populates="comments")

    def __repr__(self) -> str:
        return f"<Comment id={self.id} post_id={self.post_id}>"
