"""
정규화 계층(core 스키마) 무결성 테스트

normalize.sql 이 원본 계층(public)을 core 로 옮기면서
  ① 데이터를 잃거나 부풀리지 않았는지 (원본 ↔ core 건수·값 일치)
  ② 정규화로 새로 생긴 관계(단지·지역·일정·공급유형)가 올바른지
를 검증한다.

[검사 묶음]
  1. 스키마      : 테이블 12개, 외래키 관계가 설계대로 있는가
  2. 보존성      : 원본 → core 로 옮기며 행이 빠지거나 늘지 않았는가 (가장 중요)
  3. 단지        : 모든 공고가 단지에 속하고, 같은 단지의 공고는 같은 지역인가
  4. 지역        : 시군구가 단지의 시도에 속하는가, 청약 지역이 모든 공고에 있는가
  5. 일정        : 단계 코드가 올바르고, 날짜 순서가 맞는가
  6. 주택형·공급  : 공급유형별 세대수 합계 = 주택형 세대수, 평당가·is_valid 공식
  7. 코드 값     : 공고 단계·규제 정보가 허용된 값만 갖는가

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install pytest "psycopg[binary]" python-dotenv
  - pytest (9.2.0) : 테스트 실행 도구 (conftest.py 참고)
  - psycopg (3.3.9) : PostgreSQL 접속
──────────────────────────────────────────────

실행 (20261203 폴더에서):
    python -m pytest data_pipeline/tests/test_core_integrity.py -v -rw
"""

import pytest

from applyhome_to_db import (
    AREA_RANGE, DATASETS, PRICE_PER_PYEONG_RANGE, PUBLIC_PRICE_PER_PYEONG_MAX, PYEONG_M2,
)

CORE_TABLES = {
    "notice_type", "sido", "sido_alias", "sigungu", "company", "complex", "notice",
    "notice_area", "schedule_stage", "notice_schedule", "supply_type", "housing_model", "model_supply",
}

# (자식 테이블, 부모 테이블): 외래키로 연결되어 있어야 하는 관계
FK_RELATIONS = [
    ("sido_alias", "sido"), ("sigungu", "sido"),
    ("complex", "sido"), ("complex", "sigungu"), ("complex", "company"),
    ("notice", "complex"), ("notice", "notice_type"),
    ("notice_area", "notice"), ("notice_area", "sido"),
    ("notice_schedule", "notice"), ("notice_schedule", "schedule_stage"),
    ("housing_model", "notice"),
    ("model_supply", "housing_model"), ("model_supply", "supply_type"),
]

# 공고·주택형 연결 조건 (별칭 n = 공고, h = 주택형)
NH = "h.house_manage_no = n.house_manage_no AND h.pblanc_no = n.pblanc_no"


# ══════════════════════════════════════════════
# 1. 스키마
# ══════════════════════════════════════════════
class TestCoreSchema:
    def test_core_tables_exist(self, q):
        tables = {r[0] for r in q("""SELECT table_name FROM information_schema.tables
                                     WHERE table_schema = 'core' AND table_type = 'BASE TABLE'""")}
        assert CORE_TABLES <= tables, f"없는 테이블: {CORE_TABLES - tables}"

    @pytest.mark.parametrize("child, parent", FK_RELATIONS, ids=[f"{c}->{p}" for c, p in FK_RELATIONS])
    def test_foreign_keys(self, q, child, parent):
        # pg_constraint: PostgreSQL 이 제약조건을 저장하는 시스템 테이블. contype 'f' = 외래키
        #   conrelid = 제약이 걸린(자식) 테이블, confrelid = 참조되는(부모) 테이블
        #   'core.notice'::regclass : 테이블 이름을 내부 번호(OID)로 바꾸는 형변환
        n = q("""SELECT count(*) FROM pg_constraint
                 WHERE contype = 'f' AND conrelid = %s::regclass AND confrelid = %s::regclass""",
              (f"core.{child}", f"core.{parent}"))[0][0]
        assert n >= 1, f"core.{child} → core.{parent} 외래키 없음"

    @pytest.mark.parametrize("table", sorted(CORE_TABLES))
    def test_not_empty(self, q, table):
        assert q(f"SELECT count(*) FROM core.{table}")[0][0] > 0


