"""community3 커뮤니티 API (FastAPI).

실행:  uvicorn main:app --reload
문서:  http://127.0.0.1:8000/docs
"""
from decimal import Decimal
from typing import Iterator

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from psycopg.rows import dict_row

import verify
from db import connect
from schemas import (Category, CategoryCreate, Comment, CommentCreate, LikeCreate, LikeResult, Post, PostCreate,
                     PostDetail, PostPage,
                     PostUpdate, Report, ReportCreate, ReportReason, Stats, User,
                     UserCreate, UserDetail, UserPage, VerifyResult)

app = FastAPI(title="community3 커뮤니티 API", version="1.0.0")


def get_conn() -> Iterator[psycopg.Connection]:
    """요청마다 연결 1개. 정상 종료 시 커밋, 예외 시 롤백."""
    with connect() as conn:
        conn.row_factory = dict_row
        yield conn


Conn = Depends(get_conn)

# comment_count 는 '보이는' 댓글만 센다 (숨김 댓글 제외)
POST_SELECT = """
    SELECT p.id, p.user_id, u.nickname AS author, p.category_id, pc.name AS category, p.title, p.content, p.view_count,
           p.created_at,
           (SELECT COUNT(*) FROM comments c
             WHERE c.post_id = p.id AND NOT c.is_deleted) AS comment_count,
           (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS like_count
    FROM posts p JOIN users u ON u.id = p.user_id
    JOIN posts_category pc ON pc.id = p.category_id
"""
COMMENT_SELECT = """
    SELECT c.id, c.post_id, c.user_id, u.nickname AS author, c.content, c.created_at,
           c.is_deleted, c.deleted_at
    FROM comments c JOIN users u ON u.id = c.user_id
"""
REPORT_SELECT = """
    SELECT r.id, r.post_id, r.user_id, u.nickname AS reporter, r.reason_code,
           rr.label AS reason_label, r.detail, r.created_at
    FROM post_reports r
    JOIN users u           ON u.id = r.user_id
    JOIN report_reasons rr ON rr.code = r.reason_code
"""


def error_doc(**codes: str) -> dict:
    """Swagger 에 4xx 응답을 표시하기 위한 responses 사전."""
    return {int(code[1:]): {"description": desc} for code, desc in codes.items()}


def ensure_exists(conn, table: str, row_id: int, label: str) -> None:
    if not conn.execute(f"SELECT 1 FROM {table} WHERE id = %s", (row_id,)).fetchone():
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label} {row_id} 없음")


# ======================= 상태 / 검산 =======================
@app.get("/stats", response_model=Stats, tags=["검산"])
def stats(conn=Conn):
    """테이블별 건수 (댓글은 전체 / 보이는 / 숨김 으로 구분)."""
    return conn.execute("""
        SELECT (SELECT COUNT(*) FROM users) AS users,
               (SELECT COUNT(*) FROM posts) AS posts,
               COUNT(*)                              AS comments,
               COUNT(*) FILTER (WHERE NOT is_deleted) AS visible_comments,
               COUNT(*) FILTER (WHERE is_deleted)     AS hidden_comments
        FROM comments
    """).fetchone()


@app.get("/verify", response_model=VerifyResult, tags=["검산"])
def run_verify():
    """verify.py 의 검산 항목 전체를 그대로 실행해 결과를 돌려준다."""
    checks = verify.collect_checks()
    for c in checks:  # SUM() 결과(Decimal)를 JSON용 int로
        for k in ("actual", "expected"):
            if isinstance(c[k], Decimal):
                c[k] = int(c[k])
    passed = sum(c["ok"] for c in checks)
    return {"passed": passed, "total": len(checks), "all_ok": passed == len(checks),
            "checks": checks}


# ======================= 유저 =======================
@app.get("/users", response_model=UserPage, tags=["유저"])
def list_users(page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=100), conn=Conn):
    total = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    items = conn.execute(
        "SELECT * FROM users ORDER BY id LIMIT %s OFFSET %s",
        (size, (page - 1) * size)).fetchall()
    return {"total": total, "page": page, "size": size, "items": items}


