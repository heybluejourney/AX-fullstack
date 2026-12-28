"""
문제점 보고서 생성 (make_report.py)

refine.py 실행 결과(audit.problem, clean.*)와 sql/problems.sql 의 근거 쿼리를 읽어
docs/1_문제점_보고서.md 를 만든다. 규칙을 바꿔 다시 실행해도 건수가 항상 DB 와 일치한다.

실행 (mission 폴더에서, refine.py 실행 후):
    python make_report.py

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install "psycopg[binary]" python-dotenv
  - psycopg (3.3.9)        : PostgreSQL 접속
  - python-dotenv (1.2.4)  : .env 접속 정보 (refine.py 에서 읽음)
──────────────────────────────────────────────
"""

# ── 파이썬 기본 내장 모듈 ──
import re
from pathlib import Path

# ── 외부 라이브러리 ──
import psycopg

from refine import BASE_DIR, DB_CONFIG, DEFAULT_DB, PROBLEMS_SQL, SOURCE_TABLES

OUT_FILE = BASE_DIR / "docs" / "1_문제점_보고서.md"

TABLE_TITLE = {
    "전체": "공통 (스키마 설계)", "member": "회원 member", "category": "카테고리 category",
    "product": "상품 product", "coupon": "쿠폰 coupon", "orders": "주문 orders",
    "order_detail": "주문상품 order_detail", "payment": "결제 payment", "delivery": "배송 delivery",
    "review": "리뷰 review", "cart": "장바구니 cart",
}
ACTION_KO = {"OK": "정상", "FIX": "고침", "WARN": "경고(유지)", "DROP": "지움", "HOLD": "보류"}

# 팀이 정한 가정 : 기획서에 없거나 원본만으로 확정할 수 없는 해석
ASSUMPTIONS = [
    ("A-1", "등급 기준 금액", "기획서에 기준 금액이 없어 BRONZE 0원 / SILVER 100만 / GOLD 500만 / VIP 1,000만 원 이상(최근 1년 구매확정 결제금액)으로 정함. `core.member_grade` 값만 바꾸면 R3 가 따라 바뀜"),
    ("A-2", "날짜 해석", "`MM-DD-YYYY` 는 월-일 순서(둘째 자리가 30 인 값 존재). 2자리 연도 `YY.MM.DD` 는 26 보다 크면 1900년대"),
    ("A-3", "주문상태 코드", "숫자 3 = 배송준비, 5 = 배송완료 (정상 흐름 순서). `DONE` 은 '배송완료'가 따로 있으므로 그다음 단계인 '구매확정'"),
    ("A-4", "결제수단", "무통장(입금) = 계좌이체의 한 형태. 휴대폰 결제는 허용 목록 밖 → 보류"),
    ("A-5", "결제 상태", "완료/SUCCESS/Y = 완료. 원결제가 있는 주문의 '취소' 결제행과 음수 결제는 환불 기록으로 봄"),
    ("A-6", "테스트 데이터", "9,900원·2026-01-01 00:00:00 이 똑같은 결제 40건 = 테스트 데이터 (pay_id 중복의 원인)"),
    ("A-7", "카테고리 충돌", "상품의 카테고리 이름과 번호가 다르면: 이름이 실제 카테고리면 이름, 쓰레기값(PC·옷·책·전자·기타)이면 번호. 상품명 계열 다수결로 검증 시 300개 중 289개 일치"),
    ("A-8", "기록 우선", "결제·출고·도착 기록이 주문상태보다 앞서 있으면 상태 갱신 누락으로 보고 기록 기준으로 상태 보정 (O13). 반대로 상태가 기록보다 앞서면(결제 없는 배송완료 등) 보류"),
    ("A-9", "상태 이력 시각", "원본에 이력이 없어 기록 시각으로 재구성. 시각이 없는 단계는 추정하고 `is_estimated` 표시: 배송준비 = 결제 시각, 구매확정 = 도착일 + 7일, 환불 없는 취소 = 주문 시각"),
    ("A-10", "기준일", "미래 날짜 판단과 리포트(R3 최근 1년, R7 7일 경과)의 기준일은 2026-12-03"),
]


def extract_queries():
    """problems.sql 에서 문제 코드별 근거 쿼리(INSERT 다음의 SELECT 문)를 꺼낸다."""
    text = PROBLEMS_SQL.read_text(encoding="utf-8")
    queries = {}
    # INSERT INTO audit.problem 부터 다음 ';' 까지가 한 문제의 쿼리
    for block in re.findall(r"INSERT INTO audit\.problem\s*(SELECT .*?);", text, flags=re.DOTALL):
        code = re.match(r"SELECT '(\w+)'", block).group(1)
        queries[code] = block.strip()
    return queries


