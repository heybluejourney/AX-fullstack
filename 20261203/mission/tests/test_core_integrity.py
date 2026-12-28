"""
정규화 계층(core 스키마 = 새 ERD) 무결성 테스트

[검사 묶음]
  1. 스키마     : 테이블·FK 관계가 설계대로 있는가 (pg_constraint)
  2. 보존성     : clean 의 유효 행이 core 로 빠짐없이·부풀지 않게 옮겨졌는가 (건수·금액 합계)
  3. 엔티티 규칙 : 이관된 데이터가 비즈니스 규칙을 지키는가 (결제·배송·상태·리뷰·포인트·카테고리)
  4. 경고        : 이관 정책상 받아들인 원본 문제 (쿠폰 기간 밖 사용 등) — 실패시키지 않고 건수만 경고
  5. 규칙 강제   : 규칙을 어기는 데이터를 넣으면 DB 가 거부하는가 (넣어 보고 ROLLBACK)

실행 (mission 폴더에서):
    python -m pytest tests/test_core_integrity.py -v -rw
"""

# ── 외부 라이브러리 ──
import psycopg
import pytest
from psycopg import errors   # CheckViolation, UniqueViolation 같은 오류 종류

CORE_TABLES = {
    "member_grade", "order_status", "order_status_transition", "payment_method", "courier",
    "member", "point_history", "category", "seller", "product", "coupon", "member_coupon",
    "cart_item", "orders", "order_item", "order_status_history", "payment", "payment_refund",
    "delivery", "review",
}

# (자식 테이블, 부모 테이블) : 외래키로 연결되어 있어야 하는 관계
FK_RELATIONS = [
    ("member", "member_grade"), ("point_history", "member"), ("point_history", "orders"),
    ("category", "category"), ("product", "category"), ("product", "seller"),
    ("member_coupon", "member"), ("member_coupon", "coupon"),
    ("cart_item", "member"), ("cart_item", "product"),
    ("orders", "member"), ("orders", "member_coupon"), ("orders", "order_status"),
    ("order_item", "orders"), ("order_item", "product"),
    ("order_status_history", "orders"), ("order_status_history", "order_status"),
    ("order_status_transition", "order_status"),
    ("payment", "orders"), ("payment", "payment_method"), ("payment_refund", "payment"),
    ("delivery", "orders"), ("delivery", "courier"),
    ("review", "order_item"), ("review", "member"), ("review", "product"),
]


# ══ 1. 스키마 ══════════════════════════════════════════════
def test_core_tables_exist(q):
    names = {r[0] for r in q("""SELECT table_name FROM information_schema.tables
                                WHERE table_schema = 'core' AND table_type = 'BASE TABLE'""")}
    assert names == CORE_TABLES


@pytest.mark.parametrize("child, parent", FK_RELATIONS, ids=[f"{c}->{p}" for c, p in FK_RELATIONS])
def test_foreign_key_exists(one, child, parent):
    # contype 'f' = FOREIGN KEY, conrelid = 자식 테이블, confrelid = 부모 테이블
    cnt = one("""SELECT count(*) FROM pg_constraint
                 WHERE contype = 'f' AND conrelid = %s::regclass AND confrelid = %s::regclass""",
              (f"core.{child}", f"core.{parent}"))
    assert cnt >= 1