# ══════════════════════════════════════════════
# 2. 보존성: 원본 ↔ core 건수 일치
# ══════════════════════════════════════════════
class TestPreservation:
    def test_notice_count_equals_raw(self, q):
        """원본 공고 5개 테이블의 합 = core.notice (공고가 빠지거나 중복되지 않음)"""
        raw = sum(q(f"SELECT count(*) FROM {d['notice_table']}")[0][0] for d in DATASETS)
        core = q("SELECT count(*) FROM core.notice")[0][0]
        assert core == raw

    def test_model_count_equals_raw(self, q):
        raw = sum(q(f"SELECT count(*) FROM {d['model_table']}")[0][0] for d in DATASETS)
        core = q("SELECT count(*) FROM core.housing_model")[0][0]
        assert core == raw

    @pytest.mark.parametrize("type_cd, ds", [
        ("APT", DATASETS[0]), ("URBTY", DATASETS[1]), ("REMNDR", DATASETS[2]),
        ("PBLPVT", DATASETS[3]), ("OPT", DATASETS[4]),
    ], ids=["APT", "URBTY", "REMNDR", "PBLPVT", "OPT"])
    def test_count_per_type(self, q, type_cd, ds):
        """종류별로도 맞아야 한다 (한 종류가 빠지고 다른 종류가 늘어 합계만 맞는 경우를 잡음)"""
        raw = q(f"SELECT count(*) FROM {ds['notice_table']}")[0][0]
        core = q("SELECT count(*) FROM core.notice WHERE type_cd = %s", (type_cd,))[0][0]
        assert core == raw

    def test_households_preserved(self, q):
        """원본 공고 총공급세대 합계 = core 공고 총공급세대 합계"""
        raw = sum(q(f"SELECT coalesce(sum(tot_suply_hshldco), 0) FROM {d['notice_table']}")[0][0]
                  for d in DATASETS)
        core = q("SELECT sum(tot_suply_hshldco) FROM core.notice")[0][0]
        assert core == raw

    def test_apt_is_valid_matches_raw(self, q):
        """APT 주택형의 is_valid: 파이썬(원본 계층)과 SQL(core) 판정이 같아야 한다"""
        n = q("""SELECT count(*) FROM core.housing_model h
                 JOIN public.apt_subscription_model a USING (house_manage_no, pblanc_no, model_no)
                 WHERE h.is_valid <> a.is_valid""")[0][0]
        assert n == 0


# ══════════════════════════════════════════════
# 3. 단지
# ══════════════════════════════════════════════
class TestComplex:
    def test_every_complex_has_notice(self, q):
        """공고가 하나도 없는 단지는 만들어지면 안 된다"""
        n = q("""SELECT count(*) FROM core.complex c
                 WHERE NOT EXISTS (SELECT 1 FROM core.notice n WHERE n.complex_id = c.complex_id)""")[0][0]
        assert n == 0

    def test_complex_key_is_reproducible(self, q):
        """공고 이름·위치로 단지 키를 다시 계산하면, 공고가 실제로 연결된 단지의 키와 같아야 한다"""
        n = q("""SELECT count(*) FROM core.notice n
                 JOIN core.complex c USING (complex_id)
                 JOIN core.notice_location l USING (house_manage_no, pblanc_no)
                 WHERE c.complex_key <> coalesce(l.sido_cd, '000') || ':' || core.norm_complex_name(n.house_nm)""")[0][0]
        assert n == 0

    def test_complex_has_name(self, q):
        assert q("SELECT count(*) FROM core.complex WHERE btrim(complex_nm) = ''")[0][0] == 0

    def test_stage_words_removed_from_complex_name(self, q):
        """단지 이름에는 '본청약', '추가모집' 같은 공고 단계 표기가 남아 있으면 안 된다"""
        bad = q("""SELECT complex_nm FROM core.complex
                   WHERE complex_nm ~ '\\((본청약|사전청약)\\)|추가모집$|추가입주자\\s*모집$' LIMIT 5""")
        assert bad == []

    def test_complex_location_known(self, soft_check):
        """[약한 규칙] 주소가 불완전하면 단지 시도를 알 수 없다"""
        soft_check(
            "시도를 알 수 없는 단지",
            "SELECT count(*) FROM core.complex WHERE sido_cd IS NULL",
            "SELECT complex_nm, address FROM core.complex WHERE sido_cd IS NULL LIMIT 3",
            "SELECT count(*) FROM core.complex",
        )

    def test_sigungu_missing_ratio(self, q):
        """[약한 규칙] 주소에 시군구가 없으면 시군구 분석에서 빠진다 → 그런 단지 비율 2% 미만"""
        total, missing = q("""SELECT count(*), count(*) FILTER (WHERE sigungu_id IS NULL)
                              FROM core.complex WHERE sido_cd IS NOT NULL""")[0]
        assert missing / total < 0.02, f"시군구 미상 {missing}/{total}"