def md_escape(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def main():
    queries = extract_queries()
    with psycopg.connect(**DB_CONFIG, dbname=DEFAULT_DB) as conn:
        problems = conn.execute(
            """SELECT code, tbl, problem, rule, cnt, action FROM audit.problem
               ORDER BY array_position(ARRAY['G','M','C','P','CP','O','D','Y','S','R','K'],
                                       substring(code from '^[A-Z]+')),
                        substring(code from '\\d+')::int, code""").fetchall()

        # 원본 → 처리 결과 (테이블별 OK/FIX/WARN/DROP/HOLD, rejected 포함)
        summary = {}
        for table, action, rows in conn.execute("SELECT src_table, action, rows FROM clean.v_summary"):
            base = action.replace("(rejected)", "")
            summary.setdefault(table, {}).setdefault(base, 0)
            summary[table][base] += rows
        src_rows = {t: conn.execute(f"SELECT count(*) FROM techmarket.{t}").fetchone()[0] for t in SOURCE_TABLES}

        # 주문 보류 사유 (사유 하나만으로 보류된 건수 포함)
        hold_reasons = conn.execute(
            """WITH h AS (
                 SELECT order_id, array(SELECT c FROM unnest(issues) c JOIN clean.issue_rule r ON r.code = c
                                         WHERE r.action = 'HOLD') AS hc
                 FROM clean.orders WHERE action = 'HOLD'
                 UNION ALL
                 SELECT NULL, ARRAY[code] FROM clean.rejected WHERE src_table = 'orders')
               SELECT c, r.title, count(*), count(*) FILTER (WHERE cardinality(hc) = 1)
               FROM h, unnest(hc) c JOIN clean.issue_rule r ON r.code = c
               GROUP BY c, r.title ORDER BY 3 DESC LIMIT 12""").fetchall()

        core_orders = conn.execute("SELECT count(*) FROM core.orders").fetchone()[0]
        total_problem_rows = sum(p[4] for p in problems)

    lines = []
    w = lines.append
    w("# 기존 DB 문제점 보고서 — 테크마켓 (techmarket 스키마)")
    w("")
    w("> 이 문서는 `python make_report.py` 로 DB 에서 자동 생성했습니다. 건수는 2026-12-03 기준 실행 결과입니다.")
    w("")
    w("## 1. 한눈에 보기")
    w("")
    w(f"- 원본 테이블 10개, **{sum(src_rows.values()):,}행**. PK 가 있는 테이블은 3개, **FK·CHECK·UNIQUE 는 0개**")
    w(f"- 비즈니스 규칙·설계 원칙 위반 **{len(problems)}종**, 위반 행 합계 {total_problem_rows:,}건 (한 행이 여러 문제에 걸릴 수 있음)")
    w(f"- 주문 3,000건 중 정산을 믿을 수 있어 새 스키마로 이관한 주문은 **{core_orders}건({core_orders / 30:.1f}%)**, 나머지는 보류")
    w("  - 보류 사유 1·2위(S1·O9) : **결제가 끝나지 않았는데 배송이 만들어졌거나 배송완료 상태인 주문** — 기획서의 \"배송완료인데 결제가 없는 주문\" 민원의 실체")
    w("  - 보류 사유 3위(O8H) : **주문상품 금액 합계와 실제 결제금액 불일치** — \"정산 금액이 맞지 않는다\" 민원의 실체")
    w("")
    w("### 테이블별 처리 결과 (원본 행 → 처리 방향)")
    w("")
    w("| 원본 테이블 | 원본 행 | 정상 | 고침 | 경고(유지) | 지움 | 보류 |")
    w("|---|---:|---:|---:|---:|---:|---:|")
    for t in SOURCE_TABLES:
        s = summary.get(t, {})
        w(f"| {t} | {src_rows[t]:,} | {s.get('OK', 0):,} | {s.get('FIX', 0):,} | {s.get('WARN', 0):,} | "
          f"{s.get('DROP', 0):,} | {s.get('HOLD', 0):,} |")
    w("")
    w("- **정상·고침·경고** 행이 새 스키마(core)로 이관됩니다. 지움·보류 행도 삭제하지 않고 `clean` 스키마에 사유와 함께 남아 있습니다.")
    w("- 원본(`techmarket`)은 한 글자도 바꾸지 않았습니다 (`tests/test_source_untouched.py` 로 해시 비교).")
    w("")
    w("### 주문 보류 사유 TOP 12")
    w("")
    w("| 코드 | 사유 | 해당 주문 | 이 사유 하나로만 보류 |")
    w("|---|---|---:|---:|")
    for code, title, n, only in hold_reasons:
        w(f"| {code} | {md_escape(title)} | {n:,} | {only:,} |")
    w("")
    w("한 주문에 사유가 여러 개 겹칩니다. 결제가 없는 주문(S1·O9)은 다른 사유 없이도 모두 보류됩니다.")
    w("")
    w("## 2. 처리 원칙 — 지움 / 고침 / 보류")
    w("")
    w("| 처리 | 기준 | 예 |")
    w("|---|---|---|")
    w("| **고침** | 원래 의미를 확실하게 복원할 수 있음 | 날짜·코드 표기 통일, 전화번호 0 복원, 판매자 이름 통합, 같은 상품 줄 합치기 |")
    w("| **경고(유지)** | 이미 끝난 거래라 바꾸면 안 되지만 기록은 남김 | 쿠폰 사용기간 밖 사용, 발급 기록 없는 쿠폰 사용 |")
    w("| **지움** | 업무적으로 의미가 없거나 규칙상 존재할 수 없는 행 (돈·법적 기록이 아님) | 테스트 결제, 실패·대기 결제 시도, 산 적 없는 리뷰, 탈퇴 회원 장바구니 |")
    w("| **보류** | 돈·법적 기록인데 사실 확인이 필요함 → 삭제 금지 | 결제 없는 배송, 금액 불일치, 회원 없는 주문, 이중결제 의심 |")
    w("")
    w("- 주문·결제 기록은 법정 보관 대상이라 **어떤 경우에도 지우지 않습니다.** 확인할 수 없으면 보류합니다.")
    w("- 주문이 보류되면 그 주문의 상세·결제·배송·리뷰도 함께 보류됩니다(코드 `XO`). 반쪽짜리 주문이 이관되는 것을 막기 위해서입니다.")
    w("- 보류함 조회 : `SELECT * FROM clean.v_hold;` — 담당 부서(PG 대사, 마케팅, CS)가 확인한 뒤 원본이나 판정 규칙을 고쳐 `refine.py` 를 다시 실행하면 재이관됩니다.")
    w("")
    w("## 3. 가정 (기획서에 없어서 팀이 정한 해석)")
    w("")
    w("| 번호 | 항목 | 내용 |")
    w("|---|---|---|")
    for no, item, desc in ASSUMPTIONS:
        w(f"| {no} | {item} | {desc} |")
    w("")
    w("## 4. 문제 목록 (문제 / 근거 쿼리 / 건수 / 해결 방안)")
    w("")
    w("건수는 원본 기준 탐지 결과입니다. 근거 쿼리는 문제 코드를 누르면 5장에서 볼 수 있습니다.")
    current = None
    for code, tbl, problem, rule, cnt, action in problems:
        if tbl != current:
            current = tbl
            w("")
            w(f"### {TABLE_TITLE.get(tbl, tbl)}")
            w("")
            w("| 코드 | 문제 | 어긴 규칙 | 건수 | 해결 방안 |")
            w("|---|---|---|---:|---|")
        w(f"| [{code}](#q-{code.lower()}) | {md_escape(problem)} | {md_escape(rule)} | {cnt:,} | {md_escape(action)} |")
    w("")
    w("## 5. 근거 쿼리")
    w("")
    w("`sql/problems.sql` 에서 그대로 가져왔습니다. `clean.parse_ts` 같은 함수는 `sql/2_3_clean_schema.sql` 에 있습니다.")
    for code, tbl, problem, *_ in problems:
        w("")
        w(f'<a id="q-{code.lower()}"></a>')
        w(f"**{code}** {md_escape(problem)}")
        w("")
        w("```sql")
        w(queries.get(code, "-- (쿼리 없음)"))
        w("```")
    w("")

    OUT_FILE.parent.mkdir(exist_ok=True)
    OUT_FILE.write_text("\n".join(lines), encoding="utf-8")
    print(f"저장: {OUT_FILE.relative_to(BASE_DIR)} (문제 {len(problems)}종)")


if __name__ == "__main__":
    main()