# ══ 2. 보존성 (clean → core) ═══════════════════════════════
PRESERVATION = [
    ("member",     "SELECT count(*) FROM clean.member WHERE is_valid"),
    ("product",    "SELECT count(*) FROM clean.product WHERE is_valid"),
    ("coupon",     "SELECT count(*) FROM clean.coupon WHERE is_valid"),
    ("orders",     "SELECT count(*) FROM clean.orders WHERE is_valid"),
    ("order_item", "SELECT count(*) FROM clean.order_detail d JOIN clean.orders o USING (order_id) "
                   "WHERE d.is_valid AND o.is_valid AND d.merged_into IS NULL"),
    ("payment",    "SELECT count(*) FROM clean.payment WHERE is_valid AND role = 'PAYMENT'"),
    ("payment_refund", "SELECT count(*) FROM clean.payment WHERE is_valid AND role = 'REFUND'"),
    ("delivery",   "SELECT count(*) FROM clean.delivery WHERE is_valid"),
    ("review",     "SELECT count(*) FROM clean.review WHERE is_valid AND matched_detail IS NOT NULL"),
    ("cart_item",  "SELECT count(DISTINCT (member_id, product_id)) FROM clean.cart WHERE is_valid"),
    ("category",   "SELECT count(*) FROM clean.category WHERE is_valid AND merge_into IS NULL"),
]


@pytest.mark.parametrize("table, clean_sql", PRESERVATION, ids=[t for t, _ in PRESERVATION])
def test_row_count_preserved(one, table, clean_sql):
    assert one(f"SELECT count(*) FROM core.{table}") == one(clean_sql)


def test_valid_reviews_all_matched(one):
    # 유효한 리뷰는 모두 주문상품에 연결되어 있어야 한다 (연결 안 된 리뷰는 지움/보류로 판정됐어야 함)
    assert one("SELECT count(*) FROM clean.review WHERE is_valid AND matched_detail IS NULL") == 0


def test_payment_amount_sum_preserved(one):
    core = one("SELECT coalesce(sum(amount), 0) FROM core.payment")
    clean = one("SELECT coalesce(sum(amount), 0) FROM clean.payment WHERE is_valid AND role = 'PAYMENT'")
    assert core == clean


def test_order_item_qty_sum_preserved(one):
    # 같은 상품 여러 줄을 합쳐도 수량 합계는 같아야 한다
    core = one("SELECT sum(qty) FROM core.order_item")
    clean = one("""SELECT sum(d.qty) FROM clean.order_detail d JOIN clean.orders o USING (order_id)
                   WHERE d.is_valid AND o.is_valid""")
    assert core == clean


def test_cart_qty_sum_preserved(one):
    assert one("SELECT sum(qty) FROM core.cart_item") == one("SELECT sum(qty) FROM clean.cart WHERE is_valid")


def test_point_sum_preserved(one):
    core = one("SELECT sum(point_balance) FROM core.member")
    clean = one("SELECT sum(greatest(point, 0)) FROM clean.member WHERE is_valid")
    assert core == clean


