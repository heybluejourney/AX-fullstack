"""
정제(Transform) 함수 단위 테스트 ─ DB 없이 실행됨

applyhome_to_db.py 의 정제 함수가 이상한 입력을 받아도 의도대로 동작하는지 확인한다.
"DB 에 들어가기 전" 단계를 지키는 테스트라서, 정제 규칙을 바꿀 때 실수를 바로 잡아 준다.

실행 (20261203 폴더에서):
    python -m pytest data_pipeline/tests/test_transform.py -v
"""

from datetime import date

import pytest

from applyhome_to_db import (
    OTHER_NOTICE_SPEC,
    PUBLIC_PRICE_PER_PYEONG_MAX,
    clean_str,
    pick,
    split_statements,
    to_date,
    to_float,
    to_int,
    transform_by_spec,
    transform_model,
    transform_models_all,
    transform_notices,
    transform_opt_model,
)


# @pytest.mark.parametrize: 같은 테스트를 여러 (입력, 기대값) 조합으로 반복 실행
#   → 테스트 함수 하나로 여러 경우를 확인할 수 있고, 실패하면 어떤 입력에서 틀렸는지 알려줌
@pytest.mark.parametrize("raw, expected", [
    ("  서울 ", "서울"),   # 앞뒤 공백 제거
    ("", None),            # 빈 문자열 → NULL
    ("   ", None),         # 공백만 → NULL
    (None, None),
    (123, "123"),          # 숫자도 문자열로
])
def test_clean_str(raw, expected):
    assert clean_str(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("2026-12-03", date(2026, 12, 3)),
    ("20261203", date(2026, 12, 3)),   # 하이픈 없는 형식도 허용
    ("2026-02-30", None),              # 존재하지 않는 날짜
    ("", None),
    ("abc", None),
])
def test_to_date(raw, expected):
    assert to_date(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("1,234", 1234),
    ("0", 0),
    ("12.0", 12),
    ("", None),
    ("없음", None),
])
def test_to_int(raw, expected):
    assert to_int(raw) == expected


def test_to_float():
    assert to_float("79.0470") == pytest.approx(79.047)  # approx: 소수 오차를 허용해서 비교
    assert to_float("x") is None


def make_item(**override):
    """주택형 API 응답 1건 샘플. 필요한 값만 바꿔서 쓴다. (**override: 이름=값 인자를 딕셔너리로 받음)"""
    item = {
        "HOUSE_MANAGE_NO": "2026000001", "PBLANC_NO": "2026000001", "MODEL_NO": "01",
        "HOUSE_TY": "084.9900A", "SUPLY_AR": "112.4000", "LTTOT_TOP_AMOUNT": "68000",
        "SUPLY_HSHLDCO": 100, "SPSPLY_HSHLDCO": 50,
    }
    item.update(override)
    return item


def test_transform_model_calculation():
    """평형·평당가·세대수 합계 계산이 정확한지"""
    row = transform_model(make_item())
    assert row["excl_ar"] == 84.99                                   # "084.9900A" → 84.99
    assert row["suply_pyeong"] == pytest.approx(112.4 / 3.3058, abs=0.01)
    assert row["price_per_pyeong"] == pytest.approx(68000 / row["suply_pyeong"], abs=0.1)
    assert row["tot_hshldco"] == 150
    assert row["is_valid"] is True


@pytest.mark.parametrize("override, reason", [
    ({"LTTOT_TOP_AMOUNT": "0"}, "금액 0 = 미입력"),
    ({"LTTOT_TOP_AMOUNT": ""}, "금액 빈 값"),
    ({"SUPLY_AR": "0"}, "면적 0"),
    ({"SUPLY_AR": "7904.7"}, "면적 오타 (400㎡ 초과)"),
    ({"LTTOT_TOP_AMOUNT": "7200", "SUPLY_AR": "84.19"}, "평당 300만원 미만 (임대 보증금 수준)"),
    ({"LTTOT_TOP_AMOUNT": "6937900"}, "평당 2억원 초과 (단위 오류)"),
])
def test_transform_model_marks_invalid(override, reason):
    """이상값은 삭제하지 않고 is_valid=False 로 표시해야 한다"""
    row = transform_model(make_item(**override))
    assert row["is_valid"] is False, reason


