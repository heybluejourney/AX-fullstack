"""
routers/posts.py : 게시물 API

  POST   /posts           게시물 작성   (작성자 유저가 없으면 404)
  GET    /posts           게시물 목록   (작성자 이름 + 댓글 수 포함, ?author_id= 로 특정 유저 글만)
  GET    /posts/{id}      게시물 상세   (조회수 +1, 본문 + 댓글 목록 포함)
  PATCH  /posts/{id}      게시물 수정   (보낸 필드만 수정, updated_at 자동 갱신)
  DELETE /posts/{id}      게시물 삭제   (댓글도 ON DELETE CASCADE 로 같이 삭제)

★ 이 파일의 핵심 : N+1 문제와 eager loading(미리 불러오기)
  게시물 20개 목록에서 각 글의 작성자 이름(post.author.username)을 보여준다고 하자.
  아무 옵션 없이 쓰면 SQLAlchemy 는 "필요할 때 그때그때" 불러온다(lazy loading).
    SELECT * FROM posts LIMIT 20;               ← 1번
    SELECT * FROM users WHERE id = 3;           ← 글마다 1번씩
    SELECT * FROM users WHERE id = 7;              → 총 20번 (N번)
    ...
  → 이것이 "N+1 문제". 글이 많을수록 SQL 이 폭증한다.

  해결 : .options(selectinload(Post.author))
    SELECT * FROM posts LIMIT 20;                         ← 1번
    SELECT * FROM users WHERE id IN (3, 7, 12, ...);      ← 1번 (한꺼번에)
  → 글이 몇 개든 SQL 2번. 서버 터미널(echo=True)에서 직접 비교해 보자.

[사용 라이브러리] fastapi (0.165.1), SQLAlchemy (2.1.9) — 설명은 main.py / database.py 상단 참고
"""

# ── 외부 라이브러리 ─────────────────────────────
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

# ── 우리 프로젝트 파일 ──────────────────────────
from ..database import get_db
from ..models import Comment, Post, User
from ..schemas import ErrorRead, PostCreate, PostDetail, PostRead, PostSummary, PostUpdate, UserBrief

router = APIRouter(prefix="/posts", tags=["posts"])

NOT_FOUND = {404: {"model": ErrorRead, "description": "해당 게시물(또는 작성자 유저)이 없음"}}


@router.post(
    "",
    summary="게시물 작성",
    response_model=PostRead,
    status_code=status.HTTP_201_CREATED,
    responses=NOT_FOUND,
)
def create_post(payload: PostCreate, db: Session = Depends(get_db)):
    """
    게시물을 작성합니다. `author_id` 유저가 없으면 **404**.

    - 외래키(FK) 때문에 없는 유저 id 로는 DB 가 INSERT 를 거부한다.
      그 전에 먼저 확인해서 500 에러 대신 친절한 404 를 돌려준다.
    """
    if db.get(User, payload.author_id) is None:
        raise HTTPException(404, "작성자 유저가 없습니다")
    post = Post(**payload.model_dump())
    db.add(post)
    db.commit()
    db.refresh(post)
    return post  # 응답의 author 는 post.author relationship 이 (lazy loading 으로) 채운다