# ══ 3. 엔티티 규칙 ═════════════════════════════════════════
RULES = {
    # 규칙 이름 : 위반 건수를 세는 SQL (0 이어야 함)
    "주문 총액 = 주문상품 금액 합계":
        """SELECT count(*) FROM core.orders o
           WHERE total_amount <> (SELECT sum(line_amount) FROM core.order_item i WHERE i.order_id = o.order_id)""",
    "결제 금액 = 주문 총액 - 할인액":
        "SELECT count(*) FROM core.payment p JOIN core.orders o USING (order_id) WHERE p.amount <> o.pay_amount",
    "결제 시각 >= 주문 시각":
        "SELECT count(*) FROM core.payment p JOIN core.orders o USING (order_id) WHERE p.paid_at < o.ordered_at",
    "결제완료 이후 상태면 결제가 있음 (배송완료인데 결제 없는 주문 0건)":
        """SELECT count(*) FROM core.orders o
           WHERE status NOT IN ('ORDERED','CANCELLED')
             AND NOT EXISTS (SELECT 1 FROM core.payment p WHERE p.order_id = o.order_id)""",
    "결제 없는 배송 없음":
        """SELECT count(*) FROM core.delivery d
           WHERE NOT EXISTS (SELECT 1 FROM core.payment p WHERE p.order_id = d.order_id)""",
    "출고일 >= 결제일":
        "SELECT count(*) FROM core.delivery d JOIN core.payment p USING (order_id) WHERE d.shipped_on < p.paid_at::date",
    "배송완료·구매확정·반품이면 도착일 있음":
        """SELECT count(*) FROM core.orders o LEFT JOIN core.delivery d USING (order_id)
           WHERE o.status IN ('DELIVERED','CONFIRMED','RETURNED') AND d.delivered_on IS NULL""",
    "취소·반품이 아닌데 전액 환불된 주문 없음":
        """SELECT count(*) FROM core.v_order_settlement
           WHERE paid_amount IS NOT NULL AND refunded_amount = paid_amount AND status NOT IN ('CANCELLED','RETURNED')""",
    "상태 이력의 마지막 상태 = 현재 상태":
        """SELECT count(*) FROM core.orders o
           WHERE o.status <> (SELECT to_status FROM core.order_status_history h
                               WHERE h.order_id = o.order_id ORDER BY changed_at DESC, history_id DESC LIMIT 1)""",
    "상태 이력은 주문접수로 시작":
        """SELECT count(*) FROM core.orders o
           WHERE (SELECT to_status FROM core.order_status_history h
                   WHERE h.order_id = o.order_id ORDER BY history_id LIMIT 1) <> 'ORDERED'""",
    "상태 이력의 모든 변경이 허용된 흐름":
        """SELECT count(*) FROM core.order_status_history h
           WHERE from_status IS NOT NULL
             AND NOT EXISTS (SELECT 1 FROM core.order_status_transition t
                              WHERE t.from_status = h.from_status AND t.to_status = h.to_status)""",
    "리뷰는 배송완료된 주문상품에만, 도착일 이후":
        """SELECT count(*) FROM core.review r
           JOIN core.order_item i USING (order_item_id) JOIN core.orders o ON o.order_id = i.order_id
           LEFT JOIN core.delivery d ON d.order_id = o.order_id
           WHERE o.status NOT IN ('DELIVERED','CONFIRMED','RETURNED') OR r.created_at::date < d.delivered_on
              OR r.member_id <> o.member_id OR r.product_id <> i.product_id""",
    "포인트 잔액 = 포인트 이력 합계":
        """SELECT count(*) FROM core.member m
           WHERE point_balance <> coalesce((SELECT sum(change_amount) FROM core.point_history h
                                            WHERE h.member_id = m.member_id), 0)""",
    "정상(ACTIVE) 회원은 이메일이 있음":
        "SELECT count(*) FROM core.member WHERE status = 'ACTIVE' AND email IS NULL",
    "이메일 중복 없음 (대소문자 무시)":
        "SELECT count(*) - count(DISTINCT lower(email)) FROM core.member WHERE email IS NOT NULL",
    "재고 0 인데 판매중인 상품 없음":
        "SELECT count(*) FROM core.product WHERE stock = 0 AND status = 'ON_SALE'",
    "카테고리 순환 없음 (모든 카테고리가 대분류까지 3단계 안에 도달)":
        """WITH RECURSIVE up AS (
             SELECT category_id AS start_id, parent_id, 1 AS lvl FROM core.category
             UNION ALL
             SELECT up.start_id, c.parent_id, up.lvl + 1 FROM up JOIN core.category c ON c.category_id = up.parent_id
             WHERE up.lvl < 10)
           SELECT count(*) FROM up WHERE lvl > 3""",
    "쿠폰은 본인에게 발급된 것만 사용":
        """SELECT count(*) FROM core.orders o JOIN core.member_coupon mc USING (member_coupon_id)
           WHERE mc.member_id <> o.member_id""",
    "할인은 쿠폰이 있을 때만":
        "SELECT count(*) FROM core.orders WHERE member_coupon_id IS NULL AND discount_amount > 0",
    "카드번호는 끝 4자리만":
        "SELECT count(*) FROM core.payment WHERE card_last4 IS NOT NULL AND length(card_last4) <> 4",
    "판매자 이름 정규화 키 중복 없음":
        "SELECT count(*) - count(DISTINCT name_key) FROM core.seller",
}