def test_public_housing_price_cap():
    """국민주택은 평당가 상한(1억) 초과 시 is_valid=False (예: 0 하나 더 붙은 입력 오류)"""
    item = make_item(LTTOT_TOP_AMOUNT="461940", SUPLY_AR="82.88")   # 의왕월암 실제 사례
    key = ("2026000001", "2026000001")
    public = transform_models_all([item], {key: {"house_dtl_secd_nm": "국민"}})
    private = transform_models_all([item], {key: {"house_dtl_secd_nm": "민영"}})
    assert public[0]["price_per_pyeong"] > PUBLIC_PRICE_PER_PYEONG_MAX
    assert public[0]["is_valid"] is False
    assert private[0]["is_valid"] is True   # 민영은 같은 금액이어도 2억 미만이면 정상


def test_models_without_notice_are_dropped():
    """공고 목록에 없는 주택형은 버려야 한다 (외래키 위반 방지)"""
    rows = transform_models_all([make_item()], notices={})
    assert rows == []


def test_pick_uses_first_available_key():
    """API 마다 이름이 다른 항목: 후보 중 값이 있는 첫 번째를 고른다"""
    assert pick({"SUBSCRPT_RCEPT_BGNDE": "20261201"}, ("RCEPT_BGNDE", "SUBSCRPT_RCEPT_BGNDE")) == "20261201"
    assert pick({"RCEPT_BGNDE": "", "SUBSCRPT_RCEPT_BGNDE": "x"}, ("RCEPT_BGNDE", "SUBSCRPT_RCEPT_BGNDE")) == "x"
    assert pick({}, ("A",)) is None


def test_other_notice_spec_handles_compact_dates():
    """공공지원 민간임대처럼 날짜가 '20261123' 형식이어도 같은 날짜로 변환"""
    row = transform_by_spec(
        {"HOUSE_MANAGE_NO": "1", "PBLANC_NO": "1", "RCRIT_PBLANC_DE": "20261123",
         "SUBSCRPT_RCEPT_BGNDE": "20261130", "HOUSE_DETAIL_SECD_NM": "공공지원민간임대"},
        OTHER_NOTICE_SPEC,
    )
    assert row["rcrit_pblanc_de"] == date(2026, 11, 23)
    assert row["rcept_bgnde"] == date(2026, 11, 30)
    assert row["house_dtl_secd_nm"] == "공공지원민간임대"   # HOUSE_DETAIL_SECD_NM 도 인식


def test_opt_model_amount_with_comma():
    """임의공급 금액 '59,730' → 59730, 전용면적은 주택형 이름에서 계산"""
    row = transform_opt_model({"HOUSE_MANAGE_NO": "1", "PBLANC_NO": "1", "MODEL_NO": "01",
                               "HOUSE_TY": "084.8664B", "LTTOT_TOP_AMOUNT": "59,730", "SUPLY_HSHLDCO": 10})
    assert row["lttot_top_amount"] == 59730
    assert row["excl_ar"] == pytest.approx(84.8664)


def test_notice_date_filter():
    items = [{"HOUSE_MANAGE_NO": str(i), "PBLANC_NO": str(i), "RCRIT_PBLANC_DE": d}
             for i, d in enumerate(["2025-12-31", "2026-01-01", "20260615"])]
    rows = transform_notices(items, OTHER_NOTICE_SPEC, since=date(2026, 1, 1))
    assert sorted(k[0] for k in rows) == ["1", "2"]


def test_split_statements():
    """normalize.sql 을 문장 단위로 자르기: 주석 줄은 버리고, 줄 끝 ; 기준"""
    text = "-- 주석\nSELECT 1;\nSELECT\n  2;\n"
    assert split_statements(text) == ["SELECT 1", "SELECT\n  2"]


def test_duplicate_models_are_deduplicated():
    """같은 (공고, 모델번호) 가 두 번 오면 하나만 남아야 한다 (기본키 중복 방지)"""
    key = ("2026000001", "2026000001")
    rows = transform_models_all([make_item(), make_item()], {key: {"house_dtl_secd_nm": "민영"}})
    assert len(rows) == 1
