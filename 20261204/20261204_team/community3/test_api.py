"""FastAPI 엔드포인트 검산 테스트.

순서: seed(초기화) → 읽기 API 값이 시드 기대값과 일치하는지 확인
      → 쓰기 API(생성/수정/삭제/오류 응답) 확인 → seed(원상 복구) → /verify 전 항목 통과 확인
      → 댓글 숨김(soft delete)/복구 확인 → 복구 후 /verify 다시 전체 통과 확인

실행:  python test_api.py
"""
import sys
from collections import Counter

from fastapi.testclient import TestClient

import seed
from db import connect
from main import app

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

client = TestClient(app)
results = []


def check(name, actual, expected):
    ok = actual == expected
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'}  {name:<44} 실제={actual}  기대={expected}")


def reseed():
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):  # seed 출력은 숨김
        seed.seed()


users, posts, comments = seed.generate_data()
posts_per_user = Counter(p[1] for p in posts)
comments_per_post = Counter(c[1] for c in comments)
comments_per_user = Counter(c[2] for c in comments)
posts_per_category = Counter(seed.category_id_of(p[2]) for p in posts)

print("[준비] seed.py 로 초기화")
reseed()

print("\n[API 1] 읽기 — 시드 기대값과 비교")
SEED_STATS = {"users": 30, "posts": 300, "comments": 300,
              "visible_comments": 300, "hidden_comments": 0}
r = client.get("/stats")
check("GET /stats", r.json(), SEED_STATS)

r = client.get("/users", params={"page": 1, "size": 100})
check("GET /users total", r.json()["total"], 30)
check("GET /users 목록 username 30개 일치",
      [u["username"] for u in r.json()["items"]] == [u[1] for u in users], True)

r = client.get("/users/1")
check("GET /users/1 nickname", r.json()["nickname"], users[0][3])
check("GET /users/1 post_count", r.json()["post_count"], posts_per_user[1])
check("GET /users/1 comment_count", r.json()["comment_count"], comments_per_user[1])

total_posts_via_users = sum(len(client.get(f"/users/{i}/posts").json()) for i in range(1, 31))
check("유저 30명 /users/{id}/posts 길이 합", total_posts_via_users, 300)

r = client.get("/posts", params={"size": 100, "page": 3})
check("GET /posts?page=3&size=100 건수", len(r.json()["items"]), 100)
check("GET /posts total", r.json()["total"], 300)

busiest = max(comments_per_post, key=lambda k: (comments_per_post[k], -k))
r = client.get(f"/posts/{busiest}")
check(f"GET /posts/{busiest} 제목", r.json()["title"], posts[busiest - 1][2])
check(f"GET /posts/{busiest} 댓글 수", len(r.json()["comments"]), comments_per_post[busiest])
check(f"GET /posts/{busiest} comment_count", r.json()["comment_count"], comments_per_post[busiest])

total_comments_via_posts = sum(
    p["comment_count"]
    for n in [1, 2, 3]
    for p in client.get("/posts", params={"size": 100, "page": n}).json()["items"])
check("게시물 300개 comment_count 합", total_comments_via_posts, 300)

r = client.get("/posts", params={"q": "맛집", "size": 100, "page": 1})
check("GET /posts?q=맛집 total", r.json()["total"],
      sum(1 for p in posts if "맛집" in p[2] or "맛집" in p[3]))

r = client.get("/categories")
check("GET /categories", [c["name"] for c in r.json()],
      ["default", *seed.CATEGORIES])

r = client.get("/posts/1")
cat1 = seed.category_id_of(posts[0][2])
check("GET /posts/1 category_id", r.json()["category_id"], cat1)
check("GET /posts/1 category 이름", r.json()["category"], ["default", *seed.CATEGORIES][cat1 - 1])
for cid in range(1, 6):
    check(f"GET /posts?category_id={cid} total",
          client.get("/posts", params={"category_id": cid, "size": 1}).json()["total"],
          posts_per_category[cid])
check("GET /posts?category_id=99 total", client.get("/posts", params={"category_id": 99}).json()["total"], 0)

print("\n[API 2] 쓰기 / 오류 응답")
r = client.post("/users", json={"username": "newbie", "email": "newbie@community3.test",
                                "nickname": "새내기"})
check("POST /users → 201", r.status_code, 201)
check("POST /users 새 id = 31 (시퀀스 정상)", r.json().get("id"), 31)
check("POST /users 중복 → 409", client.post("/users", json={
    "username": "newbie", "email": "x@y.z", "nickname": "중복"}).status_code, 409)
check("POST /users 잘못된 email → 422", client.post("/users", json={
    "username": "bad", "email": "not-email", "nickname": "x"}).status_code, 422)

r = client.post("/posts", json={"user_id": 31, "title": "첫 글", "content": "안녕하세요"})
check("POST /posts → 201", r.status_code, 201)
new_post = r.json()["id"]
check("POST /posts 새 id = 301", new_post, 301)
check("POST /posts 없는 유저 → 404", client.post("/posts", json={
    "user_id": 999, "title": "t", "content": "c"}).status_code, 404)

