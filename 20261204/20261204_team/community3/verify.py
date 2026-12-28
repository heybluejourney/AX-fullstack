"""community3 검산 스크립트.

DB에 실제로 들어간 데이터가 '누가 실행해도 동일한' 기대값과 일치하는지 확인한다.

검산 항목
  1. 건수       : users 30 / posts 300 / comments 300
  2. 무결성     : 고아 FK 0건, username·email 중복 0건, id 범위
  3. 시간 순서  : 게시물 ≥ 작성자 가입일, 댓글 ≥ 게시물 작성일
  4. 교차 합계  : 유저별 게시물 수 합 = 300, 게시물별 댓글 수 합 = 300,
                  유저별 댓글 수 합 = 300, view_count 합계 DB = 파이썬
  5. 카테고리   : posts → posts_category 고아 FK 0건, 카테고리별 게시물 수 DB = 파이썬
  6. 재현성     : seed.generate_data()를 두 번 생성해도 완전히 동일
  7. 내용 지문  : 테이블 전체 내용의 MD5 지문이
                  (a) DB에서 계산한 값 = (b) 파이썬 생성 데이터로 계산한 값 = (c) 고정 기대값
                  → (c)가 코드에 박혀 있으므로 다른 PC에서 실행해도 같은 값이어야 통과
  8. 성별       : gender NULL 0건, 유저별 gender DB = seed.generate_genders()
  9. 마이그레이션 : 미적용 마이그레이션 0개, 신고 항목 6종, 시드 직후 신고 0건
 10. 댓글 숨김  : 시드 직후 숨김 0건, 보이는+숨김 = 전체, is_deleted↔deleted_at 짝 일치,
                  숨긴 시각 ≥ 작성 시각

실행:  python verify.py
※ API로 글/댓글을 추가·수정·삭제하면 검산이 FAIL 난다 → python seed.py 로 초기화
"""
import hashlib
import sys

from collections import Counter

from db import connect, migration_files
from seed import N_COMMENTS, N_POSTS, N_USERS, category_id_of, generate_data, generate_genders

# migrations/003_add_post_reports.sql 이 넣는 신고 항목 (sort_order 순)
REPORT_REASON_CODES = ["ABUSE", "SLANDER", "SPAM", "OBSCENE", "PRIVACY", "OTHER"]

# 최초 검증 실행으로 확정한 기대 지문 (데이터 생성 규칙을 바꾸면 함께 갱신해야 함)
EXPECTED_FINGERPRINTS = {
    "users": "3c69559200ab8f02d3959dfd9956f8f1",
    "posts": "385852e2e15bd795bf715be864624f25",
    "comments": "e3ab17fe323237f6238d66e2f386a7bc",
}

TS = "%Y-%m-%d %H:%M:%S"
PG_TS = "YYYY-MM-DD HH24:MI:SS"

# 각 행을 'col|col|...' 문자열로 만들고 id 순으로 줄바꿈 연결 → MD5
FINGERPRINT_SQL = {
    "users": f"""SELECT md5(string_agg(concat_ws('|', id, username, email, nickname,
                    to_char(created_at, '{PG_TS}')), E'\\n' ORDER BY id)) FROM users""",
    "posts": f"""SELECT md5(string_agg(concat_ws('|', id, user_id, title, content, view_count,
                    to_char(created_at, '{PG_TS}')), E'\\n' ORDER BY id)) FROM posts""",
    "comments": f"""SELECT md5(string_agg(concat_ws('|', id, post_id, user_id, content,
                    to_char(created_at, '{PG_TS}')), E'\\n' ORDER BY id)) FROM comments""",
}


def py_fingerprint(rows) -> str:
    lines = []
    for row in rows:
        lines.append("|".join(v.strftime(TS) if hasattr(v, "strftime") else str(v) for v in row))
    return hashlib.md5("\n".join(lines).encode("utf-8")).hexdigest()


