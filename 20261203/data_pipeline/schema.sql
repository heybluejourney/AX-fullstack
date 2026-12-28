-- ============================================================
-- [원본 계층] 청약홈 분양정보 API 10개 → 테이블 10개 (public 스키마)
-- 정규화 테이블은 core_schema.sql (core 스키마) 참고
--
-- API 응답 1건 = 아파트 분양 공고 1건 → 테이블 1행
--
-- [설계 방침]
--   1) 자주 검색/정렬할 핵심 항목은 각각의 컬럼으로 만든다. (주택명, 지역, 접수일 등)
--   2) 응답 전체는 raw 컬럼(JSONB)에 통째로 보관한다.
--      → API 항목이 50개가 넘고, 나중에 항목이 추가/변경되어도 데이터를 잃지 않는다.
--      → JSONB: PostgreSQL 의 "JSON 을 저장하는 타입". raw->>'HOUSE_NM' 처럼 꺼내 쓸 수 있다.
--
-- [기본키]
--   주택관리번호(HOUSE_MANAGE_NO) + 공고번호(PBLANC_NO) 조합이 공고 1건을 구분한다.
--   → 같은 공고를 다시 받으면 INSERT 대신 UPDATE (ON CONFLICT ... DO UPDATE)
--
-- 날짜는 API 가 "2026-12-03" 형태 문자열로 주므로 DATE 타입으로 변환해 저장한다.
-- IF NOT EXISTS: 테이블이 이미 있으면 건너뜀 → 여러 번 실행해도 안전
-- ============================================================

CREATE TABLE IF NOT EXISTS apt_subscription (
    house_manage_no      VARCHAR(20)  NOT NULL,  -- 주택관리번호
    pblanc_no            VARCHAR(20)  NOT NULL,  -- 공고번호
    house_nm             TEXT,                   -- 주택명 (예: ○○아파트)
    house_secd_nm        VARCHAR(50),            -- 주택구분 (APT / 민영 / 국민 등)
    house_dtl_secd_nm    VARCHAR(50),            -- 주택상세구분 (민영 / 국민)
    rent_secd_nm         VARCHAR(50),            -- 분양구분 (분양주택 / 분양전환 가능임대 등)
    subscrpt_area_nm     VARCHAR(50),            -- 공급지역명 (서울, 경기 ...)
    hssply_adres         TEXT,                   -- 공급위치 (주소)
    tot_suply_hshldco    INTEGER,                -- 공급규모 (총 세대수)
    rcrit_pblanc_de      DATE,                   -- 모집공고일
    rcept_bgnde          DATE,                   -- 청약접수 시작일
    rcept_endde          DATE,                   -- 청약접수 종료일
    przwner_presnatn_de  DATE,                   -- 당첨자 발표일
    cnstrct_entrps_nm    TEXT,                   -- 건설업체명 (시공사)
    mvn_prearnge_ym      VARCHAR(6),             -- 입주예정월 (YYYYMM)
    pblanc_url           TEXT,                   -- 청약홈 공고 상세 URL
    raw                  JSONB        NOT NULL,  -- API 응답 원본 (모든 항목)
    collected_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),  -- 마지막으로 수집/갱신한 시각
    PRIMARY KEY (house_manage_no, pblanc_no)
);

-- 인덱스: 자주 조건으로 쓰는 컬럼에 "색인"을 만들어 검색을 빠르게 한다.
CREATE INDEX IF NOT EXISTS idx_apt_sub_pblanc_de ON apt_subscription (rcrit_pblanc_de);
CREATE INDEX IF NOT EXISTS idx_apt_sub_area      ON apt_subscription (subscrpt_area_nm);