@pytest.mark.parametrize("title", list(RULES))
def test_business_rule(one, title):
    assert one(RULES[title]) == 0, title


def test_every_paid_order_status_history_has_paid(one):
    # 결제가 있는 주문은 이력에 결제완료 단계가 있어야 한다
    assert one("""SELECT count(*) FROM core.payment p
                  WHERE NOT EXISTS (SELECT 1 FROM core.order_status_history h
                                     WHERE h.order_id = p.order_id AND h.to_status = 'PAID')""") == 0


# ══ 4. 경고 (이관 정책상 받아들인 원본 문제 → 실패시키지 않음) ══
def test_warn_coupon_used_outside_period(soft_check):
    base = """FROM core.orders o JOIN core.member_coupon mc USING (member_coupon_id) JOIN core.coupon c USING (coupon_id)
              WHERE o.ordered_at::date NOT BETWEEN c.valid_from AND c.valid_to"""
    soft_check("쿠폰 사용기간 밖 사용 (O10a, 과거 거래라 유지)",
               f"SELECT count(*) {base}", f"SELECT o.order_id {base} LIMIT 3",
               "SELECT count(*) FROM core.orders WHERE member_coupon_id IS NOT NULL", tolerance=1.0)


def test_warn_coupon_restored_from_usage(soft_check):
    base = "FROM core.member_coupon WHERE issue_note LIKE '%사용이력%'"
    soft_check("발급 기록 없이 사용된 쿠폰 → 발급 복원 (O10b)",
               f"SELECT count(*) {base}", f"SELECT member_coupon_id {base} LIMIT 3",
               "SELECT count(*) FROM core.member_coupon", tolerance=1.0)


def test_warn_estimated_status_history(soft_check):
    base = "FROM core.order_status_history WHERE is_estimated"
    soft_check("시각을 추정한 상태 이력 (배송준비·구매확정·취소)",
               f"SELECT count(*) {base}", f"SELECT order_id, to_status {base} LIMIT 3",
               "SELECT count(*) FROM core.order_status_history", tolerance=1.0)


def test_warn_locked_members(soft_check):
    base = "FROM core.member WHERE status = 'LOCKED'"
    soft_check("이메일 중복·오류로 잠근 계정 (M1, M2)",
               f"SELECT count(*) {base}", f"SELECT member_id {base} LIMIT 3",
               "SELECT count(*) FROM core.member", tolerance=1.0)


# ══ 5. 규칙 강제 : 위반 데이터를 넣으면 DB 가 거부해야 한다 ══════
# 각 테스트는 rollback_tx 안에서 실행되고 끝나면 ROLLBACK → 실제 데이터는 바뀌지 않는다
#   errors.CheckViolation   : CHECK 제약 위반
#   errors.UniqueViolation  : UNIQUE / PK 중복
#   errors.RaiseException   : 트리거가 RAISE EXCEPTION 으로 거부
#   errors.ForeignKeyViolation : 없는 부모 참조

def _sample(conn, sql):
    row = conn.execute(sql).fetchone()
    if row is None:
        pytest.skip("검사에 쓸 표본 데이터가 없습니다")
    return row