# ══════════════════════════════════════════════
# 4. 지역
# ══════════════════════════════════════════════
class TestRegion:
    def test_sigungu_belongs_to_complex_sido(self, q):
        """단지의 시군구는 그 단지의 시도 안에 있어야 한다 (예: '부산 서구' 를 인천 단지에 연결하면 안 됨)"""
        n = q("""SELECT count(*) FROM core.complex c JOIN core.sigungu s USING (sigungu_id)
                 WHERE s.sido_cd <> c.sido_cd""")[0][0]
        assert n == 0

    def test_sigungu_name_format(self, q):
        bad = q("SELECT sigungu_nm FROM core.sigungu WHERE sigungu_nm !~ '(시|군|구)$' LIMIT 5")
        assert bad == []

    def test_every_notice_has_area(self, q):
        """모든 공고는 청약 가능 지역이 1개 이상 있어야 한다"""
        n = q("""SELECT count(*) FROM core.notice n
                 WHERE NOT EXISTS (SELECT 1 FROM core.notice_area a
                                   WHERE a.house_manage_no = n.house_manage_no AND a.pblanc_no = n.pblanc_no)""")[0][0]
        assert n == 0

    def test_multi_area_notices_expanded(self, q):
        """'경기,서울,인천' 처럼 여러 지역이 적힌 공고는 지역 수만큼 행이 있어야 한다"""
        bad = q("""SELECT r.house_nm, r.subscrpt_area_nm, count(a.sido_cd)
                   FROM core.raw_notice r
                   JOIN core.notice_area a USING (house_manage_no, pblanc_no)
                   WHERE r.subscrpt_area_nm <> '전국'
                   GROUP BY r.house_manage_no, r.pblanc_no, r.house_nm, r.subscrpt_area_nm
                   HAVING count(a.sido_cd) <> array_length(regexp_split_to_array(r.subscrpt_area_nm, '[,\\s]+'), 1)
                   LIMIT 5""")
        assert bad == []

    def test_nationwide_notice_has_all_sido(self, q):
        bad = q("""SELECT r.house_nm FROM core.raw_notice r
                   JOIN core.notice_area a USING (house_manage_no, pblanc_no)
                   WHERE r.subscrpt_area_nm = '전국'
                   GROUP BY r.house_manage_no, r.pblanc_no, r.house_nm HAVING count(*) <> 17""")
        assert bad == []