-- ============================================================
-- 주택형별 상세 테이블 (APT 주택형별 상세조회 API)
--
-- 공고 1건 안에 59㎡, 84㎡ 같은 주택형이 여러 개 있다 → 공고 1 : 주택형 N
-- 분양가는 주택형마다 다르므로, 평균 분양가 분석은 이 테이블로 한다.
--
-- [정제/계산 컬럼]
--   suply_pyeong     = 공급면적㎡ / 3.3058         (공급평형)
--   price_per_pyeong = 분양최고금액 / 공급평형      (평당 분양가, 만원)
--   is_valid         = 면적·평당가가 정상 범위인지 (False 면 분석에서 제외)
--
-- NUMERIC(8,2): 전체 8자리 중 소수점 아래 2자리인 정확한 소수 (FLOAT 와 달리 반올림 오차 없음)
-- FOREIGN KEY ... REFERENCES: 외래키. 공고 테이블에 있는 공고에만 주택형을 넣을 수 있다.
--   ON DELETE CASCADE: 공고가 지워지면 그 공고의 주택형도 같이 지워진다.
-- ============================================================
CREATE TABLE IF NOT EXISTS apt_subscription_model (
    house_manage_no   VARCHAR(20)  NOT NULL,
    pblanc_no         VARCHAR(20)  NOT NULL,
    model_no          VARCHAR(10)  NOT NULL,  -- 모델번호 (공고 안에서 01, 02 ...)
    house_ty          VARCHAR(30),            -- 주택형 (예: 084.9900A)
    excl_ar           NUMERIC(8,2),           -- 전용면적 ㎡ (주택형 앞 숫자)
    suply_ar          NUMERIC(10,2),          -- 공급면적 ㎡
    suply_pyeong      NUMERIC(10,2),          -- 공급평형 (평)
    gnrl_hshldco      INTEGER,                -- 일반공급 세대수
    spsply_hshldco    INTEGER,                -- 특별공급 세대수
    tot_hshldco       INTEGER,                -- 일반 + 특별
    lttot_top_amount  INTEGER,                -- 분양최고금액 (만원)
    price_per_pyeong  NUMERIC(12,1),          -- 평당 분양가 (만원)
    is_valid          BOOLEAN      NOT NULL,  -- 분석 사용 가능 여부
    raw               JSONB        NOT NULL,  -- API 응답 원본
    collected_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    PRIMARY KEY (house_manage_no, pblanc_no, model_no),
    FOREIGN KEY (house_manage_no, pblanc_no)
        REFERENCES apt_subscription (house_manage_no, pblanc_no) ON DELETE CASCADE
);


-- ============================================================
-- 나머지 4종 분양 (같은 청약홈 서비스의 다른 API)
--
--   접두어            API                              내용
--   urbty_ofctl_      getUrbtyOfctlLttotPblanc*        오피스텔 / 도시형생활주택 / 민간임대 / 생활숙박
--   remndr_           getRemndrLttotPblanc*            APT 무순위 / 잔여세대 / 불법행위 재공급
--   pbl_pvt_rent_     getPblPvtRentLttotPblanc*        공공지원 민간임대
--   opt_              getOPTLttotPblanc*               임의공급
--
-- 공고 테이블 4개는 API 항목이 거의 같아서 컬럼 구성을 똑같이 맞췄다.
-- (APT 공고 테이블과 달리 시공사·분양구분 항목은 API 에 없음 → 시행사(bsns_mby_nm)만 있음)
-- 주택형 테이블은 API 마다 항목이 달라서 각각 다르게 만든다.
-- ============================================================

-- ── 공고 테이블 4개 (구조 동일) ──
CREATE TABLE IF NOT EXISTS urbty_ofctl_subscription (
    house_manage_no      VARCHAR(20)  NOT NULL,
    pblanc_no            VARCHAR(20)  NOT NULL,
    house_nm             TEXT,
    house_secd_nm        VARCHAR(50),            -- 주택구분 (도시형/오피스텔/... , 무순위/잔여 등)
    house_dtl_secd_nm    VARCHAR(50),            -- 주택상세구분 (오피스텔, 도시형생활주택 ...)  ※ 없는 API 도 있음
    subscrpt_area_nm     VARCHAR(50),            -- 공급지역
    hssply_adres         TEXT,                   -- 공급위치
    tot_suply_hshldco    INTEGER,                -- 공급세대수
    rcrit_pblanc_de      DATE,                   -- 모집공고일
    rcept_bgnde          DATE,                   -- 청약접수 시작일
    rcept_endde          DATE,                   -- 청약접수 종료일
    przwner_presnatn_de  DATE,                   -- 당첨자 발표일
    cntrct_cncls_bgnde   DATE,                   -- 계약 시작일
    bsns_mby_nm          TEXT,                   -- 사업주체(시행사)
    mvn_prearnge_ym      VARCHAR(6),             -- 입주예정월
    pblanc_url           TEXT,
    raw                  JSONB        NOT NULL,
    collected_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    PRIMARY KEY (house_manage_no, pblanc_no)
);
-- LIKE 원본 INCLUDING ALL: 원본 테이블의 컬럼·기본키·기본값을 그대로 복사해서 새 테이블을 만든다
CREATE TABLE IF NOT EXISTS remndr_subscription       (LIKE urbty_ofctl_subscription INCLUDING ALL);
CREATE TABLE IF NOT EXISTS pbl_pvt_rent_subscription (LIKE urbty_ofctl_subscription INCLUDING ALL);
CREATE TABLE IF NOT EXISTS opt_subscription          (LIKE urbty_ofctl_subscription INCLUDING ALL);

