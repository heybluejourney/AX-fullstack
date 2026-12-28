"""
정제 SQL 함수 테스트 (2_3_clean_schema.sql 의 clean.* 함수)

원본에서 실제로 발견한 값 형식을 넣어 보고, 기대한 결과가 나오는지 확인한다.
변환할 수 없는 값은 오류가 아니라 NULL(None) 이 나와야 한다.

실행 (mission 폴더에서):
    python -m pytest tests/test_clean_functions.py -v
"""

# ── 파이썬 기본 내장 모듈 ──
from datetime import date, datetime

# ── 외부 라이브러리 ──
import pytest


# @pytest.mark.parametrize : 같은 테스트를 (입력, 기대값) 목록만큼 반복 실행
@pytest.mark.parametrize("raw, expected", [
    ("2024-01-07",          datetime(2024, 1, 7)),
    ("2024/01/07",          datetime(2024, 1, 7)),
    ("20240107",            datetime(2024, 1, 7)),
    ("01-07-2024",          datetime(2024, 1, 7)),           # MM-DD-YYYY
    ("11-30-2025",          datetime(2025, 11, 30)),         # 둘째 자리가 30 → 월-일 순서가 맞다는 근거
    ("24.01.07",            datetime(2024, 1, 7)),           # YY.MM.DD
    ("60.10.28",            datetime(1960, 10, 28)),         # 26 보다 크면 1900년대
    ("2024-01-07 13:35:00", datetime(2024, 1, 7, 13, 35)),
    ("2024/01/07 13:35",    datetime(2024, 1, 7, 13, 35)),
    ("20240107133500",      datetime(2024, 1, 7, 13, 35)),   # 14자리
    (" 2024-01-07 ",        datetime(2024, 1, 7)),           # 앞뒤 공백
    ("미입력",              None),
    ("0000-00-00",          None),                           # 모양은 맞지만 없는 날짜
    ("2025-02-30",          None),
    ("",                    None),
    (None,                  None),
])
def test_parse_ts(one, raw, expected):
    assert one("SELECT clean.parse_ts(%s)", (raw,)) == expected


def test_parse_date(one):
    assert one("SELECT clean.parse_date('24.06.18')") == date(2024, 6, 18)


@pytest.mark.parametrize("raw, expected", [
    ("2024-01-07", True), ("2024/01/07 13:35", False), ("20240107133500", False), ("20240107", True),
])
def test_is_date_only(one, raw, expected):
    assert one("SELECT clean.is_date_only(%s)", (raw,)) is expected


@pytest.mark.parametrize("raw, expected", [
    ("35,905", 35905), ("1889P", 1889), ("1,290,000원", 1290000), ("15000", 15000),
    ("-500", -500), ("미입력", None), (None, None),
])
def test_parse_int(one, raw, expected):
    assert one("SELECT clean.parse_int(%s)", (raw,)) == expected


@pytest.mark.parametrize("raw, expected", [
    ("1043308443",    "010-4330-8443"),     # BIGINT 로 저장되며 0 이 사라진 값
    ("01043308443",   "010-4330-8443"),
    ("010-4330-8443", "010-4330-8443"),
    ("123",           None),
])
def test_fmt_phone(one, raw, expected):
    assert one("SELECT clean.fmt_phone(%s)", (raw,)) == expected


@pytest.mark.parametrize("func, raw, expected", [
    ("map_grade", "일반", "BRONZE"), ("map_grade", "Gold", "GOLD"), ("map_grade", "골드", "GOLD"),
    ("map_grade", "vip", "VIP"), ("map_grade", "", None),
    ("map_order_status", "DONE", "CONFIRMED"), ("map_order_status", "3", "PREPARING"),
    ("map_order_status", "5", "DELIVERED"), ("map_order_status", "주문완료", "ORDERED"),
    ("map_pay_method", "무통장", "BANK_TRANSFER"), ("map_pay_method", "CARD", "CARD"),
    ("map_pay_method", "kakaopay", "KAKAOPAY"), ("map_pay_method", "휴대폰", None),
    ("map_pay_status", "SUCCESS", "DONE"), ("map_pay_status", "Y", "DONE"),
    ("map_courier", "CJ", "CJ"), ("map_courier", "CJ대한통운", "CJ"),
    ("map_discount_type", "%", "RATE"), ("map_discount_type", "원", "AMOUNT"),
    ("map_product_status", "soldout", "SOLD_OUT"), ("map_product_status", "1", None),
    ("seller_key", "(주)가전나라", "가전나라"), ("seller_key", "디지털 몰", "디지털몰"),
    ("seller_key", "테크샵 ", "테크샵"),
])
def test_map_functions(one, func, raw, expected):
    # 함수 이름은 위 목록에 있는 고정값이라 f-string 으로 넣어도 안전 (사용자 입력이 아님)
    assert one(f"SELECT clean.{func}(%s)", (raw,)) == expected


@pytest.mark.parametrize("issues, expected", [
    ([], "OK"),
    (["M3"], "FIX"),
    (["M3", "O10a"], "WARN"),          # 가장 무거운 것: WARN > FIX
    (["Y3a", "M3"], "DROP"),
    (["O9", "Y3a", "O10a"], "HOLD"),   # HOLD 가 가장 무거움
])
def test_action_of(one, issues, expected):
    assert one("SELECT clean.action_of(%s::text[])", (issues,)) == expected