VIOLATIONS = {
    "판매가 > 정가": (errors.CheckViolation,
        "UPDATE core.product SET sale_price = list_price + 1 WHERE product_id = (SELECT min(product_id) FROM core.product)"),
    "재고 음수": (errors.CheckViolation,
        "UPDATE core.product SET stock = -1 WHERE product_id = (SELECT min(product_id) FROM core.product)"),
    "상품 카테고리 없음": (errors.NotNullViolation,
        "UPDATE core.product SET category_id = NULL WHERE product_id = (SELECT min(product_id) FROM core.product)"),
    "이메일 중복(대소문자만 다름)": (errors.UniqueViolation,
        """INSERT INTO core.member (email, password_hash, name)
           SELECT upper(email), password_hash, 'x' FROM core.member WHERE email IS NOT NULL LIMIT 1"""),
    "비밀번호 평문 저장": (errors.CheckViolation,
        "INSERT INTO core.member (email, password_hash, name) VALUES ('new@test.com', 'pass1234!', 'x')"),
    "없는 등급": (errors.ForeignKeyViolation,
        "UPDATE core.member SET grade_code = 'DIAMOND' WHERE member_id = 1"),
    "포인트 음수 (잔액보다 많이 사용)": (errors.CheckViolation,
        """INSERT INTO core.point_history (member_id, change_amount, reason)
           SELECT member_id, -(point_balance + 1), 'USE' FROM core.member LIMIT 1"""),
    "정률 할인 150%": (errors.CheckViolation,
        "INSERT INTO core.coupon (coupon_name, discount_type, discount_value, valid_from, valid_to) VALUES ('x','RATE',150,'2026-01-01','2026-01-31')"),
    "쿠폰 시작일 > 종료일": (errors.CheckViolation,
        "INSERT INTO core.coupon (coupon_name, discount_type, discount_value, valid_from, valid_to) VALUES ('x','AMOUNT',1000,'2026-02-01','2026-01-01')"),
    "장바구니 수량 0": (errors.CheckViolation,
        "UPDATE core.cart_item SET qty = 0 WHERE (member_id, product_id) = (SELECT member_id, product_id FROM core.cart_item LIMIT 1)"),
    "장바구니 같은 상품 두 줄": (errors.UniqueViolation,
        "INSERT INTO core.cart_item (member_id, product_id, qty) SELECT member_id, product_id, 1 FROM core.cart_item LIMIT 1"),
    # 자기 자신을 부모로 지정하면 CHECK 보다 먼저 BEFORE 트리거의 순환 검사가 거부한다
    "자기 자신을 부모 카테고리로": (errors.RaiseException,
        "UPDATE core.category SET parent_id = category_id WHERE category_id = (SELECT max(category_id) FROM core.category WHERE depth = 2)"),
    "하위 카테고리를 부모로 (순환)": (errors.RaiseException,
        """UPDATE core.category SET parent_id = (SELECT min(category_id) FROM core.category WHERE parent_id = 2)
           WHERE category_id = 2"""),
    "주문 상품 수량 0": (errors.CheckViolation,
        "UPDATE core.order_item SET qty = 0 WHERE order_item_id = (SELECT min(order_item_id) FROM core.order_item)"),
    "주문 후 단가 변경": (errors.RaiseException,
        "UPDATE core.order_item SET unit_price = unit_price + 100 WHERE order_item_id = (SELECT min(order_item_id) FROM core.order_item)"),
    "할인액 > 주문총액": (errors.CheckViolation,
        "UPDATE core.orders SET discount_amount = total_amount + 1 WHERE order_id = (SELECT min(order_id) FROM core.orders WHERE member_coupon_id IS NOT NULL)"),
    "허용되지 않은 상태 변경 (배송완료 → 결제완료)": (errors.RaiseException,
        "UPDATE core.orders SET status = 'PAID' WHERE order_id = (SELECT min(order_id) FROM core.orders WHERE status = 'DELIVERED')"),
    "새 주문이 배송완료 상태로 시작": (errors.RaiseException,
        """INSERT INTO core.orders (member_id, status, receiver_name, ship_address)
           VALUES (1, 'DELIVERED', 'x', '서울')"""),
    "한 주문에 결제 2건": (errors.UniqueViolation,
        "INSERT INTO core.payment (order_id, method_code, amount, paid_at) SELECT order_id, method_code, amount, paid_at FROM core.payment LIMIT 1"),
    "결제 시각 < 주문 시각": (errors.RaiseException,
        "UPDATE core.payment SET paid_at = paid_at - interval '10 years' WHERE payment_id = (SELECT min(payment_id) FROM core.payment)"),
    "결제 금액 ≠ 주문 결제금액": (errors.RaiseException,
        "UPDATE core.payment SET amount = amount * 2 WHERE payment_id = (SELECT min(payment_id) FROM core.payment)"),
    "허용되지 않은 결제수단 (휴대폰)": (errors.ForeignKeyViolation,
        "UPDATE core.payment SET method_code = 'PHONE', card_last4 = NULL WHERE payment_id = (SELECT min(payment_id) FROM core.payment)"),
    "카드번호 전체 저장": (errors.StringDataRightTruncation,
        "UPDATE core.payment SET card_last4 = '1234-5678-9012-3456' WHERE payment_id = (SELECT min(payment_id) FROM core.payment)"),
    "환불 합계 > 결제 금액": (errors.RaiseException,
        "INSERT INTO core.payment_refund (payment_id, amount, refunded_at, reason) SELECT payment_id, amount + 1, paid_at, 'CANCEL' FROM core.payment LIMIT 1"),
    "결제 없는 주문에 배송": (errors.RaiseException,
        """INSERT INTO core.delivery (order_id, courier_code)
           SELECT order_id, 'CJ' FROM core.orders o WHERE NOT EXISTS (SELECT 1 FROM core.payment p WHERE p.order_id = o.order_id) LIMIT 1"""),
    "도착일 < 출고일": (errors.CheckViolation,
        "UPDATE core.delivery SET delivered_on = shipped_on - 1 WHERE delivery_id = (SELECT min(delivery_id) FROM core.delivery WHERE shipped_on IS NOT NULL)"),
    "같은 택배사 운송장 번호 중복": (errors.UniqueViolation,
        """UPDATE core.delivery SET courier_code = x.courier_code, tracking_no = x.tracking_no
             FROM (SELECT courier_code, tracking_no FROM core.delivery ORDER BY delivery_id LIMIT 1) x
            WHERE delivery_id = (SELECT max(delivery_id) FROM core.delivery)"""),
    "없는 택배사": (errors.ForeignKeyViolation,
        "UPDATE core.delivery SET courier_code = 'DHL' WHERE delivery_id = (SELECT min(delivery_id) FROM core.delivery)"),
    "같은 주문상품에 리뷰 2개": (errors.UniqueViolation,
        "INSERT INTO core.review (order_item_id, member_id, product_id, rating, created_at) SELECT order_item_id, member_id, product_id, 5, created_at FROM core.review LIMIT 1"),
    "배송완료 전 주문상품에 리뷰": (errors.RaiseException,
        """INSERT INTO core.review (order_item_id, rating)
           SELECT i.order_item_id, 5 FROM core.order_item i JOIN core.orders o USING (order_id)
            WHERE o.status IN ('PAID','PREPARING','SHIPPING') LIMIT 1"""),
}