@app.get("/users/{user_id}", response_model=UserDetail, tags=["유저"])
def get_user(user_id: int, conn=Conn):
    row = conn.execute("""
        SELECT u.*,
               (SELECT COUNT(*) FROM posts p WHERE p.user_id = u.id) AS post_count,
               (SELECT COUNT(*) FROM comments c
                 WHERE c.user_id = u.id AND NOT c.is_deleted) AS comment_count
        FROM users u WHERE u.id = %s
    """, (user_id,)).fetchone()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"유저 {user_id} 없음")
    return row


@app.get("/users/{user_id}/posts", response_model=list[Post], tags=["유저"])
def list_user_posts(user_id: int, conn=Conn):
    ensure_exists(conn, "users", user_id, "유저")
    return conn.execute(POST_SELECT + " WHERE p.user_id = %s ORDER BY p.id",
                        (user_id,)).fetchall()


@app.post("/users", response_model=User, status_code=status.HTTP_201_CREATED, tags=["유저"])
def create_user(body: UserCreate, conn=Conn):
    try:
        return conn.execute("""
            INSERT INTO users (username, email, nickname, gender, created_at)
            VALUES (%s, %s, %s, %s, LOCALTIMESTAMP(0)) RETURNING *
        """, (body.username, body.email, body.nickname, body.gender)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 사용 중인 username 또는 email")


# ======================= 카테고리 =======================
@app.get("/categories", response_model=list[Category], tags=["카테고리"])
def list_categories(conn=Conn):
    return conn.execute("SELECT id, name FROM posts_category ORDER BY id").fetchall()


@app.post("/categories", response_model=Category, status_code=status.HTTP_201_CREATED,
          tags=["카테고리"])
def create_category(body: CategoryCreate, conn=Conn):
    try:
        return conn.execute("INSERT INTO posts_category (name) VALUES (%s) RETURNING id, name",
                            (body.name,)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 존재하는 카테고리 이름")


# ======================= 게시물 =======================
@app.get("/posts", response_model=PostPage, tags=["게시물"])
def list_posts(page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=100),
               user_id: int | None = None,
               category_id: int | None = Query(None, description="카테고리 필터"),
               q: str | None = Query(None, description="제목/본문 검색어"),
               conn=Conn):
    where, params = [], []
    if user_id is not None:
        where.append("p.user_id = %s")
        params.append(user_id)
    if category_id is not None:
        where.append("p.category_id = %s")
        params.append(category_id)
    if q:
        where.append("(p.title ILIKE %s OR p.content ILIKE %s)")
        params += [f"%{q}%", f"%{q}%"]
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""

    total = conn.execute(f"SELECT COUNT(*) AS n FROM posts p{where_sql}", params).fetchone()["n"]
    items = conn.execute(
        POST_SELECT + where_sql + " ORDER BY p.id DESC LIMIT %s OFFSET %s",
        params + [size, (page - 1) * size]).fetchall()
    return {"total": total, "page": page, "size": size, "items": items}


@app.get("/posts/{post_id}", response_model=PostDetail, tags=["게시물"])
def get_post(post_id: int, conn=Conn):
    """게시물 + 보이는 댓글 목록. (조회수 자동 증가는 하지 않음 → 시드 검산 값 유지)"""
    post = conn.execute(POST_SELECT + " WHERE p.id = %s", (post_id,)).fetchone()
    if not post:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"게시물 {post_id} 없음")
    post["comments"] = conn.execute(
        COMMENT_SELECT + " WHERE c.post_id = %s AND NOT c.is_deleted ORDER BY c.id",
        (post_id,)).fetchall()
    return post


@app.post("/posts", response_model=Post, status_code=status.HTTP_201_CREATED, tags=["게시물"])
def create_post(body: PostCreate, conn=Conn):
    ensure_exists(conn, "users", body.user_id, "유저")
    if body.category_id is not None:
        ensure_exists(conn, "posts_category", body.category_id, "카테고리")
    # category_id 가 None 이면 DEFAULT(1 = default 카테고리) 적용
    new_id = conn.execute("""
        INSERT INTO posts (user_id, category_id, title, content, view_count, created_at)
        VALUES (%s, COALESCE(%s, 1), %s, %s, 0, LOCALTIMESTAMP(0)) RETURNING id
    """, (body.user_id, body.category_id, body.title, body.content)).fetchone()["id"]
    return conn.execute(POST_SELECT + " WHERE p.id = %s", (new_id,)).fetchone()