r = client.patch(f"/posts/{new_post}", json={"title": "수정된 글"})
check("PATCH /posts/301 제목", r.json()["title"], "수정된 글")

r = client.post(f"/posts/{new_post}/comments", json={"user_id": 1, "content": "환영해요"})
check("POST /posts/301/comments → 201", r.status_code, 201)
check("POST 댓글 새 id = 301", r.json()["id"], 301)
check("GET /stats (추가 후)", client.get("/stats").json(),
      {"users": 31, "posts": 301, "comments": 301, "visible_comments": 301, "hidden_comments": 0})

check("POST /posts/301/reports → 201", client.post(f"/posts/{new_post}/reports", json={
    "user_id": 1, "reason_code": "SPAM"}).status_code, 201)

check("DELETE /posts/301 → 204", client.delete(f"/posts/{new_post}").status_code, 204)
with connect() as conn:
    check("삭제 후 신고도 CASCADE 삭제", conn.execute(
        "SELECT COUNT(*) FROM post_reports WHERE post_id = %s", (new_post,)).fetchone()[0], 0)
check("삭제 후 댓글도 CASCADE 삭제", client.get("/stats").json()["comments"], 300)
check("GET /posts/301 → 404", client.get(f"/posts/{new_post}").status_code, 404)

print("\n[API 3] 카테고리")
r = client.post("/categories", json={"name": "공지"})
check("POST /categories → 201", r.status_code, 201)
new_cat = r.json()["id"]
check("POST /categories 새 id = 6 (시퀀스 정상)", r.json(), {"id": 6, "name": "공지"})
check("POST /categories 중복 이름 → 409", client.post("/categories", json={"name": "공지"}).status_code, 409)
check("POST /categories 빈 이름 → 422", client.post("/categories", json={"name": ""}).status_code, 422)

r = client.post("/posts", json={"user_id": 1, "title": "기본 글", "content": "카테고리 미지정"})
check("POST /posts 카테고리 생략 → default", (r.json()["category_id"], r.json()["category"]), (1, "default"))
default_post = r.json()["id"]

r = client.post("/posts", json={"user_id": 1, "category_id": new_cat, "title": "공지 글", "content": "공지"})
check("POST /posts category_id=<신규> → 201", r.status_code, 201)
check("POST /posts 응답 category", r.json()["category"], "공지")
notice_post = r.json()["id"]
check("POST /posts 없는 카테고리 → 404", client.post("/posts", json={
    "user_id": 1, "category_id": 999, "title": "t", "content": "c"}).status_code, 404)

check("GET /posts?category_id=<신규> total", client.get("/posts", params={"category_id": new_cat}).json()["total"], 1)
check("GET /posts?category_id=1 total (추가 후)",
      client.get("/posts", params={"category_id": 1}).json()["total"], posts_per_category[1] + 1)

r = client.patch(f"/posts/{default_post}", json={"category_id": new_cat})
check("PATCH 카테고리 변경 → 공지", r.json()["category"], "공지")
check("PATCH 없는 카테고리 → 404", client.patch(f"/posts/{default_post}", json={"category_id": 999}).status_code, 404)
check("GET /posts?category_id=<신규> total (변경 후)",
      client.get("/posts", params={"category_id": new_cat}).json()["total"], 2)

client.delete(f"/posts/{default_post}")
client.delete(f"/posts/{notice_post}")

print("\n[API 4] 게시글 신고")
r = client.get("/report-reasons")
check("GET /report-reasons 코드", [x["code"] for x in r.json()],
      ["ABUSE", "SLANDER", "SPAM", "OBSCENE", "PRIVACY", "OTHER"])
check("GET /report-reasons 첫 항목 라벨", r.json()[0]["label"], "욕설")

target = 1                                   # 시드 게시물 1번
author = posts[target - 1][1]                # 그 글의 작성자
r1, r2, r3 = [u for u in range(1, 31) if u != author][:3]   # 작성자가 아닌 유저 3명

r = client.post(f"/posts/{target}/reports", json={"user_id": r1, "reason_code": "ABUSE"})
check("POST 신고 → 201", r.status_code, 201)
check("POST 신고 응답 reason_label", r.json().get("reason_label"), "욕설")
check("같은 유저가 같은 글 재신고 → 409", client.post(f"/posts/{target}/reports", json={
    "user_id": r1, "reason_code": "SLANDER"}).status_code, 409)
check("다른 유저는 같은 글 신고 가능 → 201", client.post(f"/posts/{target}/reports", json={
    "user_id": r2, "reason_code": "SLANDER"}).status_code, 201)
check("본인 글 신고 → 400", client.post(f"/posts/{target}/reports", json={
    "user_id": author, "reason_code": "ABUSE"}).status_code, 400)
check("없는 신고 항목 → 422", client.post(f"/posts/{target}/reports", json={
    "user_id": r3, "reason_code": "NOPE"}).status_code, 422)
check("'기타'인데 상세 내용 없음 → 422", client.post(f"/posts/{target}/reports", json={
    "user_id": r3, "reason_code": "OTHER", "detail": "   "}).status_code, 422)
