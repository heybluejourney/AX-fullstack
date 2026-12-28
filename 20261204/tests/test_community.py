"""
tests/test_community.py : 커뮤니티 API(유저·게시물·댓글) 연결 테스트

실행 방법 (20261204 폴더에서):
    python -m pytest tests -v

  - 실제 PostgreSQL(.env 의 DB)에 접속해서 테스트한다.
  - 테스트용 유저 이름에 무작위 꼬리표(uuid)를 붙여 기존 데이터와 겹치지 않게 하고,
    끝나면 만든 유저를 지운다 → ON DELETE CASCADE 로 게시물·댓글까지 정리된다.

[사용 라이브러리]
  - pytest (9.2.0)     : 테스트 실행 도구. test_ 로 시작하는 함수를 찾아 실행한다.
                         pip install pytest
  - fastapi.testclient : 서버를 띄우지 않고 앱에 직접 요청을 보내 보는 도구 (httpx 0.29.0 기반, fastapi[standard] 에 포함)
  ※ uuid 는 파이썬 기본 내장 모듈 (무작위 고유 문자열 생성)
"""

# ── 기본 내장 모듈 ──────────────────────────────
import uuid

# ── 외부 라이브러리 ─────────────────────────────
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, inspect

# ── 우리 프로젝트 파일 ──────────────────────────
from app.database import engine
from app.main import app


# ─────────────────────────────────────────────
# fixture : 여러 테스트가 같이 쓰는 준비물
# ─────────────────────────────────────────────
# scope="module" : 이 파일 전체에서 1번만 만들어 같이 쓴다
@pytest.fixture(scope="module")
def client():
    # with TestClient(app) : lifespan(테이블 생성)까지 실행된다
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_user(client):
    """테스트용 유저를 만들어 주는 함수를 돌려주고, 테스트가 끝나면 만든 유저를 지운다."""
    created = []

    def _make(prefix="tester"):
        tag = uuid.uuid4().hex[:8]  # 무작위 8글자
        res = client.post("/users", json={
            "username": f"{prefix}_{tag}",
            "email": f"{prefix}_{tag}@example.com",
            "password": "password1234",
        })
        assert res.status_code == 201, res.text
        created.append(res.json()["id"])
        return res.json()

    yield _make
    for uid in created:  # 정리 (이미 지워졌으면 404 라 상관없음)
        client.delete(f"/users/{uid}")


# ─────────────────────────────────────────────
# 1) 테이블과 외래키가 DB 에 실제로 만들어졌는지
# ─────────────────────────────────────────────
def test_tables_and_foreign_keys(client):
    insp = inspect(engine)  # inspect : DB 에 실제로 있는 테이블·컬럼·FK 정보를 읽는 도구
    assert {"users", "posts", "comments"} <= set(insp.get_table_names(schema="community"))

    def fks(table):
        # {컬럼명: (참조 테이블, ON DELETE 옵션)}
        return {
            fk["constrained_columns"][0]: (fk["referred_table"], fk["options"].get("ondelete"))
            for fk in insp.get_foreign_keys(table, schema="community")
        }

    assert fks("posts") == {"author_id": ("users", "CASCADE")}
    assert fks("comments") == {"post_id": ("posts", "CASCADE"), "author_id": ("users", "CASCADE")}


# ─────────────────────────────────────────────
# 2) 유저
# ─────────────────────────────────────────────
def test_user_signup_hides_password_and_blocks_duplicate(client, make_user):
    user = make_user()
    assert "password" not in user and "password_hash" not in user  # 응답에 비밀번호 관련 값 없음

    dup = client.post("/users", json={
        "username": user["username"], "email": "other@example.com", "password": "password1234",
    })
    assert dup.status_code == 409

    bad = client.post("/users", json={"username": "a", "email": "not-email", "password": "short"})
    assert bad.status_code == 422  # Pydantic 검증 실패