@app.patch("/posts/{post_id}", response_model=Post, tags=["게시물"])
def update_post(post_id: int, body: PostUpdate, conn=Conn):
    ensure_exists(conn, "posts", post_id, "게시물")
    if body.category_id is not None:
        ensure_exists(conn, "posts_category", body.category_id, "카테고리")
    fields = body.model_dump(exclude_none=True)
    if fields:
        sets = ", ".join(f"{k} = %s" for k in fields)  # k는 스키마에 정의된 컬럼명만 가능
        conn.execute(f"UPDATE posts SET {sets} WHERE id = %s", [*fields.values(), post_id])
    return conn.execute(POST_SELECT + " WHERE p.id = %s", (post_id,)).fetchone()


@app.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["게시물"])
def delete_post(post_id: int, conn=Conn):
    """게시물 삭제 (달린 댓글도 ON DELETE CASCADE 로 함께 삭제)."""
    ensure_exists(conn, "posts", post_id, "게시물")
    conn.execute("DELETE FROM posts WHERE id = %s", (post_id,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ======================= 댓글 =======================
@app.get("/posts/{post_id}/comments", response_model=list[Comment], tags=["댓글"])
def list_comments(post_id: int,
                  include_deleted: bool = Query(False, description="숨김 댓글도 포함 (관리자용)"),
                  conn=Conn):
    ensure_exists(conn, "posts", post_id, "게시물")
    hidden_filter = "" if include_deleted else " AND NOT c.is_deleted"
    return conn.execute(COMMENT_SELECT + " WHERE c.post_id = %s" + hidden_filter + " ORDER BY c.id",
                        (post_id,)).fetchall()


@app.post("/posts/{post_id}/comments", response_model=Comment,
          status_code=status.HTTP_201_CREATED, tags=["댓글"])
def create_comment(post_id: int, body: CommentCreate, conn=Conn):
    ensure_exists(conn, "posts", post_id, "게시물")
    ensure_exists(conn, "users", body.user_id, "유저")
    new_id = conn.execute("""
        INSERT INTO comments (post_id, user_id, content, created_at)
        VALUES (%s, %s, %s, LOCALTIMESTAMP(0)) RETURNING id
    """, (post_id, body.user_id, body.content)).fetchone()["id"]
    return conn.execute(COMMENT_SELECT + " WHERE c.id = %s", (new_id,)).fetchone()


# ======================= 좋아요 =======================
def like_count(conn, post_id: int) -> int:
    return conn.execute("SELECT COUNT(*) AS n FROM likes WHERE post_id = %s",
                        (post_id,)).fetchone()["n"]


@app.post("/posts/{post_id}/likes", response_model=LikeResult,
          status_code=status.HTTP_201_CREATED, tags=["좋아요"])
def add_like(post_id: int, body: LikeCreate, conn=Conn):
    """좋아요. 같은 유저가 같은 글에 두 번 누르면 409."""
    ensure_exists(conn, "posts", post_id, "게시물")
    ensure_exists(conn, "users", body.user_id, "유저")
    try:
        conn.execute("INSERT INTO likes (post_id, user_id) VALUES (%s, %s)",
                     (post_id, body.user_id))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 좋아요를 누른 게시물")
    return {"post_id": post_id, "user_id": body.user_id,
            "like_count": like_count(conn, post_id)}


@app.delete("/posts/{post_id}/likes/{user_id}", response_model=LikeResult, tags=["좋아요"])
def remove_like(post_id: int, user_id: int, conn=Conn):
    """좋아요 취소. 누른 적이 없으면 404."""
    deleted = conn.execute("DELETE FROM likes WHERE post_id = %s AND user_id = %s",
                           (post_id, user_id)).rowcount
    if not deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "좋아요 기록 없음")
    return {"post_id": post_id, "user_id": user_id, "like_count": like_count(conn, post_id)}


# ======================= 댓글 숨김 (soft delete) =======================
def get_comment_state(conn, comment_id: int) -> bool:
    """댓글의 is_deleted 값을 돌려준다. 없으면 404."""
    row = conn.execute("SELECT is_deleted FROM comments WHERE id = %s", (comment_id,)).fetchone()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"댓글 {comment_id} 없음")
    return row["is_deleted"]


