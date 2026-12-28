"""
budongsan DB 데이터 무결성 테스트

applyhome_to_db.py 로 적재한 데이터가 "믿고 분석해도 되는 상태"인지 SQL 로 검증한다.

[무결성의 종류]  ─ 데이터베이스 교과서의 분류를 그대로 테스트 묶음(class)으로 만들었다
  1. 스키마        : 테이블·기본키·외래키가 설계대로 존재하는가
  2. 개체 무결성   : 기본키가 비어 있지 않고 중복이 없는가 (행 하나를 정확히 집어낼 수 있는가)
  3. 참조 무결성   : 주택형이 가리키는 공고가 실제로 있는가 (고아 데이터 없음)
  4. 도메인 무결성 : 값이 허용된 범위·형식 안에 있는가 (지역명, 날짜 형식, 음수 금지 등)
  5. 계산 일관성   : 파이프라인이 계산한 값(평형, 평당가, is_valid)이 공식과 맞는가
  6. 원본 일관성   : 정제된 컬럼이 raw(API 원본) 값과 같은가
  7. 업무 규칙     : 청약 일정 순서, 세대수 합계 등 "부동산 청약" 도메인의 규칙
  8. 원본 10개 전체: 위 규칙 중 공통으로 적용되는 것을 API 10개 테이블 모두에 반복 검사

  ※ 1~7 은 분석에 쓰는 APT 테이블을 자세히, 8 은 나머지 테이블까지 넓게 본다.
     정규화 계층(core) 테스트는 test_core_integrity.py

[강한 규칙 vs 약한 규칙]
  - 강한 규칙(assert)  : 우리 파이프라인이 보장해야 하는 것 → 하나라도 어기면 테스트 실패
  - 약한 규칙(warning) : 원본(청약홈) 데이터 자체의 품질 문제 → 우리가 고칠 수 없으므로
                         경고로 알려주고, 허용 비율(TOLERANCE)을 넘을 때만 실패

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install pytest "psycopg[binary]" python-dotenv
  - pytest (9.2.0) : 테스트 실행 도구 (conftest.py 참고)
  - psycopg (3.3.9) : PostgreSQL 접속
──────────────────────────────────────────────

실행 (20261203 폴더에서, DB 에 데이터가 적재되어 있어야 함):
    python -m pytest data_pipeline/tests -v          # 전체 테스트
    python -m pytest data_pipeline/tests -v -rw      # -rw: 경고(약한 규칙 위반) 내용까지 출력
"""

import pytest

from applyhome_to_db import (
    AREA_RANGE, DATASETS, PRICE_PER_PYEONG_RANGE, PUBLIC_PRICE_PER_PYEONG_MAX, PYEONG_M2,
)

# 공고·주택형을 연결할 때 반복해서 쓰는 조건
JOIN_KEY = "m.house_manage_no = a.house_manage_no AND m.pblanc_no = a.pblanc_no"

# 약한 규칙 검사(soft_check)는 conftest.py 의 fixture 를 사용한다


# ══════════════════════════════════════════════
# 1. 스키마: 설계(schema.sql)대로 만들어졌는가
# ══════════════════════════════════════════════
class TestSchema:
    def test_tables_exist(self, q):
        # information_schema: PostgreSQL 이 테이블·컬럼 정보를 보여주는 시스템 뷰
        tables = {r[0] for r in q(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        )}
        assert {"apt_subscription", "apt_subscription_model"} <= tables   # <= : 부분집합인지 검사

    @pytest.mark.parametrize("table, kind", [
        ("apt_subscription", "PRIMARY KEY"),
        ("apt_subscription_model", "PRIMARY KEY"),
        ("apt_subscription_model", "FOREIGN KEY"),
    ])
    def test_constraints_exist(self, q, table, kind):
        """제약조건이 없으면 DB 가 잘못된 데이터를 막아주지 못한다"""
        n = q(
            """SELECT count(*) FROM information_schema.table_constraints
               WHERE table_name = %s AND constraint_type = %s""",
            (table, kind),
        )[0][0]
        assert n == 1, f"{table} 에 {kind} 가 없습니다"

    def test_tables_not_empty(self, q):
        assert q("SELECT count(*) FROM apt_subscription")[0][0] > 0
        assert q("SELECT count(*) FROM apt_subscription_model")[0][0] > 0