def test_login(client, make_user):
    user = make_user()
    ok = client.post("/users/login", json={"username": user["username"], "password": "password1234"})
    assert ok.status_code == 200 and ok.json()["id"] == user["id"]
    ng = client.post("/users/login", json={"username": user["username"], "password": "wrong-password"})
    assert ng.status_code == 401


# ─────────────────────────────────────────────
# 3) 게시물 · 댓글 연결 흐름
# ─────────────────────────────────────────────
def test_post_comment_flow(client, make_user):
    writer, reader = make_user("writer"), make_user("reader")

    # 없는 유저로 글쓰기 → 404
    assert client.post("/posts", json={"author_id": 0, "title": "t", "content": "c"}).status_code == 404

    post = client.post("/posts", json={"author_id": writer["id"], "title": "첫 글", "content": "본문"}).json()
    assert post["author"] == {"id": writer["id"], "username": writer["username"]}  # relationship 이 채움

    # 댓글 2개
    for text_ in ["댓글1", "댓글2"]:
        res = client.post(f"/posts/{post['id']}/comments", json={"author_id": reader["id"], "content": text_})
        assert res.status_code == 201
        assert res.json()["author"]["username"] == reader["username"]

    # 목록 : 댓글 수 2, 작성자 필터
    listed = client.get("/posts", params={"author_id": writer["id"]}).json()
    assert [(p["id"], p["comment_count"]) for p in listed] == [(post["id"], 2)]

    # 상세 : 조회수 증가 + 댓글 포함
    d1 = client.get(f"/posts/{post['id']}").json()
    d2 = client.get(f"/posts/{post['id']}").json()
    assert d2["view_count"] == d1["view_count"] + 1
    assert [c["content"] for c in d2["comments"]] == ["댓글1", "댓글2"]

    # 수정 : 보낸 필드만 바뀜, updated_at 갱신
    patched = client.patch(f"/posts/{post['id']}", json={"title": "수정된 제목"}).json()
    assert patched["title"] == "수정된 제목" and patched["content"] == "본문"
    assert patched["updated_at"] > post["updated_at"]

    # 게시물 삭제 → 댓글도 CASCADE 로 삭제
    first_comment_id = d2["comments"][0]["id"]
    assert client.delete(f"/posts/{post['id']}").status_code == 204
    assert client.get(f"/posts/{post['id']}").status_code == 404
    assert client.delete(f"/comments/{first_comment_id}").status_code == 404  # 이미 사라짐


def test_delete_user_cascades(client, make_user):
    user = make_user()
    post = client.post("/posts", json={"author_id": user["id"], "title": "t", "content": "c"}).json()
    client.post(f"/posts/{post['id']}/comments", json={"author_id": user["id"], "content": "c"})

    assert client.delete(f"/users/{user['id']}").status_code == 204
    assert client.get(f"/posts/{post['id']}").status_code == 404  # 유저 글도 같이 삭제됨


# ─────────────────────────────────────────────
# 4) N+1 이 없는지 : 게시물 목록 SQL 개수 세기
# ─────────────────────────────────────────────
def test_post_list_has_no_n_plus_1(client, make_user):
    users = [make_user() for _ in range(3)]
    for u in users:  # 서로 다른 작성자의 글 3개
        client.post("/posts", json={"author_id": u["id"], "title": "t", "content": "c"})

    statements = []

    # event.listens_for : 엔진이 SQL 을 실행하기 직전마다 이 함수를 호출하게 등록
    def count_sql(conn, cursor, statement, *args):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", count_sql)
    try:
        res = client.get("/posts", params={"limit": 3})
    finally:
        event.remove(engine, "before_cursor_execute", count_sql)

    assert res.status_code == 200 and len(res.json()) == 3
    # 게시물 목록 1번 + 작성자 한꺼번에 1번 = 2번 (N+1 이면 1 + 3 = 4번)
    assert len(statements) == 2, statements
