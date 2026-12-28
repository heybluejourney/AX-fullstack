"""
routers/comments.py : 댓글 API

  POST   /posts/{post_id}/comments   댓글 작성 (게시물·작성자가 없으면 404)
  GET    /posts/{post_id}/comments   한 게시물의 댓글 목록
  DELETE /comments/{comment_id}      댓글 삭제

주소 설계 : 댓글은 "게시물에 속한" 데이터라서 작성·목록은 /posts/{post_id}/comments 아래에 둔다.
           (이런 모양을 "중첩 리소스" 라고 한다) 삭제는 댓글 id 만 있으면 되므로 /comments/{id}.
           주소 앞부분이 서로 달라서 이 파일은 APIRouter 에 prefix 를 주지 않았다.

[사용 라이브러리] fastapi (0.165.1), SQLAlchemy (2.1.9) — 설명은 main.py / database.py 상단 참고
"""

# ── 외부 라이브러리 ─────────────────────────────
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

# ── 우리 프로젝트 파일 ──────────────────────────
from ..database import get_db
from ..models import Comment, Post, User
from ..schemas import CommentCreate, CommentRead, ErrorRead

router = APIRouter(tags=["comments"])

NOT_FOUND = {404: {"model": ErrorRead, "description": "해당 게시물·유저·댓글이 없음"}}


@router.post(
    "/posts/{post_id}/comments",
    summary="댓글 작성",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
    responses=NOT_FOUND,
)
def create_comment(post_id: int, payload: CommentCreate, db: Session = Depends(get_db)):
    """게시물(`post_id`)에 댓글을 답니다. 게시물이나 작성자 유저가 없으면 **404**."""
    if db.get(Post, post_id) is None:
        raise HTTPException(404, "게시물이 없습니다")
    if db.get(User, payload.author_id) is None:
        raise HTTPException(404, "작성자 유저가 없습니다")

    comment = Comment(post_id=post_id, **payload.model_dump())
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@router.get(
    "/posts/{post_id}/comments",
    summary="댓글 목록",
    response_model=list[CommentRead],
    responses=NOT_FOUND,
)
def list_comments(post_id: int, db: Session = Depends(get_db)):
    """게시물의 댓글을 작성 순으로 돌려줍니다. 작성자는 `selectinload` 로 한꺼번에 불러옵니다 (N+1 방지)."""
    if db.get(Post, post_id) is None:
        raise HTTPException(404, "게시물이 없습니다")
    stmt = (
        select(Comment)
        .where(Comment.post_id == post_id)
        .options(selectinload(Comment.author))
        .order_by(Comment.id)
    )
    return db.execute(stmt).scalars().all()


@router.delete(
    "/comments/{comment_id}",
    summary="댓글 삭제",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
)
def delete_comment(comment_id: int, db: Session = Depends(get_db)):
    """댓글 1개를 삭제합니다. 없으면 **404**."""
    comment = db.get(Comment, comment_id)
    if comment is None:
        raise HTTPException(404, "댓글이 없습니다")
    db.delete(comment)
    db.commit()