@router.get("", summary="게시물 목록", response_model=list[PostSummary])
def list_posts(
    author_id: int | None = Query(None, description="이 유저가 쓴 글만 보기 (생략하면 전체)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    최신 글부터 돌려줍니다. 각 글에 **작성자**와 **댓글 수**가 함께 들어 있습니다.

    - 댓글 수 : `LEFT OUTER JOIN comments` + `GROUP BY posts.id` + `COUNT(comments.id)`
    - 작성자  : `selectinload(Post.author)` → N+1 없이 SQL 1번으로 한꺼번에
    """
    # select(Post, func.count(...)) : 결과 한 행이 (Post 객체, 댓글 수) 두 칸이 된다
    # outerjoin : 댓글이 0개인 글도 빠지지 않게 LEFT OUTER JOIN (그냥 join 이면 댓글 없는 글이 사라짐)
    # COUNT(Comment.id) : COUNT(*) 가 아니라 Comment.id 를 세야 댓글 없는 글이 1 이 아니라 0 이 된다 (NULL 은 안 셈)
    stmt = (
        select(Post, func.count(Comment.id).label("comment_count"))
        .outerjoin(Post.comments)
        .group_by(Post.id)
        .options(selectinload(Post.author))  # ← N+1 방지
        .order_by(Post.id.desc())
        .offset(skip)
        .limit(limit)
    )
    if author_id is not None:
        stmt = stmt.where(Post.author_id == author_id)

    rows = db.execute(stmt).all()  # [(Post, 3), (Post, 0), ...]
    # PostSummary 에는 comment_count 가 있지만 Post 객체에는 없으므로 직접 조립한다
    return [
        PostSummary(
            id=post.id,
            title=post.title,
            view_count=post.view_count,
            comment_count=count,
            created_at=post.created_at,
            author=UserBrief.model_validate(post.author),  # ORM 객체 → Pydantic (from_attributes)
        )
        for post, count in rows
    ]


@router.get("/{post_id}", summary="게시물 상세", response_model=PostDetail, responses=NOT_FOUND)
def get_post(post_id: int, db: Session = Depends(get_db)):
    """
    게시물 1개를 본문·댓글과 함께 돌려주고, **조회수를 1 올립니다**.

    - 조회수 : `UPDATE posts SET view_count = view_count + 1` (DB 안에서 더하기 → 동시에 여러 명이 봐도 숫자가 안 꼬임)
    - 댓글과 댓글 작성자까지 `selectinload` 로 미리 불러온다
    """
    # 1) 조회수 +1
    #    파이썬에서 post.view_count += 1 로 하면 "읽고 → 더하고 → 쓰는" 사이에
    #    다른 요청이 끼어들어 숫자가 덜 올라갈 수 있다. DB 에게 더하기를 맡기면 안전하다.
    #    updated_at=Post.updated_at : 모델의 onupdate=func.now() 는 이런 UPDATE 문에도 자동으로 붙는다.
    #    조회는 "수정" 이 아니므로 updated_at 을 자기 값 그대로 다시 넣어서 바뀌지 않게 막는다.
    result = db.execute(
        update(Post)
        .where(Post.id == post_id)
        .values(view_count=Post.view_count + 1, updated_at=Post.updated_at)
    )
    if result.rowcount == 0:  # 바뀐 행이 0개 = 그런 게시물이 없음
        raise HTTPException(404, "게시물이 없습니다")
    db.commit()

    # 2) 게시물 + 작성자 + 댓글 + 댓글 작성자 를 한 번에 준비
    #    selectinload(Post.comments).selectinload(Comment.author) : 댓글을 불러온 뒤, 그 댓글들의 작성자도 이어서 불러온다
    stmt = (
        select(Post)
        .where(Post.id == post_id)
        .options(
            selectinload(Post.author),
            selectinload(Post.comments).selectinload(Comment.author),
        )
    )
    return db.execute(stmt).scalar_one()


@router.patch("/{post_id}", summary="게시물 수정", response_model=PostRead, responses=NOT_FOUND)
def update_post(post_id: int, payload: PostUpdate, db: Session = Depends(get_db)):
    """
    보낸 필드(`title`, `content`)만 수정합니다. `updated_at` 은 자동으로 현재 시각이 됩니다.

    - ORM: 객체 속성을 바꾸고 `commit()` → **UPDATE** (바뀐 컬럼만 SET 에 들어간다)
    """
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(404, "게시물이 없습니다")

    # exclude_unset=True : 요청 JSON 에 "보내지 않은" 필드는 빼고 dict 로 만든다
    # exclude_none=True  : null 로 보낸 필드도 뺀다 (NOT NULL 컬럼에 NULL 이 들어가는 것을 막음)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in changes.items():
        setattr(post, field, value)  # setattr(객체, "title", 값) == post.title = 값

    db.commit()
    db.refresh(post)  # DB 가 바꾼 updated_at 을 다시 읽어 옴
    return post


@router.delete(
    "/{post_id}", summary="게시물 삭제", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND
)
def delete_post(post_id: int, db: Session = Depends(get_db)):
    """게시물을 삭제합니다. 달린 **댓글도 함께 삭제**됩니다 (`ON DELETE CASCADE`)."""
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(404, "게시물이 없습니다")
    db.delete(post)
    db.commit()