# ══════════════════════════════════════════════
# 5. 일정
# ══════════════════════════════════════════════
class TestSchedule:
    def test_begin_before_end(self, q):
        assert q("SELECT count(*) FROM core.notice_schedule WHERE begin_de > end_de")[0][0] == 0

    def test_every_notice_has_reception(self, q):
        """모든 공고에는 '청약 접수(RCEPT)' 일정이 있어야 한다"""
        n = q("""SELECT count(*) FROM core.notice n
                 WHERE NOT EXISTS (SELECT 1 FROM core.notice_schedule s
                                   WHERE s.house_manage_no = n.house_manage_no AND s.pblanc_no = n.pblanc_no
                                     AND s.stage_cd = 'RCEPT')""")[0][0]
        assert n == 0

    def test_reception_matches_raw(self, q):
        """일정 테이블의 접수 시작일 = 원본 공고 테이블의 접수 시작일"""
        n = q("""SELECT count(*) FROM core.notice_schedule s
                 JOIN core.raw_notice r USING (house_manage_no, pblanc_no)
                 JOIN (SELECT house_manage_no, pblanc_no, rcept_bgnde FROM public.apt_subscription
                       UNION ALL SELECT house_manage_no, pblanc_no, rcept_bgnde FROM public.remndr_subscription
                       UNION ALL SELECT house_manage_no, pblanc_no, rcept_bgnde FROM public.urbty_ofctl_subscription
                       UNION ALL SELECT house_manage_no, pblanc_no, rcept_bgnde FROM public.pbl_pvt_rent_subscription
                       UNION ALL SELECT house_manage_no, pblanc_no, rcept_bgnde FROM public.opt_subscription) p
                   USING (house_manage_no, pblanc_no)
                 WHERE s.stage_cd = 'RCEPT' AND s.begin_de IS DISTINCT FROM p.rcept_bgnde""")[0][0]
        assert n == 0

    def test_notice_before_reception(self, q):
        """[강한 규칙] 모집공고일 ≤ 청약 접수 시작일"""
        n = q("""SELECT count(*) FROM core.notice n
                 JOIN core.notice_schedule s USING (house_manage_no, pblanc_no)
                 WHERE s.stage_cd = 'RCEPT' AND n.rcrit_pblanc_de > s.begin_de""")[0][0]
        assert n == 0

    def test_winner_after_reception(self, soft_check):
        """[약한 규칙] 당첨자 발표 ≥ 청약 접수 종료 (원본 입력 오류 1건 알려져 있음)"""
        base = """FROM core.notice_schedule r JOIN core.notice_schedule w USING (house_manage_no, pblanc_no)
                  WHERE r.stage_cd = 'RCEPT' AND w.stage_cd = 'WINNER' AND w.begin_de < r.end_de"""
        soft_check(
            "당첨자 발표가 접수 종료보다 빠름",
            "SELECT count(*) " + base,
            "SELECT house_manage_no, r.end_de::text, w.begin_de::text " + base + " LIMIT 3",
            "SELECT count(*) FROM core.notice",
        )


# ══════════════════════════════════════════════
# 6. 주택형·공급유형
# ══════════════════════════════════════════════
class TestModelAndSupply:
    def test_supply_sum_equals_model_households(self, q):
        """[핵심] 공급유형별 세대수를 다 더하면 주택형 세대수와 같아야 한다 (세로로 펼치며 빠진 것 없음)"""
        bad = q("""SELECT h.house_manage_no, h.model_no, h.tot_hshldco, coalesce(s.total, 0)
                   FROM core.housing_model h
                   LEFT JOIN (SELECT house_manage_no, pblanc_no, model_no, sum(hshldco) AS total
                              FROM core.model_supply GROUP BY 1, 2, 3) s
                     USING (house_manage_no, pblanc_no, model_no)
                   WHERE h.tot_hshldco <> coalesce(s.total, 0)
                   LIMIT 5""")
        assert bad == []

    def test_model_households_not_exceed_notice(self, q):
        """[강한 규칙] 공고의 주택형 세대수 합계 ≤ 공고 총공급세대 (5종류 모두)"""
        bad = q(f"""SELECT n.house_nm, n.tot_suply_hshldco, sum(h.tot_hshldco)
                    FROM core.notice n JOIN core.housing_model h ON {NH}
                    GROUP BY n.house_manage_no, n.pblanc_no, n.house_nm, n.tot_suply_hshldco
                    HAVING sum(h.tot_hshldco) > n.tot_suply_hshldco LIMIT 5""")
        assert bad == []

    def test_price_kind_by_type(self, q):
        """공공지원 민간임대의 금액은 임대보증금, 나머지는 분양가"""
        bad = q(f"""SELECT n.type_cd, h.price_kind, count(*)
                    FROM core.housing_model h JOIN core.notice n ON {NH}
                    WHERE (n.type_cd = 'PBLPVT') <> (h.price_kind = '임대보증금')
                    GROUP BY 1, 2""")
        assert bad == []

    def test_pyeong_and_price_formula(self, q):
        n = q("""SELECT count(*) FROM core.housing_model
                 WHERE abs(suply_pyeong - suply_ar / %s) > 0.01
                    OR (price_kind = '분양가' AND price_per_pyeong IS NOT NULL
                        AND abs(price_per_pyeong - price_amount / suply_pyeong) > 0.1)""", (PYEONG_M2,))[0][0]
        assert n == 0

    def test_is_valid_rule(self, q):
        """is_valid = 분양가 + 정상 면적 + 정상 평당가 + 국민주택 상한 이하"""
        n = q(f"""SELECT count(*) FROM core.housing_model h JOIN core.notice n ON {NH}
                  WHERE h.is_valid IS DISTINCT FROM coalesce(
                        h.price_kind = '분양가'
                    AND h.suply_ar BETWEEN %(a0)s AND %(a1)s
                    AND h.price_per_pyeong BETWEEN %(p0)s AND %(p1)s
                    AND NOT (coalesce(n.house_dtl_secd_nm, '') = '국민' AND h.price_per_pyeong > %(pub)s),
                    FALSE)""",
              {"a0": AREA_RANGE[0], "a1": AREA_RANGE[1], "p0": PRICE_PER_PYEONG_RANGE[0],
               "p1": PRICE_PER_PYEONG_RANGE[1], "pub": PUBLIC_PRICE_PER_PYEONG_MAX})[0][0]
        assert n == 0

    def test_apt_special_supply_matches_raw(self, q):
        """APT 특별공급 세대수(원본 합계) = 특별공급 유형들의 합 (미분류 포함)"""
        n = q("""SELECT count(*) FROM public.apt_subscription_model a
                 LEFT JOIN (SELECT ms.house_manage_no, ms.pblanc_no, ms.model_no, sum(ms.hshldco) AS sp
                            FROM core.model_supply ms JOIN core.supply_type t USING (supply_type_cd)
                            WHERE t.category = '특별' GROUP BY 1, 2, 3) s
                   USING (house_manage_no, pblanc_no, model_no)
                 WHERE a.spsply_hshldco <> coalesce(s.sp, 0)""")[0][0]
        assert n == 0

    def test_unclassified_special_supply_ratio(self, q):
        """[약한 규칙] APT 특별공급 중 유형을 알 수 없는(원본 유형별 합계 ≠ 특별공급 합계) 주택형 비율 5% 미만"""
        total, uncls = q("""SELECT count(*),
                                   count(*) FILTER (WHERE EXISTS (
                                       SELECT 1 FROM core.model_supply ms
                                       WHERE ms.house_manage_no = h.house_manage_no AND ms.pblanc_no = h.pblanc_no
                                         AND ms.model_no = h.model_no AND ms.supply_type_cd = 'UNCLS_SPSPLY'))
                            FROM core.housing_model h JOIN core.notice n USING (house_manage_no, pblanc_no)
                            WHERE n.type_cd = 'APT'""")[0]
        assert uncls / total < 0.05, f"유형 미분류 {uncls}/{total}"