-- ── 오피스텔/도시형 주택형 ──
CREATE TABLE IF NOT EXISTS urbty_ofctl_subscription_model (
    house_manage_no        VARCHAR(20) NOT NULL,
    pblanc_no              VARCHAR(20) NOT NULL,
    model_no               VARCHAR(10) NOT NULL,
    tp                     VARCHAR(30),             -- 타입 (예: 84OA)
    gp                     VARCHAR(10),             -- 군(그룹)
    excl_ar                NUMERIC(10,2),           -- 전용면적 ㎡
    suply_hshldco          INTEGER,                 -- 공급세대수
    suply_amount           INTEGER,                 -- 공급금액(분양가, 만원)
    subscrpt_reqst_amount  INTEGER,                 -- 청약신청금 (만원)
    raw                    JSONB       NOT NULL,
    collected_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (house_manage_no, pblanc_no, model_no),
    FOREIGN KEY (house_manage_no, pblanc_no)
        REFERENCES urbty_ofctl_subscription (house_manage_no, pblanc_no) ON DELETE CASCADE
);

-- ── 무순위/잔여세대 주택형 (APT 주택형과 항목이 같음 → 같은 정제 함수 사용) ──
CREATE TABLE IF NOT EXISTS remndr_subscription_model (
    house_manage_no   VARCHAR(20)  NOT NULL,
    pblanc_no         VARCHAR(20)  NOT NULL,
    model_no          VARCHAR(10)  NOT NULL,
    house_ty          VARCHAR(30),
    excl_ar           NUMERIC(8,2),
    suply_ar          NUMERIC(10,2),
    suply_pyeong      NUMERIC(10,2),
    gnrl_hshldco      INTEGER,
    spsply_hshldco    INTEGER,
    tot_hshldco       INTEGER,
    lttot_top_amount  INTEGER,
    price_per_pyeong  NUMERIC(12,1),
    is_valid          BOOLEAN      NOT NULL,
    raw               JSONB        NOT NULL,
    collected_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    PRIMARY KEY (house_manage_no, pblanc_no, model_no),
    FOREIGN KEY (house_manage_no, pblanc_no)
        REFERENCES remndr_subscription (house_manage_no, pblanc_no) ON DELETE CASCADE
);

-- ── 공공지원 민간임대 주택형 ──
CREATE TABLE IF NOT EXISTS pbl_pvt_rent_subscription_model (
    house_manage_no          VARCHAR(20) NOT NULL,
    pblanc_no                VARCHAR(20) NOT NULL,
    model_no                 VARCHAR(10) NOT NULL,
    tp                       VARCHAR(30),
    gp                       VARCHAR(10),
    excl_ar                  NUMERIC(10,2),         -- 전용면적
    suply_ar                 NUMERIC(10,2),         -- 공급면적
    cntrct_ar                NUMERIC(10,2),         -- 계약면적 (공급면적 + 기타공용)
    suply_hshldco            INTEGER,               -- 공급세대수 합계
    gnsply_hshldco           INTEGER,               -- 일반공급
    spsply_aged_hshldco      INTEGER,               -- 특별공급: 고령자
    spsply_new_mrrg_hshldco  INTEGER,               -- 특별공급: 신혼부부
    spsply_ygmn_hshldco      INTEGER,               -- 특별공급: 청년
    suply_amount             INTEGER,               -- 공급금액 (임대보증금, 만원)
    subscrpt_reqst_amount    INTEGER,               -- 청약신청금
    raw                      JSONB       NOT NULL,
    collected_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (house_manage_no, pblanc_no, model_no),
    FOREIGN KEY (house_manage_no, pblanc_no)
        REFERENCES pbl_pvt_rent_subscription (house_manage_no, pblanc_no) ON DELETE CASCADE
);

-- ── 임의공급 주택형 (공급면적 항목이 없음 → 평당가 계산 불가) ──
CREATE TABLE IF NOT EXISTS opt_subscription_model (
    house_manage_no   VARCHAR(20) NOT NULL,
    pblanc_no         VARCHAR(20) NOT NULL,
    model_no          VARCHAR(10) NOT NULL,
    house_ty          VARCHAR(30),
    excl_ar           NUMERIC(8,2),
    suply_hshldco     INTEGER,
    lttot_top_amount  INTEGER,                  -- 분양최고금액 (만원)
    raw               JSONB       NOT NULL,
    collected_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (house_manage_no, pblanc_no, model_no),
    FOREIGN KEY (house_manage_no, pblanc_no)
        REFERENCES opt_subscription (house_manage_no, pblanc_no) ON DELETE CASCADE
);