# ══════════════════════════════════════════════
# 2. 개체 무결성: 기본키
# ══════════════════════════════════════════════
class TestEntityIntegrity:
    def test_notice_pk_unique(self, q):
        # GROUP BY 키 HAVING count(*) > 1 : 같은 키가 2번 이상 나온 것 = 중복
        dup = q("""SELECT house_manage_no, pblanc_no FROM apt_subscription
                   GROUP BY 1, 2 HAVING count(*) > 1""")
        assert dup == []

    def test_model_pk_unique(self, q):
        dup = q("""SELECT house_manage_no, pblanc_no, model_no FROM apt_subscription_model
                   GROUP BY 1, 2, 3 HAVING count(*) > 1""")
        assert dup == []

    @pytest.mark.parametrize("column", [
        "house_nm", "subscrpt_area_nm", "rent_secd_nm", "house_secd_nm",
        "rcrit_pblanc_de", "rcept_bgnde", "rcept_endde", "przwner_presnatn_de", "tot_suply_hshldco",
    ])
    def test_notice_required_columns_not_null(self, q, column):
        """분석에 꼭 필요한 컬럼은 비어 있으면 안 된다 (스키마에서는 NULL 허용이라 테스트로 지킨다)"""
        # 컬럼 이름은 %s 로 넣을 수 없어서 f-string 을 쓴다. 위 목록의 고정된 값만 들어가므로 안전
        n = q(f"SELECT count(*) FROM apt_subscription WHERE {column} IS NULL")[0][0]
        assert n == 0, f"{column} 이 비어 있는 공고 {n}건"


# ══════════════════════════════════════════════
# 3. 참조 무결성: 공고 ↔ 주택형
# ══════════════════════════════════════════════
class TestReferentialIntegrity:
    def test_no_orphan_models(self, q):
        """공고가 없는 주택형(고아 데이터)이 없어야 한다"""
        # NOT EXISTS (...): 괄호 안 조건에 맞는 행이 "하나도 없으면" 참
        n = q(f"""SELECT count(*) FROM apt_subscription_model m
                  WHERE NOT EXISTS (SELECT 1 FROM apt_subscription a WHERE {JOIN_KEY})""")[0][0]
        assert n == 0

    def test_every_notice_has_models(self, q):
        """주택형이 하나도 없는 공고는 분양가 분석에서 통째로 빠지므로 확인한다"""
        rows = q(f"""SELECT house_nm FROM apt_subscription a
                     WHERE NOT EXISTS (SELECT 1 FROM apt_subscription_model m WHERE {JOIN_KEY})
                     LIMIT 5""")
        assert rows == [], f"주택형 없는 공고: {rows}"


# ══════════════════════════════════════════════
# 4. 도메인 무결성: 값의 범위·형식
# ══════════════════════════════════════════════
SIDO = {"서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기",
        "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"}


class TestDomainIntegrity:
    def test_area_names_are_valid_sido(self, q):
        """공급지역은 17개 시도 중 하나여야 한다 (지역 비교 분석의 기준)"""
        areas = {r[0] for r in q("SELECT DISTINCT subscrpt_area_nm FROM apt_subscription")}
        assert areas <= SIDO, f"알 수 없는 지역: {areas - SIDO}"

    def test_rent_secd_values(self, q):
        values = {r[0] for r in q("SELECT DISTINCT rent_secd_nm FROM apt_subscription")}
        assert values <= {"분양주택", "분양전환 가능임대", "분양전환 불가임대"}, values

    def test_house_dtl_secd_values(self, q):
        values = {r[0] for r in q("SELECT DISTINCT house_dtl_secd_nm FROM apt_subscription")}
        assert values <= {"민영", "국민"}, values

    def test_move_in_month_format(self, q):
        """입주예정월은 YYYYMM 형식 (월은 01~12)"""
        # ~ : PostgreSQL 정규표현식 일치 연산자,  !~ : 불일치
        bad = q("""SELECT house_nm, mvn_prearnge_ym FROM apt_subscription
                   WHERE mvn_prearnge_ym !~ '^(19|20)[0-9]{2}(0[1-9]|1[0-2])$' LIMIT 5""")
        assert bad == []

    def test_no_future_notice(self, q):
        """모집공고일이 수집 시점보다 미래일 수 없다"""
        n = q("SELECT count(*) FROM apt_subscription WHERE rcrit_pblanc_de > collected_at::date")[0][0]
        assert n == 0

    def test_counts_not_negative(self, q):
        n = q("""SELECT count(*) FROM apt_subscription_model
                 WHERE gnrl_hshldco < 0 OR spsply_hshldco < 0 OR lttot_top_amount < 0""")[0][0]
        n += q("SELECT count(*) FROM apt_subscription WHERE tot_suply_hshldco < 0")[0][0]
        assert n == 0

    def test_exclusive_area_le_supply_area(self, q):
        """전용면적은 공급면적(전용 + 주거공용)보다 클 수 없다"""
        bad = q("SELECT house_ty, suply_ar FROM apt_subscription_model WHERE excl_ar > suply_ar LIMIT 5")
        assert bad == []