@pytest.mark.parametrize("title", list(VIOLATIONS))
def test_db_rejects_violation(rollback_tx, title):
    expected_error, statement = VIOLATIONS[title]
    # pytest.raises(오류종류) : 블록 안에서 그 오류가 나야 통과
    with pytest.raises(expected_error):
        cur = rollback_tx.execute(statement)
        # UPDATE/INSERT 대상이 0행이면 오류가 안 나므로, 표본이 없는 경우를 구분한다
        if cur.rowcount == 0:
            pytest.skip("검사에 쓸 표본 데이터가 없습니다")


def test_review_rating_out_of_range(rollback_tx):
    # 리뷰가 아직 없는 배송완료 주문상품을 찾아 평점 6 을 넣어 본다
    item = _sample(rollback_tx, """SELECT i.order_item_id FROM core.order_item i JOIN core.orders o USING (order_id)
                                   JOIN core.delivery d USING (order_id)
                                   WHERE o.status IN ('DELIVERED','CONFIRMED') AND d.delivered_on IS NOT NULL
                                     AND NOT EXISTS (SELECT 1 FROM core.review r WHERE r.order_item_id = i.order_item_id)
                                   LIMIT 1""")
    with pytest.raises(errors.CheckViolation):
        rollback_tx.execute("INSERT INTO core.review (order_item_id, rating) VALUES (%s, 6)", item)


