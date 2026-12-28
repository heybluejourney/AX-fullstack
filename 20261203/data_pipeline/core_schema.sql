-- ============================================================
-- [정규화 계층] core 스키마
--
-- 원본 계층(public)의 API별 테이블 10개를 "업무 개념" 단위로 다시 나눈다.
--
--   sido ─< sigungu            지역 (시도 → 시군구)
--   sido ─< sido_alias         주소에 적힌 시도 표기("강원도", "충남" ...) → 시도코드
--   company                    업체 (시공사·시행사, 표기 통일)
--   complex                    단지 = 분양 사업 1개 (사전청약·본청약·잔여세대 공고를 묶는 단위)
--   notice_type                공고 종류 5개 (API 종류)
--   notice                     공고 (5종류를 한 테이블로 통합)
--   notice_area                공고 ↔ 청약 가능 지역 (N:M, "경기,서울,인천" 같은 공고 때문)
--   schedule_stage / notice_schedule   청약 일정 (특별공급, 1순위, 2순위, 발표, 계약 ...)
--   housing_model              주택형 (5종류 통합, 분양가·면적)
--   supply_type / model_supply 공급유형별 세대수 (일반, 신혼부부, 생애최초 ...)
--
-- [왜 매번 지우고 다시 만드나?]
--   core 는 원본(public)에서 SQL 로 "계산해 낸" 파생 계층이다. 원본만 있으면 언제든 똑같이 다시 만들 수 있으므로
--   DROP SCHEMA ... CASCADE 로 통째로 지우고 새로 만든다. → 설계를 바꿔도 예전 구조가 남지 않는다.
--   (이 파일과 normalize.sql 은 하나의 트랜잭션 안에서 실행되므로, 중간에 실패하면 이전 core 가 그대로 남는다)
-- ============================================================

DROP SCHEMA IF EXISTS core CASCADE;
CREATE SCHEMA core;


-- ────────────────────────────────────────────
-- 정제용 함수
--   CREATE FUNCTION: 자주 쓰는 계산을 이름 붙여 저장 → SQL 안에서 core.to_date_any(...) 처럼 호출
--   IMMUTABLE: 같은 입력이면 항상 같은 결과 (DB 가 결과를 재사용할 수 있음)
--   $$ ... $$ : 함수 본문을 감싸는 따옴표 (본문 안에 작은따옴표가 있어도 됨)
-- ────────────────────────────────────────────

-- 'YYYY-MM-DD' 또는 'YYYYMMDD' → DATE. 형식이 틀리거나 없는 날짜(2월 30일 등)면 NULL
CREATE FUNCTION core.to_date_any(t TEXT) RETURNS DATE
LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
    IF t IS NULL OR btrim(t) !~ '^\d{4}-?\d{2}-?\d{2}$' THEN
        RETURN NULL;
    END IF;
    RETURN to_date(replace(btrim(t), '-', ''), 'YYYYMMDD');
EXCEPTION WHEN others THEN   -- 변환 중 에러가 나면 (존재하지 않는 날짜) NULL 로
    RETURN NULL;
END $$;

-- '1,234' → 1234, 숫자가 아니면 NULL (JSON 원본에서 세대수를 꺼낼 때 사용)
CREATE FUNCTION core.to_int_any(t TEXT) RETURNS INT
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN replace(btrim(t), ',', '') ~ '^-?\d+$' THEN replace(btrim(t), ',', '')::int END
$$;

-- 'Y' → TRUE, 'N' → FALSE, 그 외 → NULL (모름)
CREATE FUNCTION core.yn(t TEXT) RETURNS BOOLEAN
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE upper(btrim(t)) WHEN 'Y' THEN TRUE WHEN 'N' THEN FALSE END
$$;

