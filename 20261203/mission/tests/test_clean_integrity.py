"""
정제 계층(clean 스키마) 무결성 테스트

[검사 묶음]
  1. 보존성   : 원본 행 수 = 정제 행 수 + rejected 행 수 (원본 한 행도 사라지지 않음)
  2. 추적성   : 정제 행마다 원본 행(src_ctid)이 실제로 있음
  3. 변환 일치 : 원본 값을 정제 함수로 다시 변환하면 정제 값과 같음
  4. 변환 실패 : 값이 있었는데 NULL 이 된 비율 (원본 품질 → 경고)
  5. 판정 규칙 : 문제 코드가 코드표에 있고, action 이 코드로 계산한 값과 같음
  6. 필수 규칙 : PK, 평문 비밀번호 없음

실행 (mission 폴더에서):
    python -m pytest tests/test_clean_integrity.py -v -rw
"""

import pytest

from refine import SOURCE_TABLES

# 원본 테이블 → 정제 테이블의 PK 컬럼
CLEAN_PK = {
    "category": "cat_id", "member": "member_id", "product": "product_id", "coupon": "coupon_id",
    "orders": "order_id", "order_detail": "detail_id", "payment": "pay_seq",
    "delivery": "delivery_id", "review": "review_seq", "cart": "cart_seq",
}

# (정제 테이블, 정제 컬럼, 원본 값을 다시 변환하는 식)  ※ s = 원본 행
CONVERSIONS = [
    ("member",       "birth_date",  "clean.parse_date(s.birth)"),
    ("member",       "joined_at",   "clean.parse_ts(s.join_date)"),
    ("member",       "phone",       "clean.fmt_phone(s.phone::text)"),
    ("member",       "point",       "clean.parse_int(s.point)"),
    ("member",       "grade",       "clean.map_grade(s.grade)"),
    ("product",      "list_price",  "clean.parse_int(s.price)"),
    ("product",      "registered_at", "clean.parse_ts(s.reg_date)"),
    ("orders",       "ordered_at",  "clean.parse_ts(s.order_date)"),
    ("orders",       "status",      "clean.map_order_status(s.status)"),
    ("payment",      "paid_at",     "clean.parse_ts(s.pay_date)"),
    ("payment",      "method",      "clean.map_pay_method(s.pay_method)"),
    ("delivery",     "shipped_on",  "clean.parse_date(s.ship_date)"),
    ("delivery",     "delivered_on", "clean.parse_date(s.arrive_date)"),
    ("delivery",     "courier_code", "clean.map_courier(s.courier)"),
    ("review",       "written_on",  "clean.parse_date(s.write_date)"),
    ("cart",         "added_on",    "clean.parse_date(s.add_date)"),
]

# (정제 테이블, 정제 컬럼, 원본 컬럼, 허용 비율) : 원본에 값이 있었는데 변환 결과가 NULL 인 비율을 본다
NULL_CHECKS = [
    ("member", "birth_date", "birth", 0.01), ("member", "joined_at", "join_date", 0.01),
    ("orders", "ordered_at", "order_date", 0.01), ("payment", "paid_at", "pay_date", 0.01),
    ("delivery", "shipped_on", "ship_date", 0.01), ("review", "written_on", "write_date", 0.01),
    # 결제수단 '휴대폰'은 변환 실패가 아니라 허용 목록에 없는 값 → 정책상 보류(Y8). 경고만 (허용 100%)
    ("payment", "method", "pay_method", 1.0),
]


# ── 1. 보존성 ──────────────────────────────────────────────
@pytest.mark.parametrize("table", SOURCE_TABLES)
def test_row_preservation(one, table):
    src = one(f"SELECT count(*) FROM techmarket.{table}")
    cleaned = one(f"SELECT count(*) FROM clean.{table}")
    rejected = one("SELECT count(*) FROM clean.rejected WHERE src_table = %s", (table,))
    assert src == cleaned + rejected, f"{table}: 원본 {src} ≠ 정제 {cleaned} + rejected {rejected}"


# ── 2. 추적성 ──────────────────────────────────────────────
@pytest.mark.parametrize("table", SOURCE_TABLES)
def test_every_clean_row_points_to_source(one, table):
    # 정제 행의 src_ctid 로 원본 행을 찾을 수 있어야 한다 (원본에 PK 가 없어도 추적 가능)
    missing = one(f"""SELECT count(*) FROM clean.{table} c
                      WHERE NOT EXISTS (SELECT 1 FROM techmarket.{table} s WHERE s.ctid = c.src_ctid)""")
    assert missing == 0