def collect_checks() -> list[dict]:
    """모든 검산을 실행하고 [{group, name, actual, expected, ok}, ...] 를 돌려준다.
    (FastAPI의 GET /verify 에서도 재사용)"""
    checks: list[dict] = []
    group = ""

    def check(name, actual, expected):
        checks.append({"group": group, "name": name, "actual": actual,
                       "expected": expected, "ok": actual == expected})

    users, posts, comments = generate_data()
    py_data = {"users": users, "posts": posts, "comments": comments}

    with connect() as conn:
        q = lambda sql: conn.execute(sql).fetchone()[0]

        group = "검산 1. 건수"
        check("users 건수", q("SELECT COUNT(*) FROM users"), N_USERS)
        check("posts 건수", q("SELECT COUNT(*) FROM posts"), N_POSTS)
        check("comments 건수", q("SELECT COUNT(*) FROM comments"), N_COMMENTS)

        group = "검산 2. 무결성"
        check("posts → users 고아 행", q(
            "SELECT COUNT(*) FROM posts p LEFT JOIN users u ON u.id = p.user_id WHERE u.id IS NULL"), 0)
        check("comments → posts 고아 행", q(
            "SELECT COUNT(*) FROM comments c LEFT JOIN posts p ON p.id = c.post_id WHERE p.id IS NULL"), 0)
        check("comments → users 고아 행", q(
            "SELECT COUNT(*) FROM comments c LEFT JOIN users u ON u.id = c.user_id WHERE u.id IS NULL"), 0)
        check("username 중복", q("SELECT COUNT(*) - COUNT(DISTINCT username) FROM users"), 0)
        check("email 중복", q("SELECT COUNT(*) - COUNT(DISTINCT email) FROM users"), 0)
        check("id 범위 users", q("SELECT MIN(id)::text || '~' || MAX(id) FROM users"), f"1~{N_USERS}")
        check("id 범위 posts", q("SELECT MIN(id)::text || '~' || MAX(id) FROM posts"), f"1~{N_POSTS}")
        check("id 범위 comments", q("SELECT MIN(id)::text || '~' || MAX(id) FROM comments"), f"1~{N_COMMENTS}")

        group = "검산 3. 시간 순서"
        check("가입 전에 쓴 게시물", q(
            "SELECT COUNT(*) FROM posts p JOIN users u ON u.id = p.user_id "
            "WHERE p.created_at < u.created_at"), 0)
        check("게시물보다 먼저 쓴 댓글", q(
            "SELECT COUNT(*) FROM comments c JOIN posts p ON p.id = c.post_id "
            "WHERE c.created_at < p.created_at"), 0)

        group = "검산 4. 교차 합계"
        check("유저별 게시물 수의 합", q(
            "SELECT SUM(cnt) FROM (SELECT u.id, COUNT(p.id) cnt FROM users u "
            "LEFT JOIN posts p ON p.user_id = u.id GROUP BY u.id) t"), N_POSTS)
        check("게시물별 댓글 수의 합", q(
            "SELECT SUM(cnt) FROM (SELECT p.id, COUNT(c.id) cnt FROM posts p "
            "LEFT JOIN comments c ON c.post_id = p.id GROUP BY p.id) t"), N_COMMENTS)
        check("유저별 댓글 수의 합", q(
            "SELECT SUM(cnt) FROM (SELECT u.id, COUNT(c.id) cnt FROM users u "
            "LEFT JOIN comments c ON c.user_id = u.id GROUP BY u.id) t"), N_COMMENTS)
        check("view_count 합계 (DB = 파이썬)",
              q("SELECT SUM(view_count) FROM posts"), sum(p[4] for p in posts))

        group = "검산 5. 카테고리"
        check("posts → posts_category 고아 행", q(
            "SELECT COUNT(*) FROM posts p LEFT JOIN posts_category c ON c.id = p.category_id "
            "WHERE c.id IS NULL"), 0)
        py_counts = Counter(category_id_of(p[2]) for p in posts)
        check("카테고리별 게시물 수 (DB = 파이썬)", q(
            "SELECT string_agg(category_id || ':' || cnt, ',' ORDER BY category_id) FROM "
            "(SELECT category_id, COUNT(*) cnt FROM posts GROUP BY category_id) t"),
              ",".join(f"{k}:{py_counts[k]}" for k in sorted(py_counts)))

        group = "검산 6. 재현성"
        check("generate_data() 1회차 == 2회차", generate_data() == (users, posts, comments), True)

        group = "검산 7. 내용 지문 (MD5)"
        for table, sql in FINGERPRINT_SQL.items():
            db_fp = q(sql)
            check(f"{table}: DB 지문 == 파이썬 지문", db_fp, py_fingerprint(py_data[table]))
            check(f"{table}: DB 지문 == 고정 기대값", db_fp, EXPECTED_FINGERPRINTS[table])

        group = "검산 8. 성별 (마이그레이션 001)"
        genders = generate_genders()
        db_genders = dict(conn.execute("SELECT id, gender FROM users ORDER BY id").fetchall())
        check("gender 미입력(NULL) 유저", sum(g is None for g in db_genders.values()), 0)
        check("유저별 gender DB == 파이썬", db_genders == genders, True)

        group = "검산 9. 마이그레이션"
        applied = set()
        if q("SELECT to_regclass('schema_migrations') IS NOT NULL"):
            applied = {r[0] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()}
        pending = [p.stem for p in migration_files() if p.stem not in applied]
        # /verify 응답(CheckItem)은 str·int·bool 만 받으므로 목록은 문자열로 만든다
        check("미적용 마이그레이션", ", ".join(pending) or "없음", "없음")
        if not pending:  # 테이블이 없으면 아래 쿼리가 오류 → 미적용 항목 FAIL 로 갈음
            check("신고 항목 코드 (순서대로)", ", ".join(r[0] for r in conn.execute(
                "SELECT code FROM report_reasons ORDER BY sort_order").fetchall()),
                ", ".join(REPORT_REASON_CODES))
            check("post_reports 건수 (시드 직후)", q("SELECT COUNT(*) FROM post_reports"), 0)

        group = "검산 10. 댓글 숨김(soft delete)"
        check("숨김 댓글 수 (시드 직후 0)", q(
            "SELECT COUNT(*) FROM comments WHERE is_deleted"), 0)
        check("보이는 댓글 + 숨김 댓글 = 전체", q(
            "SELECT COUNT(*) FILTER (WHERE NOT is_deleted) + COUNT(*) FILTER (WHERE is_deleted) "
            "FROM comments"), N_COMMENTS)
        check("is_deleted ↔ deleted_at 불일치 행", q(
            "SELECT COUNT(*) FROM comments WHERE is_deleted <> (deleted_at IS NOT NULL)"), 0)
        check("숨긴 시각이 작성 시각보다 이른 행", q(
            "SELECT COUNT(*) FROM comments WHERE deleted_at < created_at"), 0)

    return checks


def run() -> bool:
    """검산을 실행해 콘솔에 출력하고, 전체 통과 여부를 돌려준다."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    checks = collect_checks()
    group = None
    for c in checks:
        if c["group"] != group:
            group = c["group"]
            print(f"\n[{group}]")
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {c['name']:<36} "
              f"실제={c['actual']}  기대={c['expected']}")

    passed = sum(c["ok"] for c in checks)
    total = len(checks)
    print(f"\n검산 결과: {passed}/{total} 통과 → {'✅ 전체 통과' if passed == total else '❌ 실패 항목 있음'}")
    return passed == total


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