# ══════════════════════════════════════════════
# 7. 코드 값
# ══════════════════════════════════════════════
class TestCodes:
    def test_all_notice_types_used(self, q):
        unused = q("""SELECT type_cd FROM core.notice_type t
                      WHERE NOT EXISTS (SELECT 1 FROM core.notice n WHERE n.type_cd = t.type_cd)""")
        assert unused == []

    def test_stage_consistent_with_type(self, q):
        """무순위·재공급은 REMNDR, 임의공급은 OPT 에서만 나와야 한다"""
        bad = q("""SELECT type_cd, notice_stage, count(*) FROM core.notice
                   WHERE (notice_stage IN ('무순위', '재공급')) <> (type_cd = 'REMNDR')
                      OR (notice_stage = '임의공급') <> (type_cd = 'OPT')
                   GROUP BY 1, 2""")
        assert bad == []

    def test_regulation_flags_only_for_apt(self, q):
        """규제 정보(분양가상한제 등)는 APT API 에만 있다 → 다른 종류는 NULL(모름) 이어야 한다
        (FALSE 로 채우면 '규제 없음' 으로 잘못 읽힌다)"""
        n = q("""SELECT count(*) FROM core.notice
                 WHERE type_cd <> 'APT' AND (parcprc_uls_at IS NOT NULL OR speclt_rdn_earth_at IS NOT NULL)""")[0][0]
        assert n == 0

    def test_apt_regulation_flags_filled(self, q):
        n = q("SELECT count(*) FROM core.notice WHERE type_cd = 'APT' AND parcprc_uls_at IS NULL")[0][0]
        assert n == 0

    def test_company_keys_unique_after_normalization(self, q):
        """정규화 키가 같은 업체가 두 행으로 나뉘어 있으면 안 된다"""
        dup = q("""SELECT core.norm_company(company_nm) FROM core.company
                   GROUP BY 1 HAVING count(*) > 1 LIMIT 5""")
        assert dup == []