r = client.post(f"/posts/{target}/reports", json={
    "user_id": r3, "reason_code": "OTHER", "detail": "  도배성 글  "})
check("'기타' + 상세 내용 → 201", r.status_code, 201)
check("상세 내용 앞뒤 공백 제거", r.json().get("detail"), "도배성 글")
check("없는 게시물 신고 → 404", client.post("/posts/9999/reports", json={
    "user_id": r1, "reason_code": "ABUSE"}).status_code, 404)
check("없는 유저 신고 → 404", client.post(f"/posts/{target}/reports", json={
    "user_id": 999, "reason_code": "ABUSE"}).status_code, 404)

r = client.get(f"/posts/{target}/reports")
check(f"GET /posts/{target}/reports 건수", len(r.json()), 3)
check("신고 내역 신고자 순서", [x["user_id"] for x in r.json()], [r1, r2, r3])
check("GET /posts/9999/reports → 404", client.get("/posts/9999/reports").status_code, 404)
with connect() as conn:
    try:  # API 검사를 거치지 않고 DB에 직접 넣어도 UNIQUE 제약이 막아야 함
        conn.execute("INSERT INTO post_reports (post_id, user_id, reason_code) "
                     "VALUES (%s, %s, 'SPAM')", (target, r1))
        blocked = False
    except Exception as e:
        blocked = type(e).__name__ == "UniqueViolation"
        conn.rollback()
check("DB UNIQUE 제약이 중복 신고 차단", blocked, True)

check("데이터 변경 후 /verify 는 실패해야 함", client.get("/verify").json()["all_ok"], False)

print("\n[복구] seed.py 재실행 → /verify")
reseed()
r = client.get("/verify").json()
check("GET /verify 전체 통과", r["all_ok"], True)
check("GET /verify 항목 수 (기존 31 + 댓글 숨김 4)", r["total"], 35)
check("GET /stats (복구 후)", client.get("/stats").json(), SEED_STATS)

print("\n[API 5] 댓글 숨김(soft delete) / 복구")
cid = 1
pid, uid = comments[cid - 1][1], comments[cid - 1][2]
post_before = client.get(f"/posts/{pid}").json()["comment_count"]
user_before = client.get(f"/users/{uid}").json()["comment_count"]

check(f"DELETE /comments/{cid} (숨김) → 204", client.delete(f"/comments/{cid}").status_code, 204)
check("행은 그대로 남음 (/stats)", client.get("/stats").json(),
      {**SEED_STATS, "visible_comments": 299, "hidden_comments": 1})
check(f"GET /posts/{pid} comment_count 1 감소",
      client.get(f"/posts/{pid}").json()["comment_count"], post_before - 1)
check(f"GET /posts/{pid} 상세 댓글에서 제외",
      cid in [c["id"] for c in client.get(f"/posts/{pid}").json()["comments"]], False)
check(f"GET /posts/{pid}/comments 에서 제외",
      cid in [c["id"] for c in client.get(f"/posts/{pid}/comments").json()], False)
hidden = [c for c in client.get(f"/posts/{pid}/comments",
                                params={"include_deleted": True}).json() if c["id"] == cid]
check("include_deleted=true 면 숨김 댓글 보임", len(hidden), 1)
check("숨김 댓글 is_deleted = true", hidden[0]["is_deleted"], True)
check("숨김 댓글 deleted_at 기록됨", hidden[0]["deleted_at"] is not None, True)
check(f"GET /users/{uid} comment_count 1 감소",
      client.get(f"/users/{uid}").json()["comment_count"], user_before - 1)
check("이미 숨긴 댓글 다시 숨김 → 409", client.delete(f"/comments/{cid}").status_code, 409)

r = client.get("/verify").json()
failed = [c["name"] for c in r["checks"] if not c["ok"]]
check("숨김 상태에서 /verify 실패 항목", failed, ["숨김 댓글 수 (시드 직후 0)"])

r = client.post(f"/comments/{cid}/restore")
check(f"POST /comments/{cid}/restore → 200", r.status_code, 200)
check("복구 후 is_deleted = false, deleted_at = null",
      (r.json()["is_deleted"], r.json()["deleted_at"]), (False, None))
check(f"복구 후 GET /posts/{pid} comment_count 원래대로",
      client.get(f"/posts/{pid}").json()["comment_count"], post_before)
check("숨김 아닌 댓글 복구 → 409", client.post(f"/comments/{cid}/restore").status_code, 409)
check("없는 댓글 복구 → 404", client.post("/comments/9999/restore").status_code, 404)
check("DELETE /comments/9999 → 404", client.delete("/comments/9999").status_code, 404)

r = client.get("/verify").json()
check("복구만으로 /verify 전체 통과 (reseed 불필요)", f"{r['passed']}/{r['total']}",
      f"{r['total']}/{r['total']}")
check("GET /stats (최종)", client.get("/stats").json(), SEED_STATS)

passed, total = sum(results), len(results)
print(f"\nAPI 테스트 결과: {passed}/{total} 통과 → {'✅ 전체 통과' if passed == total else '❌ 실패 항목 있음'}")
sys.exit(0 if passed == total else 1)
