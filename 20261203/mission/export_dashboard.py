"""
이관 보고서 아티팩트(대시보드)용 데이터 내보내기 : DB → CSV 5개

refine.py 로 clean·core·audit 스키마를 만든 뒤 실행한다.
만든 CSV 를 아티팩트의 Sources 에서 "파일 바꾸기"로 올리면 보고서 숫자가 갱신된다.

실행 (mission 폴더에서):
    python export_dashboard.py

만드는 파일 (output/dashboard/):
    actions.csv       원본 테이블별 처리 방향(정상·고침·경고·지움·보류) 행 수
    problems.csv      문제 목록 86개 (audit.problem) + 해결 방안 분류 + 테이블 한글명
    hold_reasons.csv  주문 보류 사유 Top 10
    core_rows.csv     core 스키마 테이블별 행 수
    summary.csv       요약 지표 (원본 행 수, 문제 수, 이관 주문, 테스트 결과)

[외부 라이브러리]
    pip install "psycopg[binary]" python-dotenv
    - psycopg        3.3.9 : PostgreSQL 접속
    - python-dotenv  1.2.4 : .env 의 접속 정보 읽기 (refine.py 안에서 사용)
"""

# ── 파이썬 기본 내장 모듈 ──
import csv
from pathlib import Path

# ── 외부 라이브러리 ──
import psycopg

# ── 이 프로젝트의 모듈 ── (접속 정보와 원본 테이블 목록을 refine.py 와 똑같이 쓴다)
from refine import DB_CONFIG, DEFAULT_DB, SOURCE_TABLES

# Path(__file__).parent : 이 파일이 있는 폴더(mission). 어디서 실행해도 같은 곳에 저장된다
OUT_DIR = Path(__file__).parent / "output" / "dashboard"

# 원본 테이블 → 한글 이름 (보고서 화면 표시용)
TABLE_KO = {
    "category": "카테고리", "member": "회원", "product": "상품", "coupon": "쿠폰", "orders": "주문",
    "order_detail": "주문상세", "payment": "결제", "delivery": "배송", "review": "리뷰", "cart": "장바구니",
}

# core 스키마 중 코드표 (나머지는 엔티티)
CODE_TABLES = {"member_grade", "order_status", "order_status_transition", "payment_method", "courier"}

# 테스트 결과 : DB 에 저장되지 않으므로 pytest 를 돌린 뒤 여기 숫자를 고친다
#   python -m pytest tests -q  →  마지막 줄 "269 passed, 6 warnings"
TEST_RESULT = {"passed": 269, "failed": 0, "warnings": 6}


def save_csv(name, header, rows):
    """CSV 파일 하나를 저장하고 행 수를 출력한다."""
    # newline="" : csv 모듈이 줄바꿈을 직접 넣으므로, 파이썬이 또 넣어 빈 줄이 생기는 것을 막는다
    # encoding="utf-8" : 아티팩트가 읽는 형식 (엑셀용 BOM 이 붙는 utf-8-sig 는 쓰지 않음)
    with open(OUT_DIR / name, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"  {name:<18} {len(rows):>3}행")


def kind_of(action_text):
    """해결 방안 문장에서 가장 먼저 나오는 처리 단어로 분류한다 (고침/지움/보류/경고).

    예: "고침+잠금: 먼저 가입한 1명만…" → 고침,  "완료건은 보류, 실패건은 지움" → 보류
    '잠금'(계정 잠금)은 데이터를 고쳐서 이관하는 것이므로 고침으로 본다.
    """
    found = [(action_text.find(word), word) for word in ("고침", "지움", "보류", "경고", "잠금")
             if word in action_text]
    if not found:
        return "기타"
    word = min(found)[1]          # min : find 위치가 가장 앞인 단어
    return "고침" if word == "잠금" else word


def export_actions(conn):
    """1) 원본 테이블별 처리 방향 행 수"""
    # clean.v_summary : (원본 테이블, 처리 방향, 행 수). rejected 행은 'HOLD(rejected)' 처럼 표시됨
    counts = {}
    for table, action, rows in conn.execute("SELECT src_table, action, rows FROM clean.v_summary"):
        action = action.replace("(rejected)", "")          # rejected 도 같은 처리 방향으로 합친다
        counts.setdefault(table, {}).setdefault(action, 0)
        counts[table][action] += rows

    rows = []
    for table in SOURCE_TABLES:
        src_rows = conn.execute(f"SELECT count(*) FROM techmarket.{table}").fetchone()[0]
        c = counts.get(table, {})
        rows.append([table, TABLE_KO[table], src_rows]
                    + [c.get(a, 0) for a in ("OK", "FIX", "WARN", "DROP", "HOLD")])
    save_csv("actions.csv", ["table", "table_ko", "src_rows", "ok", "fix", "warn", "drop", "hold"], rows)