@app.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["댓글"])
def hide_comment(comment_id: int, conn=Conn):
    """댓글 숨김 (soft delete). 행은 남기고 is_deleted = TRUE, deleted_at = 현재 시각."""
    if get_comment_state(conn, comment_id):
        raise HTTPException(status.HTTP_409_CONFLICT, f"댓글 {comment_id} 은(는) 이미 숨김 상태")
    conn.execute("""
        UPDATE comments
           SET is_deleted = TRUE,
               deleted_at = GREATEST(LOCALTIMESTAMP(0), created_at)
         WHERE id = %s
    """, (comment_id,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ======================= 신고 =======================
@app.get("/report-reasons", response_model=list[ReportReason], tags=["신고"],
         summary="신고 항목 목록")
def list_report_reasons(conn=Conn):
    """신고할 때 고를 수 있는 항목 (욕설, 비방, 스팸·광고 ...)."""
    return conn.execute(
        "SELECT code, label FROM report_reasons ORDER BY sort_order").fetchall()


@app.post("/posts/{post_id}/reports", response_model=Report,
          status_code=status.HTTP_201_CREATED, tags=["신고"], summary="게시글 신고",
          responses=error_doc(
              e400="본인 글은 신고할 수 없음",
              e404="게시물 또는 유저 없음",
              e409="이미 신고한 게시물 (같은 유저는 같은 글을 한 번만 신고)",
              e422="없는 신고 항목, 또는 '기타'인데 상세 내용 없음"))
def create_report(post_id: int, body: ReportCreate, conn=Conn):
    """게시글을 신고한다. 같은 유저는 같은 글을 한 번만 신고할 수 있다."""
    post = conn.execute("SELECT user_id FROM posts WHERE id = %s", (post_id,)).fetchone()
    if not post:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"게시물 {post_id} 없음")
    ensure_exists(conn, "users", body.user_id, "유저")
    if not conn.execute("SELECT 1 FROM report_reasons WHERE code = %s",
                        (body.reason_code,)).fetchone():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            f"없는 신고 항목: {body.reason_code} (GET /report-reasons 참고)")
    detail = (body.detail or "").strip() or None
    if body.reason_code == "OTHER" and not detail:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "'기타' 신고는 상세 내용(detail)이 필요합니다")
    if post["user_id"] == body.user_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "본인 글은 신고할 수 없습니다")

    try:
        new_id = conn.execute("""
            INSERT INTO post_reports (post_id, user_id, reason_code, detail, created_at)
            VALUES (%s, %s, %s, %s, LOCALTIMESTAMP(0)) RETURNING id
        """, (post_id, body.user_id, body.reason_code, detail)).fetchone()["id"]
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 신고한 게시물입니다")
    return conn.execute(REPORT_SELECT + " WHERE r.id = %s", (new_id,)).fetchone()


@app.get("/posts/{post_id}/reports", response_model=list[Report], tags=["신고"],
         summary="게시글 신고 내역", responses=error_doc(e404="게시물 없음"))
def list_reports(post_id: int, conn=Conn):
    """해당 게시글에 들어온 신고 목록."""
    ensure_exists(conn, "posts", post_id, "게시물")
    return conn.execute(REPORT_SELECT + " WHERE r.post_id = %s ORDER BY r.id",
                        (post_id,)).fetchall()


@app.post("/comments/{comment_id}/restore", response_model=Comment, tags=["댓글"])
def restore_comment(comment_id: int, conn=Conn):
    """숨긴 댓글 복구. is_deleted = FALSE, deleted_at = NULL 로 되돌린다."""
    if not get_comment_state(conn, comment_id):
        raise HTTPException(status.HTTP_409_CONFLICT, f"댓글 {comment_id} 은(는) 숨김 상태가 아님")
    conn.execute(
        "UPDATE comments SET is_deleted = FALSE, deleted_at = NULL WHERE id = %s", (comment_id,))
    return conn.execute(COMMENT_SELECT + " WHERE c.id = %s", (comment_id,)).fetchone()