-- 공고 이름에서 "공고 단계" 표기를 지워 단지 이름만 남긴다 (화면 표시용)
--   예) '의왕월암 A-3블록 신혼희망타운(공공분양)(본청약)'      → '의왕월암 A-3블록 신혼희망타운(공공분양)'
--       '수원당수지구 A-4블록 신혼희망타운(공공분양) 추가모집'  → '수원당수지구 A-4블록 신혼희망타운(공공분양)'
--       '더샵 분당하이스트(2차)'                              → '더샵 분당하이스트'
--   translate(문자열, 'ab', 'xy'): a→x, b→y 로 글자 단위 치환 (전각 공백·괄호를 일반 문자로)
CREATE FUNCTION core.strip_stage(name TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT btrim(regexp_replace(regexp_replace(regexp_replace(
        translate(name, '　（）', ' ()'),
        -- ① 괄호 안에 단계 단어가 있으면 괄호째 삭제
        '\((?:[^()]*(?:본청약|사전청약|추가|잔여|재공급|무순위|취소|임의공급|후속|선착순|계약|입주자|분양전환)[^()]*)\)', '', 'g'),
        -- ② 회차 표기 (2차), (14차) 삭제
        '\(\d+차\)', '', 'g'),
        -- ③ 이름 끝에 붙은 단계 표현 삭제
        '\s*(?:추가\s*입주자\s*모집|추가모집|잔여세대.*|무순위.*|임의공급.*|조합원\s*취소분.*|계약취소.*|불법행위.*|재공급.*)$', ''))
$$;

-- 단지 비교용 키: 단계 표기 삭제 + 소문자 + 공백·하이픈·가운뎃점·쉼표 삭제
--   'B-1블록' 과 'B1블록', '광주 탄벌' 과 '광주탄벌' 을 같은 것으로 본다
CREATE FUNCTION core.norm_complex_name(name TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT lower(regexp_replace(core.strip_stage(name), '[\s\-·,]', '', 'g'))
$$;

-- 업체 비교용 키: '(주)', '㈜', '주식회사', 공백 등을 지워서 같은 회사의 여러 표기를 하나로
--   NULLIF(x, ''): 다 지우고 빈 문자열만 남으면 NULL
CREATE FUNCTION core.norm_company(name TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT NULLIF(regexp_replace(translate(name, '　（）', ' ()'),
                  '\(주\)|㈜|주식회사|\(유\)|유한회사|\(재\)|재단법인|\s', '', 'g'), '')
$$;


-- ────────────────────────────────────────────
-- 코드(기준) 테이블
-- ────────────────────────────────────────────
CREATE TABLE core.notice_type (
    type_cd       VARCHAR(10) PRIMARY KEY,   -- APT / URBTY / REMNDR / PBLPVT / OPT
    type_nm       VARCHAR(30) NOT NULL,
    source_table  VARCHAR(50) NOT NULL       -- 원본 계층의 어느 테이블에서 왔는지
);

CREATE TABLE core.sido (
    sido_cd  CHAR(3)     PRIMARY KEY,         -- 청약홈 공급지역코드 (서울 100, 제주 690 ...)
    sido_nm  VARCHAR(10) NOT NULL UNIQUE      -- 짧은 이름 (서울, 제주 ...)
);

CREATE TABLE core.sido_alias (
    alias    VARCHAR(30) PRIMARY KEY,         -- 주소·지역명에 실제로 적힌 표기
    sido_cd  CHAR(3)     NOT NULL REFERENCES core.sido
);

CREATE TABLE core.schedule_stage (
    stage_cd    VARCHAR(20) PRIMARY KEY,
    stage_nm    VARCHAR(30) NOT NULL,
    sort_order  SMALLINT    NOT NULL UNIQUE   -- 일정 표시 순서
);

CREATE TABLE core.supply_type (
    supply_type_cd  VARCHAR(20) PRIMARY KEY,
    supply_type_nm  VARCHAR(30) NOT NULL,
    category        VARCHAR(4)  NOT NULL CHECK (category IN ('일반', '특별'))
    -- CHECK (조건): 조건을 어기는 값은 DB 가 저장을 거부한다
);


-- ────────────────────────────────────────────
-- 지역·업체·단지
-- ────────────────────────────────────────────
CREATE TABLE core.sigungu (
    sigungu_id  SERIAL      PRIMARY KEY,      -- SERIAL: 1, 2, 3 ... 자동으로 증가하는 번호
    sido_cd     CHAR(3)     NOT NULL REFERENCES core.sido,
    sigungu_nm  VARCHAR(20) NOT NULL,
    UNIQUE (sido_cd, sigungu_nm)              -- 같은 시도 안에서 시군구 이름은 하나 (예: 부산 서구 ≠ 인천 서구)
);

CREATE TABLE core.company (
    company_id   SERIAL PRIMARY KEY,
    company_key  TEXT   NOT NULL UNIQUE,      -- core.norm_company() 결과 (비교용)
    company_nm   TEXT   NOT NULL              -- 화면 표시용 (가장 많이 쓰인 원래 표기)
);

CREATE TABLE core.complex (
    complex_id       SERIAL  PRIMARY KEY,
    complex_key      TEXT    NOT NULL UNIQUE, -- '시도코드:정규화이름' (같은 키 = 같은 단지)
    complex_nm       TEXT    NOT NULL,
    sido_cd          CHAR(3) REFERENCES core.sido,         -- 단지 위치 (주소 기준)
    sigungu_id       INT     REFERENCES core.sigungu,
    address          TEXT,
    builder_id       INT     REFERENCES core.company,      -- 시공사 (APT 공고에만 있음)
    developer_id     INT     REFERENCES core.company,      -- 시행사(사업주체)
    mvn_prearnge_ym  VARCHAR(6)
);


-- ────────────────────────────────────────────
-- 공고 (5종류 통합)
-- ────────────────────────────────────────────
CREATE TABLE core.notice (
    house_manage_no      VARCHAR(20) NOT NULL,
    pblanc_no            VARCHAR(20) NOT NULL,
    type_cd              VARCHAR(10) NOT NULL REFERENCES core.notice_type,
    complex_id           INT         NOT NULL REFERENCES core.complex,
    notice_stage         VARCHAR(10) NOT NULL
        CHECK (notice_stage IN ('사전청약', '본청약', '일반', '추가모집', '무순위', '재공급', '임의공급')),
    house_nm             TEXT        NOT NULL,
    house_secd_nm        VARCHAR(50),
    house_dtl_secd_nm    VARCHAR(50),
    rent_secd_nm         VARCHAR(50),
    -- 규제 정보 (APT 공고에만 있음, 나머지는 NULL = 모름)
    parcprc_uls_at       BOOLEAN,   -- 분양가상한제 적용
    speclt_rdn_earth_at  BOOLEAN,   -- 투기과열지구
    mdat_trget_area_at   BOOLEAN,   -- 조정대상지역
    public_house_earth_at BOOLEAN,  -- 공공주택지구
    lrscl_bldlnd_at      BOOLEAN,   -- 대규모 택지개발지구
    rcrit_pblanc_de      DATE        NOT NULL,
    przwner_presnatn_de  DATE,
    tot_suply_hshldco    INT         CHECK (tot_suply_hshldco >= 0),
    pblanc_url           TEXT,
    PRIMARY KEY (house_manage_no, pblanc_no)
);
CREATE INDEX ON core.notice (complex_id);
CREATE INDEX ON core.notice (rcrit_pblanc_de);

CREATE TABLE core.notice_area (
    house_manage_no  VARCHAR(20) NOT NULL,
    pblanc_no        VARCHAR(20) NOT NULL,
    sido_cd          CHAR(3)     NOT NULL REFERENCES core.sido,
    PRIMARY KEY (house_manage_no, pblanc_no, sido_cd),
    FOREIGN KEY (house_manage_no, pblanc_no) REFERENCES core.notice ON DELETE CASCADE
);

CREATE TABLE core.notice_schedule (
    house_manage_no  VARCHAR(20) NOT NULL,
    pblanc_no        VARCHAR(20) NOT NULL,
    stage_cd         VARCHAR(20) NOT NULL REFERENCES core.schedule_stage,
    begin_de         DATE        NOT NULL,
    end_de           DATE        NOT NULL,
    PRIMARY KEY (house_manage_no, pblanc_no, stage_cd),
    FOREIGN KEY (house_manage_no, pblanc_no) REFERENCES core.notice ON DELETE CASCADE
);


-- ────────────────────────────────────────────
-- 주택형 (5종류 통합) + 공급유형별 세대수
-- ────────────────────────────────────────────
CREATE TABLE core.housing_model (
    house_manage_no        VARCHAR(20)   NOT NULL,
    pblanc_no              VARCHAR(20)   NOT NULL,
    model_no               VARCHAR(10)   NOT NULL,
    house_ty               VARCHAR(30),             -- 주택형/타입 (APT: 084.9900A, 오피스텔: 84OA)
    excl_ar                NUMERIC(10,2),           -- 전용면적
    suply_ar               NUMERIC(10,2),           -- 공급면적 (API 에 없으면 NULL)
    suply_pyeong           NUMERIC(10,2),
    price_kind             VARCHAR(6)    CHECK (price_kind IN ('분양가', '임대보증금')),
    price_amount           INT           CHECK (price_amount > 0),   -- 만원 (0 은 미입력이라 NULL 로 저장)
    price_per_pyeong       NUMERIC(12,1),
    subscrpt_reqst_amount  INT,                     -- 청약신청금
    tot_hshldco            INT           NOT NULL CHECK (tot_hshldco >= 0),
    is_valid               BOOLEAN       NOT NULL,  -- 평당 분양가 분석에 써도 되는지
    PRIMARY KEY (house_manage_no, pblanc_no, model_no),
    FOREIGN KEY (house_manage_no, pblanc_no) REFERENCES core.notice ON DELETE CASCADE
);

CREATE TABLE core.model_supply (
    house_manage_no  VARCHAR(20) NOT NULL,
    pblanc_no        VARCHAR(20) NOT NULL,
    model_no         VARCHAR(10) NOT NULL,
    supply_type_cd   VARCHAR(20) NOT NULL REFERENCES core.supply_type,
    hshldco          INT         NOT NULL CHECK (hshldco > 0),   -- 0 세대는 행을 만들지 않는다
    PRIMARY KEY (house_manage_no, pblanc_no, model_no, supply_type_cd),
    FOREIGN KEY (house_manage_no, pblanc_no, model_no) REFERENCES core.housing_model ON DELETE CASCADE
);


-- ────────────────────────────────────────────
-- 원본 5종류를 같은 모양으로 합쳐 보는 뷰 (normalize.sql 에서 사용)
--   VIEW: 저장된 SELECT 문. 테이블처럼 조회할 수 있지만 데이터를 따로 저장하지 않는다
--   UNION ALL: 여러 SELECT 결과를 위아래로 이어 붙임 (컬럼 수·순서가 같아야 함)
-- ────────────────────────────────────────────
CREATE VIEW core.raw_notice AS
SELECT 'APT' AS type_cd, house_manage_no, pblanc_no, house_nm, house_secd_nm, house_dtl_secd_nm, rent_secd_nm,
       subscrpt_area_nm, hssply_adres, tot_suply_hshldco, rcrit_pblanc_de, przwner_presnatn_de,
       mvn_prearnge_ym, pblanc_url, cnstrct_entrps_nm AS builder_nm, raw->>'BSNS_MBY_NM' AS developer_nm, raw
FROM public.apt_subscription
UNION ALL
SELECT 'URBTY', house_manage_no, pblanc_no, house_nm, house_secd_nm, house_dtl_secd_nm, NULL,
       subscrpt_area_nm, hssply_adres, tot_suply_hshldco, rcrit_pblanc_de, przwner_presnatn_de,
       mvn_prearnge_ym, pblanc_url, NULL, bsns_mby_nm, raw
FROM public.urbty_ofctl_subscription
UNION ALL
SELECT 'REMNDR', house_manage_no, pblanc_no, house_nm, house_secd_nm, house_dtl_secd_nm, NULL,
       subscrpt_area_nm, hssply_adres, tot_suply_hshldco, rcrit_pblanc_de, przwner_presnatn_de,
       mvn_prearnge_ym, pblanc_url, NULL, bsns_mby_nm, raw
FROM public.remndr_subscription
UNION ALL
SELECT 'PBLPVT', house_manage_no, pblanc_no, house_nm, house_secd_nm, house_dtl_secd_nm, NULL,
       subscrpt_area_nm, hssply_adres, tot_suply_hshldco, rcrit_pblanc_de, przwner_presnatn_de,
       mvn_prearnge_ym, pblanc_url, NULL, bsns_mby_nm, raw
FROM public.pbl_pvt_rent_subscription
UNION ALL
SELECT 'OPT', house_manage_no, pblanc_no, house_nm, house_secd_nm, house_dtl_secd_nm, NULL,
       subscrpt_area_nm, hssply_adres, tot_suply_hshldco, rcrit_pblanc_de, przwner_presnatn_de,
       mvn_prearnge_ym, pblanc_url, NULL, bsns_mby_nm, raw
FROM public.opt_subscription;

CREATE VIEW core.raw_model AS
SELECT 'APT' AS type_cd, house_manage_no, pblanc_no, model_no, house_ty, excl_ar, suply_ar,
       '분양가'::text AS price_kind, lttot_top_amount AS price_amount, NULL::int AS subscrpt_reqst_amount,
       tot_hshldco, raw
FROM public.apt_subscription_model
UNION ALL
SELECT 'REMNDR', house_manage_no, pblanc_no, model_no, house_ty, excl_ar, suply_ar,
       '분양가', lttot_top_amount, NULL, tot_hshldco, raw
FROM public.remndr_subscription_model
UNION ALL
SELECT 'OPT', house_manage_no, pblanc_no, model_no, house_ty, excl_ar, NULL,
       '분양가', NULLIF(lttot_top_amount, 0), NULL, coalesce(suply_hshldco, 0), raw
FROM public.opt_subscription_model
UNION ALL
SELECT 'URBTY', house_manage_no, pblanc_no, model_no, tp, excl_ar, NULL,
       '분양가', NULLIF(suply_amount, 0), subscrpt_reqst_amount, coalesce(suply_hshldco, 0), raw
FROM public.urbty_ofctl_subscription_model
UNION ALL
SELECT 'PBLPVT', house_manage_no, pblanc_no, model_no, tp, excl_ar, suply_ar,
       '임대보증금', NULLIF(suply_amount, 0), subscrpt_reqst_amount, coalesce(suply_hshldco, 0), raw
FROM public.pbl_pvt_rent_subscription_model;

-- 공고의 단지 위치(시도·시군구)를 주소에서 뽑아내는 뷰
--   주소 첫 단어(시도 표기)를 sido_alias 로 코드로 바꾸고, 못 찾으면 청약 공급지역 코드를 쓴다.
--   둘째 단어가 '시/군/구' 로 끝나면 시군구로 본다. 세종은 시군구가 없어서 '세종시' 로 둔다.
CREATE VIEW core.notice_location AS
WITH addr AS (
    SELECT type_cd, house_manage_no, pblanc_no, subscrpt_area_nm,
           regexp_replace(btrim(translate(hssply_adres, '　', ' ')), '\s+', ' ', 'g') AS address
    FROM core.raw_notice
)
SELECT a.house_manage_no, a.pblanc_no, a.address,
       coalesce(al.sido_cd, s.sido_cd) AS sido_cd,
       CASE
           WHEN coalesce(al.sido_cd, s.sido_cd) = '338' THEN '세종시'
           WHEN al.sido_cd IS NOT NULL AND split_part(a.address, ' ', 2) ~ '(시|군|구)$'
               THEN split_part(a.address, ' ', 2)
       END AS sigungu_nm
FROM addr a
LEFT JOIN core.sido_alias al ON al.alias = split_part(a.address, ' ', 1)
LEFT JOIN core.sido s        ON s.sido_nm = a.subscrpt_area_nm;
-- LEFT JOIN: 오른쪽 테이블에 짝이 없어도 왼쪽 행은 남긴다 (짝이 없으면 오른쪽 값은 NULL)