def test_category_depth_max_3(rollback_tx):
    # 중분류(depth 2) 아래에 소분류(3)는 되지만, 그 아래(4단계)는 CHECK(depth BETWEEN 1 AND 3) 가 막는다
    #   depth 는 트리거가 부모 기준으로 계산하므로 넣는 값(0)은 무시된다
    parent = _sample(rollback_tx, "SELECT min(category_id) FROM core.category WHERE depth = 2")[0]
    l3 = rollback_tx.execute("INSERT INTO core.category (category_name, parent_id, depth) VALUES ('소분류', %s, 0) "
                             "RETURNING category_id, depth", (parent,)).fetchone()
    assert l3[1] == 3
    with pytest.raises(errors.CheckViolation):
        rollback_tx.execute("INSERT INTO core.category (category_name, parent_id, depth) VALUES ('4단계', %s, 0)", (l3[0],))


def test_coupon_used_only_once(rollback_tx):
    # 같은 회원의 다른 주문에 이미 쓴 쿠폰(member_coupon)을 또 붙이면 UNIQUE 위반
    mc, order_id = _sample(rollback_tx, """
        SELECT o.member_coupon_id, o2.order_id FROM core.orders o
        JOIN core.orders o2 ON o2.member_id = o.member_id AND o2.order_id <> o.order_id AND o2.member_coupon_id IS NULL
        WHERE o.member_coupon_id IS NOT NULL LIMIT 1""")
    with pytest.raises(errors.UniqueViolation):
        rollback_tx.execute("UPDATE core.orders SET member_coupon_id = %s WHERE order_id = %s", (mc, order_id))


def test_coupon_of_other_member_rejected(rollback_tx):
    mc, order_id = _sample(rollback_tx, """
        SELECT mc.member_coupon_id, o.order_id FROM core.member_coupon mc
        JOIN core.orders o ON o.member_id <> mc.member_id AND o.member_coupon_id IS NULL
        WHERE NOT EXISTS (SELECT 1 FROM core.orders x WHERE x.member_coupon_id = mc.member_coupon_id) LIMIT 1""")
    with pytest.raises(errors.RaiseException):
        rollback_tx.execute("UPDATE core.orders SET member_coupon_id = %s WHERE order_id = %s", (mc, order_id))


def test_order_total_checked_at_commit(rollback_tx):
    # 주문 총액(1,000원)과 상품 합계(500원)가 다르면 COMMIT 시점에 거부.
    # SET CONSTRAINTS ALL IMMEDIATE : 미뤄 둔(DEFERRED) 검사를 지금 바로 실행
    product_id, price = _sample(rollback_tx, "SELECT product_id, sale_price FROM core.product WHERE sale_price > 1 LIMIT 1")
    order_id = rollback_tx.execute(
        """INSERT INTO core.orders (member_id, total_amount, receiver_name, ship_address)
           VALUES (1, %s, 'x', '서울') RETURNING order_id""", (price + 1000,)).fetchone()[0]
    rollback_tx.execute("INSERT INTO core.order_item (order_id, product_id, qty) VALUES (%s, %s, 1)", (order_id, product_id))
    with pytest.raises(errors.RaiseException):
        rollback_tx.execute("SET CONSTRAINTS ALL IMMEDIATE")