# ══════════════════════════════════════════════
# 5. 계산 일관성: 파이프라인이 만든 값
# ══════════════════════════════════════════════
class TestDerivedValues:
    def test_total_households_is_sum(self, q):
        n = q("""SELECT count(*) FROM apt_subscription_model
                 WHERE tot_hshldco <> gnrl_hshldco + spsply_hshldco""")[0][0]
        assert n == 0

    def test_pyeong_formula(self, q):
        # 저장할 때 소수 2자리로 반올림했으므로 0.01 까지 오차 허용
        n = q("SELECT count(*) FROM apt_subscription_model WHERE abs(suply_pyeong - suply_ar / %s) > 0.01",
              (PYEONG_M2,))[0][0]
        assert n == 0

    def test_price_per_pyeong_formula(self, q):
        n = q("""SELECT count(*) FROM apt_subscription_model
                 WHERE price_per_pyeong IS NOT NULL
                   AND abs(price_per_pyeong - lttot_top_amount / suply_pyeong) > 0.1""")[0][0]
        assert n == 0

    def test_is_valid_matches_rules(self, q):
        """is_valid 가 정제 규칙(applyhome_to_db.py 의 기준값)과 정확히 일치하는지 SQL 로 다시 계산"""
        mismatch = q(f"""
            SELECT m.house_manage_no, m.model_no, m.is_valid
            FROM apt_subscription_model m JOIN apt_subscription a ON {JOIN_KEY}
            WHERE m.is_valid IS DISTINCT FROM COALESCE((
                    m.suply_ar BETWEEN %(a0)s AND %(a1)s
                AND m.price_per_pyeong BETWEEN %(p0)s AND %(p1)s
                AND NOT (a.house_dtl_secd_nm = '국민' AND m.price_per_pyeong > %(pub)s)
            ), FALSE)
            LIMIT 5""",
            # IS DISTINCT FROM: NULL 도 값처럼 비교하는 "다르다" 연산자 (NULL <> 값 은 NULL 이 되는 문제 해결)
            # COALESCE(값, FALSE): 값이 NULL 이면 FALSE (면적/금액이 비어 있으면 규칙상 is_valid=False)
            {"a0": AREA_RANGE[0], "a1": AREA_RANGE[1],
             "p0": PRICE_PER_PYEONG_RANGE[0], "p1": PRICE_PER_PYEONG_RANGE[1],
             "pub": PUBLIC_PRICE_PER_PYEONG_MAX},
        )
        assert mismatch == []

    def test_valid_rows_have_price(self, q):
        n = q("""SELECT count(*) FROM apt_subscription_model
                 WHERE is_valid AND (lttot_top_amount IS NULL OR price_per_pyeong IS NULL)""")[0][0]
        assert n == 0


# ══════════════════════════════════════════════
# 6. 원본 일관성: 정제 컬럼 == raw(API 원본)
# ══════════════════════════════════════════════
class TestRawConsistency:
    @pytest.mark.parametrize("column, raw_key", [
        ("house_manage_no", "HOUSE_MANAGE_NO"),
        ("house_nm", "HOUSE_NM"),
        ("subscrpt_area_nm", "SUBSCRPT_AREA_CODE_NM"),
        ("rent_secd_nm", "RENT_SECD_NM"),
    ])
    def test_notice_columns_match_raw(self, q, column, raw_key):
        # raw->>'키': JSONB 에서 값을 "문자열"로 꺼내는 연산자. trim: 앞뒤 공백 제거
        n = q(f"SELECT count(*) FROM apt_subscription WHERE {column} IS DISTINCT FROM trim(raw->>%s)",
              (raw_key,))[0][0]
        assert n == 0

    def test_notice_date_matches_raw(self, q):
        n = q("""SELECT count(*) FROM apt_subscription
                 WHERE rcrit_pblanc_de IS DISTINCT FROM (raw->>'RCRIT_PBLANC_DE')::date""")[0][0]
        assert n == 0

    def test_model_amount_matches_raw(self, q):
        # 원본 금액이 0 이면 우리는 NULL 로 바꿨으므로 NULLIF(…, 0) 으로 맞춰서 비교
        n = q("""SELECT count(*) FROM apt_subscription_model
                 WHERE lttot_top_amount IS DISTINCT FROM NULLIF((raw->>'LTTOT_TOP_AMOUNT')::int, 0)""")[0][0]
        assert n == 0