def test_rejected_rows_point_to_source(one):
    missing = one("""SELECT count(*) FROM clean.rejected r
                     WHERE NOT EXISTS (SELECT 1 FROM techmarket.category s WHERE r.src_table = 'category' AND s.ctid = r.src_ctid)
                       AND NOT EXISTS (SELECT 1 FROM techmarket.orders s WHERE r.src_table = 'orders' AND s.ctid = r.src_ctid)
                       AND NOT EXISTS (SELECT 1 FROM techmarket.order_detail s WHERE r.src_table = 'order_detail' AND s.ctid = r.src_ctid)
                       AND NOT EXISTS (SELECT 1 FROM techmarket.payment s WHERE r.src_table = 'payment' AND s.ctid = r.src_ctid)
                       AND NOT EXISTS (SELECT 1 FROM techmarket.delivery s WHERE r.src_table = 'delivery' AND s.ctid = r.src_ctid)
                       AND NOT EXISTS (SELECT 1 FROM techmarket.review s WHERE r.src_table = 'review' AND s.ctid = r.src_ctid)
                       AND NOT EXISTS (SELECT 1 FROM techmarket.cart s WHERE r.src_table = 'cart' AND s.ctid = r.src_ctid)""")
    assert missing == 0


# ── 3. 변환 일치 ───────────────────────────────────────────
@pytest.mark.parametrize("table, col, expr", CONVERSIONS, ids=[f"{t}.{c}" for t, c, _ in CONVERSIONS])
def test_conversion_matches_source(one, table, col, expr):
    # IS DISTINCT FROM : NULL 끼리도 "같다"로 비교 (= 는 NULL 이 있으면 결과가 NULL)
    diff = one(f"""SELECT count(*) FROM clean.{table} c JOIN techmarket.{table} s ON s.ctid = c.src_ctid
                   WHERE c.{col} IS DISTINCT FROM {expr}""")
    assert diff == 0


# ── 4. 변환 실패 비율 (원본 품질 → 경고) ───────────────────
@pytest.mark.parametrize("table, col, src_col, tolerance", NULL_CHECKS, ids=[f"{t[0]}.{t[1]}" for t in NULL_CHECKS])
def test_conversion_null_ratio(soft_check, table, col, src_col, tolerance):
    base = f"FROM clean.{table} c JOIN techmarket.{table} s ON s.ctid = c.src_ctid WHERE s.{src_col} IS NOT NULL AND c.{col} IS NULL"
    soft_check(f"{table}.{col} 변환 실패",
               f"SELECT count(*) {base}",
               f"SELECT s.{src_col} {base} LIMIT 3",
               f"SELECT count(*) FROM clean.{table}",
               tolerance=tolerance)


# ── 5. 판정 규칙 ───────────────────────────────────────────
@pytest.mark.parametrize("table", SOURCE_TABLES)
def test_issue_codes_are_defined(one, table):
    unknown = one(f"""SELECT count(*) FROM clean.{table}, unnest(issues) code
                      WHERE code NOT IN (SELECT code FROM clean.issue_rule)""")
    assert unknown == 0


@pytest.mark.parametrize("table", SOURCE_TABLES)
def test_action_matches_issues(one, table):
    wrong = one(f"SELECT count(*) FROM clean.{table} WHERE action IS DISTINCT FROM clean.action_of(issues)")
    assert wrong == 0


def test_rejected_are_hold_or_drop(one):
    # rejected 행은 이관되지 않으므로 처리 방향이 보류 또는 지움이어야 한다
    bad = one("""SELECT count(*) FROM clean.rejected r JOIN clean.issue_rule i USING (code)
                 WHERE i.action NOT IN ('HOLD','DROP')""")
    assert bad == 0


def test_hold_reasons_cascade_to_children(one):
    # 보류된 주문의 하위 행(상세·결제·배송) 중 이관되는(is_valid) 행이 없어야 한다
    leaked = one("""SELECT count(*) FROM clean.orders o
                    WHERE o.action = 'HOLD' AND (
                          EXISTS (SELECT 1 FROM clean.order_detail d WHERE d.order_id = o.order_id AND d.is_valid)
                       OR EXISTS (SELECT 1 FROM clean.payment p WHERE p.order_id = o.order_id AND p.is_valid AND p.role <> 'NONE')
                       OR EXISTS (SELECT 1 FROM clean.delivery v WHERE v.order_id = o.order_id AND v.is_valid))""")
    assert leaked == 0


# ── 6. 필수 규칙 ───────────────────────────────────────────
@pytest.mark.parametrize("table", SOURCE_TABLES)
def test_clean_table_has_primary_key(one, table):
    # pg_constraint : 제약조건 목록. contype 'p' = PRIMARY KEY
    # 'clean.x'::regclass : 테이블 이름 → 테이블 OID(내부 번호)
    has_pk = one("SELECT count(*) FROM pg_constraint WHERE conrelid = %s::regclass AND contype = 'p'",
                 (f"clean.{table}",))
    assert has_pk == 1


def test_no_plaintext_password_in_clean(one):
    # bcrypt 해시는 '$2a$' 로 시작한다
    plain = one("SELECT count(*) FROM clean.member WHERE password_hash NOT LIKE '$2_$%'")
    assert plain == 0


def test_payment_role_is_consistent(one):
    # 원결제(PAYMENT)는 완료·양수, 환불(REFUND)은 음수 완료 또는 취소 행이어야 한다
    bad = one("""SELECT count(*) FROM clean.payment
                 WHERE (role = 'PAYMENT' AND NOT (pay_status = 'DONE' AND amount > 0))
                    OR (role = 'REFUND'  AND NOT ((pay_status = 'DONE' AND amount < 0)
                                               OR (pay_status = 'CANCELLED' AND amount <> 0)))""")
    assert bad == 0