def test_new_order_snapshot_and_history(rollback_tx):
    # 정상 주문 : 단가는 현재 판매가로 자동 기록, 상태 이력은 자동으로 '주문접수' 1건
    product_id, price = _sample(rollback_tx, "SELECT product_id, sale_price FROM core.product LIMIT 1")
    order_id = rollback_tx.execute(
        """INSERT INTO core.orders (member_id, total_amount, receiver_name, ship_address)
           VALUES (1, %s, 'x', '서울') RETURNING order_id""", (price * 2,)).fetchone()[0]
    rollback_tx.execute("INSERT INTO core.order_item (order_id, product_id, qty) VALUES (%s, %s, 2)", (order_id, product_id))
    rollback_tx.execute("SET CONSTRAINTS ALL IMMEDIATE")      # 총액 검사 통과해야 함
    unit = rollback_tx.execute("SELECT unit_price FROM core.order_item WHERE order_id = %s", (order_id,)).fetchone()[0]
    hist = rollback_tx.execute("SELECT to_status FROM core.order_status_history WHERE order_id = %s", (order_id,)).fetchall()
    assert unit == price
    assert hist == [("ORDERED",)]
    # 가격이 바뀌어도 주문 단가는 그대로
    rollback_tx.execute("UPDATE core.product SET sale_price = 1 WHERE product_id = %s", (product_id,))
    assert rollback_tx.execute("SELECT unit_price FROM core.order_item WHERE order_id = %s", (order_id,)).fetchone()[0] == price


def test_stock_zero_becomes_sold_out(rollback_tx):
    pid = _sample(rollback_tx, "SELECT product_id FROM core.product WHERE status = 'ON_SALE' LIMIT 1")[0]
    rollback_tx.execute("UPDATE core.product SET stock = 0 WHERE product_id = %s", (pid,))
    assert rollback_tx.execute("SELECT status FROM core.product WHERE product_id = %s", (pid,)).fetchone()[0] == "SOLD_OUT"


def test_cart_merges_same_product(rollback_tx):
    # 같은 상품을 다시 담으면 줄이 늘지 않고 수량만 바뀐다 (ON CONFLICT ... DO UPDATE)
    member_id, product_id, qty = _sample(rollback_tx, "SELECT member_id, product_id, qty FROM core.cart_item LIMIT 1")
    rollback_tx.execute("""INSERT INTO core.cart_item (member_id, product_id, qty) VALUES (%s, %s, 2)
                           ON CONFLICT (member_id, product_id) DO UPDATE SET qty = core.cart_item.qty + EXCLUDED.qty""",
                        (member_id, product_id))
    rows = rollback_tx.execute("SELECT qty FROM core.cart_item WHERE member_id = %s AND product_id = %s",
                               (member_id, product_id)).fetchall()
    assert rows == [(qty + 2,)]


def test_withdrawn_member_cannot_login(rollback_tx, q):
    # 원본의 평문 비밀번호로 로그인해 본다 : 정상 회원은 성공, 탈퇴 회원은 실패해야 한다
    active = q("""SELECT m.email, s.password, m.member_id FROM core.member m
                  JOIN techmarket.member s USING (member_id) WHERE m.status = 'ACTIVE' LIMIT 1""")[0]
    withdrawn = q("""SELECT m.email, s.password FROM core.member m
                     JOIN techmarket.member s USING (member_id) WHERE m.status = 'WITHDRAWN' AND m.email IS NOT NULL LIMIT 1""")[0]
    assert rollback_tx.execute("SELECT core.login(%s, %s)", active[:2]).fetchone()[0] == active[2]
    assert rollback_tx.execute("SELECT core.login(%s, %s)", active[:1] + ("wrong!",)).fetchone()[0] is None
    assert rollback_tx.execute("SELECT core.login(%s, %s)", withdrawn).fetchone()[0] is None


def test_withdrawn_member_review_hidden(one):
    # 탈퇴 회원의 리뷰는 공개 뷰에 나오지 않는다
    assert one("""SELECT count(*) FROM core.v_review_public r JOIN core.member m USING (member_id)
                  WHERE m.status = 'WITHDRAWN'""") == 0