def export_problems(conn):
    """2) 문제 목록 86개 (문제점 보고서와 같은 순서)"""
    rows = conn.execute(
        """SELECT code, tbl, problem, rule, cnt, action FROM audit.problem
           -- array_position : 코드 앞글자(G, M, C …)가 배열에서 몇 번째인지 → 테이블 순서대로 정렬
           ORDER BY array_position(ARRAY['G','M','C','P','CP','O','D','Y','S','R','K'],
                                   substring(code from '^[A-Z]+')),
                    substring(code from '\\d+')::int, code""").fetchall()
    # 각 행 뒤에 해결 방안 분류(kind)와 테이블 한글명(area_ko)을 붙인다
    rows = [list(r) + [kind_of(r[5]), TABLE_KO.get(r[1], r[1])] for r in rows]
    save_csv("problems.csv", ["code", "area", "problem", "rule", "cnt", "action", "kind", "area_ko"], rows)


def export_hold_reasons(conn):
    """3) 주문 보류 사유 Top 10 (make_report.py 와 같은 기준)"""
    rows = conn.execute(
        """WITH h AS (
             -- 보류된 주문마다 '보류' 처리인 문제 코드만 배열로 모은다
             SELECT order_id, array(SELECT c FROM unnest(issues) c
                                    JOIN clean.issue_rule r ON r.code = c
                                    WHERE r.action = 'HOLD') AS hc
             FROM clean.orders WHERE action = 'HOLD'
             UNION ALL
             -- clean 에 넣지 못한 주문(rejected)도 그 사유 코드로 센다
             SELECT NULL, ARRAY[code] FROM clean.rejected WHERE src_table = 'orders')
           SELECT c, r.title,
                  count(*),                                        -- 이 사유가 붙은 주문 수
                  count(*) FILTER (WHERE cardinality(hc) = 1)      -- 이 사유 하나만으로 보류된 주문 수
           FROM h, unnest(hc) c JOIN clean.issue_rule r ON r.code = c
           GROUP BY c, r.title ORDER BY 3 DESC, 1 LIMIT 10""").fetchall()
    save_csv("hold_reasons.csv", ["code", "reason", "orders", "only_reason"], rows)


def export_core_rows(conn):
    """4) core 스키마 테이블별 행 수 (뷰는 빼고 BASE TABLE 만)"""
    tables = [r[0] for r in conn.execute(
        """SELECT table_name FROM information_schema.tables
           WHERE table_schema = 'core' AND table_type = 'BASE TABLE' ORDER BY table_name""")]
    rows = [[t, "코드표" if t in CODE_TABLES else "엔티티",
             conn.execute(f"SELECT count(*) FROM core.{t}").fetchone()[0]] for t in tables]
    save_csv("core_rows.csv", ["core_table", "kind", "rows"], rows)
    return len(tables)


def export_summary(conn, core_tables):
    """5) 요약 지표 (보고서 맨 위 문장과 카드에 쓰임)"""
    def one(sql):
        return conn.execute(sql).fetchone()[0]

    source_rows = sum(one(f"SELECT count(*) FROM techmarket.{t}") for t in SOURCE_TABLES)
    rows = [
        ["source_rows",    "원본 행 수 (10개 테이블)",           source_rows],
        ["problem_types",  "규칙 위반 항목 수",                  one("SELECT count(*) FROM audit.problem")],
        ["problem_rows",   "위반 행 합계 (중복 포함)",           one("SELECT sum(cnt) FROM audit.problem")],
        ["orders_source",  "원본 주문",                          one("SELECT count(*) FROM techmarket.orders")],
        ["orders_core",    "이관한 주문",                        one("SELECT count(*) FROM core.orders")],
        ["rejected_rows",  "clean 에 넣지 못한 행 (rejected)",   one("SELECT count(*) FROM clean.rejected")],
        ["core_tables",    "새 스키마 테이블 수",                core_tables],
        ["tests_passed",   "통과한 테스트",                      TEST_RESULT["passed"]],
        ["tests_failed",   "실패한 테스트",                      TEST_RESULT["failed"]],
        ["tests_warnings", "경고 (의도한 처리 표시)",            TEST_RESULT["warnings"]],
    ]
    save_csv("summary.csv", ["metric", "label", "value"], rows)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)     # parents=True : 중간 폴더(output)가 없어도 만든다
    print(f"내보내기 → {OUT_DIR}")
    with psycopg.connect(**DB_CONFIG, dbname=DEFAULT_DB) as conn:
        export_actions(conn)
        export_problems(conn)
        export_hold_reasons(conn)
        core_tables = export_core_rows(conn)
        export_summary(conn, core_tables)


if __name__ == "__main__":
    main()