# ══════════════════════════════════════════════
# 7. 업무 규칙: 청약 도메인의 규칙
# ══════════════════════════════════════════════
class TestBusinessRules:
    def test_notice_before_reception(self, q):
        """[강한 규칙] 모집공고가 먼저 나오고 나서 청약 접수가 시작된다"""
        bad = q("SELECT house_nm FROM apt_subscription WHERE rcrit_pblanc_de > rcept_bgnde LIMIT 5")
        assert bad == []

    def test_reception_period_order(self, q):
        """[강한 규칙] 접수 시작일 ≤ 접수 종료일"""
        bad = q("SELECT house_nm FROM apt_subscription WHERE rcept_bgnde > rcept_endde LIMIT 5")
        assert bad == []

    def test_winner_announced_after_reception(self, soft_check):
        """[약한 규칙] 당첨자 발표는 접수가 끝난 뒤. 원본 입력 오류가 있을 수 있어 경고로 처리"""
        soft_check(
            "접수 종료일 > 당첨자 발표일",
            "SELECT count(*) FROM apt_subscription WHERE rcept_endde > przwner_presnatn_de",
            """SELECT house_nm, rcept_endde::text, przwner_presnatn_de::text FROM apt_subscription
               WHERE rcept_endde > przwner_presnatn_de LIMIT 3""",
            "SELECT count(*) FROM apt_subscription",
        )

    def test_model_households_not_exceed_notice(self, q):
        """[강한 규칙] 주택형 세대수 합계는 공고 총공급세대를 넘을 수 없다.
        (본청약 공고는 사전청약 당첨자 몫이 주택형에서 빠져 '작을' 수는 있다)"""
        bad = q(f"""
            SELECT a.house_nm, a.tot_suply_hshldco, sum(m.tot_hshldco)
            FROM apt_subscription a JOIN apt_subscription_model m ON {JOIN_KEY}
            GROUP BY a.house_manage_no, a.pblanc_no, a.house_nm, a.tot_suply_hshldco
            HAVING sum(m.tot_hshldco) > a.tot_suply_hshldco
            LIMIT 5""")
        assert bad == []

    def test_model_households_match_notice_except_main_subscription(self, soft_check):
        """[약한 규칙] 본청약이 아닌 공고는 주택형 합계 = 공고 총공급세대 여야 정상"""
        mismatch_sql = f"""
            FROM apt_subscription a
            JOIN (SELECT house_manage_no, pblanc_no, sum(tot_hshldco) AS s
                  FROM apt_subscription_model GROUP BY 1, 2) m
              ON {JOIN_KEY}
            WHERE a.house_nm !~ '본청약' AND m.s <> a.tot_suply_hshldco"""
        soft_check(
            "본청약 외 공고의 세대수 불일치",
            "SELECT count(*) " + mismatch_sql,
            "SELECT a.house_nm, a.tot_suply_hshldco, m.s " + mismatch_sql + " LIMIT 3",
            "SELECT count(*) FROM apt_subscription",
        )

    def test_models_with_zero_households(self, soft_check):
        """[약한 규칙] 세대수 0 인 주택형은 세대가중 평균에서 사라지므로 알려준다"""
        soft_check(
            "세대수 0 주택형",
            "SELECT count(*) FROM apt_subscription_model WHERE tot_hshldco = 0",
            "SELECT house_manage_no, house_ty FROM apt_subscription_model WHERE tot_hshldco = 0 LIMIT 3",
            "SELECT count(*) FROM apt_subscription_model",
        )

    def test_invalid_ratio_is_small(self, q):
        """[약한 규칙] 이상값(is_valid=False) 비율이 너무 높으면 정제 기준이나 원본에 문제가 생긴 것"""
        total, invalid = q("SELECT count(*), count(*) FILTER (WHERE NOT is_valid) FROM apt_subscription_model")[0]
        assert invalid / total < 0.05, f"이상값 비율 {invalid / total:.1%} (기준 5% 미만)"


# ══════════════════════════════════════════════
# 8. 원본 계층 10개 테이블 전체
#   ids=: 테스트 결과에 표시될 이름 (apt, urbty ...)
# ══════════════════════════════════════════════
@pytest.mark.parametrize("ds", DATASETS, ids=[d["key"] for d in DATASETS])
class TestAllRawTables:
    def test_tables_not_empty(self, q, ds):
        assert q(f"SELECT count(*) FROM {ds['notice_table']}")[0][0] > 0
        assert q(f"SELECT count(*) FROM {ds['model_table']}")[0][0] > 0

    def test_foreign_key_exists(self, q, ds):
        n = q("""SELECT count(*) FROM information_schema.table_constraints
                 WHERE table_name = %s AND constraint_type = 'FOREIGN KEY'""", (ds["model_table"],))[0][0]
        assert n == 1

    def test_no_orphan_models(self, q, ds):
        n = q(f"""SELECT count(*) FROM {ds['model_table']} m
                  WHERE NOT EXISTS (SELECT 1 FROM {ds['notice_table']} a WHERE {JOIN_KEY})""")[0][0]
        assert n == 0

    def test_every_notice_has_models(self, q, ds):
        n = q(f"""SELECT count(*) FROM {ds['notice_table']} a
                  WHERE NOT EXISTS (SELECT 1 FROM {ds['model_table']} m WHERE {JOIN_KEY})""")[0][0]
        assert n == 0

    @pytest.mark.parametrize("column", ["house_nm", "subscrpt_area_nm", "rcrit_pblanc_de", "tot_suply_hshldco"])
    def test_required_columns_not_null(self, q, ds, column):
        n = q(f"SELECT count(*) FROM {ds['notice_table']} WHERE {column} IS NULL")[0][0]
        assert n == 0, f"{ds['notice_table']}.{column} NULL {n}건"

    def test_area_names_valid(self, q, ds):
        """청약 지역은 시도 이름이거나, 시도 이름을 쉼표/공백으로 나열한 것, 또는 '전국'"""
        areas = {r[0] for r in q(f"SELECT DISTINCT subscrpt_area_nm FROM {ds['notice_table']}")}
        bad = {a for a in areas
               if a != "전국" and not set(a.replace(",", " ").split()) <= SIDO}
        assert bad == set(), f"알 수 없는 지역 표기: {bad}"

    def test_reception_period_order(self, q, ds):
        n = q(f"""SELECT count(*) FROM {ds['notice_table']}
                  WHERE rcept_bgnde > rcept_endde OR rcrit_pblanc_de > rcept_bgnde""")[0][0]
        assert n == 0

    def test_key_matches_raw(self, q, ds):
        n = q(f"""SELECT count(*) FROM {ds['notice_table']}
                  WHERE house_manage_no IS DISTINCT FROM trim(raw->>'HOUSE_MANAGE_NO')""")[0][0]
        assert n == 0

    def test_notice_dates_match_raw(self, q, ds):
        """날짜 형식이 API 마다 달라도('2026-12-03' / '20261203') 같은 날짜로 변환되었는지"""
        n = q(f"""SELECT count(*) FROM {ds['notice_table']}
                  WHERE rcrit_pblanc_de IS DISTINCT FROM
                        to_date(replace(raw->>'RCRIT_PBLANC_DE', '-', ''), 'YYYYMMDD')""")[0][0]
        assert n == 0


def test_house_manage_no_unique_across_apis(q):
    """[강한 규칙] 주택관리번호는 API 5종류 전체에서 겹치지 않아야 한다 → core.notice 로 통합할 수 있는 근거"""
    union = " UNION ALL ".join(f"SELECT house_manage_no FROM {d['notice_table']}" for d in DATASETS)
    dup = q(f"SELECT house_manage_no FROM ({union}) t GROUP BY 1 HAVING count(*) > 1 LIMIT 5")
    assert dup == []
