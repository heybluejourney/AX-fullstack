-- ============================================================
-- 원본 계층(public) → 정규화 계층(core) 변환
--
-- applyhome_to_db.py 가 core_schema.sql(빈 테이블 생성) 다음에 이 파일을 실행한다.
-- 참조되는 쪽(코드 → 지역·업체 → 단지 → 공고 → 일정·주택형 → 공급유형) 순서로 채운다.
--
-- [작성 규칙]
--   - 문장은 줄 끝의 세미콜론(;)으로 구분한다. (파이썬이 문장 단위로 나눠서 실행함)
--   - %(이름)s 는 파이썬이 넘겨주는 정제 기준값 (applyhome_to_db.py 의 상수와 같은 값)
--   - INSERT INTO 테이블 SELECT ... : SELECT 결과를 그대로 테이블에 넣는다
-- ============================================================


-- ── 1. 코드 테이블 ──
INSERT INTO core.notice_type (type_cd, type_nm, source_table) VALUES
    ('APT',    'APT 일반분양',             'apt_subscription'),
    ('URBTY',  '오피스텔·도시형·민간임대',  'urbty_ofctl_subscription'),
    ('REMNDR', 'APT 무순위·잔여세대',       'remndr_subscription'),
    ('PBLPVT', '공공지원 민간임대',         'pbl_pvt_rent_subscription'),
    ('OPT',    '임의공급',                  'opt_subscription');

INSERT INTO core.sido (sido_cd, sido_nm) VALUES
    ('100', '서울'), ('200', '강원'), ('300', '대전'), ('312', '충남'), ('338', '세종'),
    ('360', '충북'), ('400', '인천'), ('410', '경기'), ('500', '광주'), ('513', '전남'),
    ('560', '전북'), ('600', '부산'), ('621', '경남'), ('680', '울산'), ('690', '제주'),
    ('700', '대구'), ('712', '경북');

-- 짧은 이름(서울, 제주 ...)도 별칭으로 등록
INSERT INTO core.sido_alias (alias, sido_cd)
SELECT sido_nm, sido_cd FROM core.sido;

-- 주소에 실제로 쓰인 표기들 (정식 명칭, 옛 명칭, 줄임말, 오타 포함)
INSERT INTO core.sido_alias (alias, sido_cd) VALUES
    ('서울특별시', '100'), ('서울시', '100'),
    ('강원도', '200'), ('강원특별자치도', '200'),
    ('대전광역시', '300'),
    ('충청남도', '312'), ('충천남도', '312'),
    ('세종특별자치시', '338'), ('세종시', '338'), ('행정중심복합도시', '338'),
    ('충청북도', '360'),
    ('인천광역시', '400'), ('인천시', '400'), ('인천검단시', '400'),
    ('경기도', '410'),
    ('광주광역시', '500'), ('광주연구개발특구', '500'),
    ('전라남도', '513'),
    ('전라북도', '560'), ('전북특별자치도', '560'),
    ('부산광역시', '600'), ('부산시', '600'),
    ('경상남도', '621'),
    ('울산광역시', '680'),
    ('제주특별자치도', '690'), ('제주도', '690'),
    ('대구광역시', '700'),
    ('경상북도', '712'), ('경산북도', '712');

INSERT INTO core.schedule_stage (stage_cd, stage_nm, sort_order) VALUES
    ('SPSPLY',     '특별공급 접수',         1),
    ('RNK1_LOCAL', '1순위 해당지역 접수',   2),
    ('RNK1_GG',    '1순위 기타경기 접수',   3),
    ('RNK1_ETC',   '1순위 기타지역 접수',   4),
    ('RNK2_LOCAL', '2순위 해당지역 접수',   5),
    ('RNK2_GG',    '2순위 기타경기 접수',   6),
    ('RNK2_ETC',   '2순위 기타지역 접수',   7),
    ('GNRL',       '일반공급 접수',         8),
    ('RCEPT',      '청약 접수(전체 기간)',  9),
    ('WINNER',     '당첨자 발표',           10),
    ('CONTRACT',   '계약',                  11);

INSERT INTO core.supply_type (supply_type_cd, supply_type_nm, category) VALUES
    ('GNRL',          '일반공급',                  '일반'),
    ('NWWDS',         '신혼부부',                  '특별'),
    ('LFE_FRST',      '생애최초',                  '특별'),
    ('MNYCH',         '다자녀',                    '특별'),
    ('OLD_PARNTS',    '노부모부양',                '특별'),
    ('INSTT_RECOMEND','기관추천',                  '특별'),
    ('NWBB',          '신생아',                    '특별'),
    ('YGMN',          '청년',                      '특별'),
    ('TRANSR_INSTT',  '이전기관',                  '특별'),
    ('AGED',          '고령자',                    '특별'),
    ('ETC_SPSPLY',    '기타 특별공급',             '특별'),
    ('UNCLS_SPSPLY',  '특별공급(유형 미분류)',     '특별');


-- ── 2. 지역·업체 ──
-- 주소에서 뽑은 (시도, 시군구) 조합을 중복 없이 등록
INSERT INTO core.sigungu (sido_cd, sigungu_nm)
SELECT DISTINCT sido_cd, sigungu_nm
FROM core.notice_location
WHERE sido_cd IS NOT NULL AND sigungu_nm IS NOT NULL;

-- 시공사·시행사 이름을 정규화 키로 묶는다. 표시 이름은 가장 많이 쓰인 원래 표기
-- mode() WITHIN GROUP (ORDER BY x): 가장 자주 나온 값(최빈값)
INSERT INTO core.company (company_key, company_nm)
SELECT core.norm_company(nm), mode() WITHIN GROUP (ORDER BY btrim(nm))
FROM (
    SELECT builder_nm AS nm FROM core.raw_notice
    UNION ALL
    SELECT developer_nm FROM core.raw_notice
) t
WHERE core.norm_company(nm) IS NOT NULL
GROUP BY core.norm_company(nm);


-- ── 3. 단지: (단지 위치 시도 + 정규화 이름) 이 같은 공고끼리 하나의 단지로 묶는다 ──
WITH n AS (
    SELECT r.*, l.sido_cd, l.sigungu_nm, l.address,
           coalesce(l.sido_cd, '000') || ':' || core.norm_complex_name(r.house_nm) AS complex_key
    FROM core.raw_notice r
    JOIN core.notice_location l USING (house_manage_no, pblanc_no)
), g AS (
    SELECT complex_key,
           (array_agg(house_nm ORDER BY rcrit_pblanc_de, house_manage_no))[1] AS first_nm,
           max(sido_cd) AS sido_cd,
           mode() WITHIN GROUP (ORDER BY sigungu_nm) AS sigungu_nm,
           (array_agg(address ORDER BY rcrit_pblanc_de DESC) FILTER (WHERE address IS NOT NULL))[1] AS address,
           mode() WITHIN GROUP (ORDER BY core.norm_company(builder_nm)) AS builder_key,
           mode() WITHIN GROUP (ORDER BY core.norm_company(developer_nm)) AS developer_key,
           max(mvn_prearnge_ym) AS mvn_prearnge_ym
    FROM n
    GROUP BY complex_key
)
INSERT INTO core.complex (complex_key, complex_nm, sido_cd, sigungu_id, address, builder_id, developer_id, mvn_prearnge_ym)
SELECT g.complex_key,
       coalesce(NULLIF(core.strip_stage(g.first_nm), ''), g.first_nm),
       g.sido_cd, sg.sigungu_id, g.address, b.company_id, d.company_id, g.mvn_prearnge_ym
FROM g
LEFT JOIN core.sigungu sg ON sg.sido_cd = g.sido_cd AND sg.sigungu_nm = g.sigungu_nm
LEFT JOIN core.company b  ON b.company_key = g.builder_key
LEFT JOIN core.company d  ON d.company_key = g.developer_key;


-- ── 4. 공고 (5종류 통합) ──
-- notice_stage: 공고 종류와 이름으로 "분양 사업의 어느 단계인지" 를 판정
INSERT INTO core.notice (
    house_manage_no, pblanc_no, type_cd, complex_id, notice_stage, house_nm,
    house_secd_nm, house_dtl_secd_nm, rent_secd_nm,
    parcprc_uls_at, speclt_rdn_earth_at, mdat_trget_area_at, public_house_earth_at, lrscl_bldlnd_at,
    rcrit_pblanc_de, przwner_presnatn_de, tot_suply_hshldco, pblanc_url
)
SELECT r.house_manage_no, r.pblanc_no, r.type_cd, c.complex_id,
       CASE
           WHEN r.type_cd = 'OPT' THEN '임의공급'
           WHEN r.type_cd = 'REMNDR' AND r.house_secd_nm ~ '재공급' THEN '재공급'
           WHEN r.type_cd = 'REMNDR' THEN '무순위'
           WHEN r.house_secd_nm = '민간사전청약' OR r.house_nm ~ '사전청약' THEN '사전청약'
           WHEN r.house_nm ~ '본청약' THEN '본청약'
           WHEN r.house_nm ~ '추가|잔여|재공급|취소분|공가세대' THEN '추가모집'
           ELSE '일반'
       END,
       r.house_nm, r.house_secd_nm, r.house_dtl_secd_nm, r.rent_secd_nm,
       core.yn(r.raw->>'PARCPRC_ULS_AT'), core.yn(r.raw->>'SPECLT_RDN_EARTH_AT'),
       core.yn(r.raw->>'MDAT_TRGET_AREA_SECD'), core.yn(r.raw->>'PUBLIC_HOUSE_EARTH_AT'),
       core.yn(r.raw->>'LRSCL_BLDLND_AT'),
       r.rcrit_pblanc_de, r.przwner_presnatn_de, r.tot_suply_hshldco, r.pblanc_url
FROM core.raw_notice r
JOIN core.notice_location l USING (house_manage_no, pblanc_no)
JOIN core.complex c ON c.complex_key = coalesce(l.sido_cd, '000') || ':' || core.norm_complex_name(r.house_nm);

-- 청약 가능 지역: "경기,서울,인천" 을 쉼표·공백으로 나눠 시도별 1행씩. "전국" 은 17개 시도 모두
-- regexp_split_to_table(문자열, 패턴): 패턴으로 잘라서 여러 행으로 펼친다
INSERT INTO core.notice_area (house_manage_no, pblanc_no, sido_cd)
SELECT DISTINCT r.house_manage_no, r.pblanc_no, al.sido_cd
FROM core.raw_notice r
CROSS JOIN LATERAL regexp_split_to_table(r.subscrpt_area_nm, '[,\s]+') AS t(nm)
JOIN core.sido_alias al ON al.alias = t.nm
UNION
SELECT r.house_manage_no, r.pblanc_no, s.sido_cd
FROM core.raw_notice r
CROSS JOIN core.sido s
WHERE r.subscrpt_area_nm = '전국';

-- 청약 일정: 원본(raw JSON)의 날짜 항목 쌍을 (단계, 시작일, 종료일) 행으로 펼친다 (가로 → 세로)
--   CROSS JOIN LATERAL (VALUES ...): 공고 1행마다 VALUES 의 여러 행을 붙인다
--   종료일이 없으면 시작일과 같은 날로 본다 (당첨자 발표처럼 하루짜리 일정)
INSERT INTO core.notice_schedule (house_manage_no, pblanc_no, stage_cd, begin_de, end_de)
SELECT r.house_manage_no, r.pblanc_no, v.stage_cd,
       core.to_date_any(v.b), coalesce(core.to_date_any(v.e), core.to_date_any(v.b))
FROM core.raw_notice r
CROSS JOIN LATERAL (VALUES
    ('SPSPLY',     r.raw->>'SPSPLY_RCEPT_BGNDE',        r.raw->>'SPSPLY_RCEPT_ENDDE'),
    ('RNK1_LOCAL', r.raw->>'GNRL_RNK1_CRSPAREA_RCPTDE', r.raw->>'GNRL_RNK1_CRSPAREA_ENDDE'),
    ('RNK1_GG',    r.raw->>'GNRL_RNK1_ETC_GG_RCPTDE',   r.raw->>'GNRL_RNK1_ETC_GG_ENDDE'),
    ('RNK1_ETC',   r.raw->>'GNRL_RNK1_ETC_AREA_RCPTDE', r.raw->>'GNRL_RNK1_ETC_AREA_ENDDE'),
    ('RNK2_LOCAL', r.raw->>'GNRL_RNK2_CRSPAREA_RCPTDE', r.raw->>'GNRL_RNK2_CRSPAREA_ENDDE'),
    ('RNK2_GG',    r.raw->>'GNRL_RNK2_ETC_GG_RCPTDE',   r.raw->>'GNRL_RNK2_ETC_GG_ENDDE'),
    ('RNK2_ETC',   r.raw->>'GNRL_RNK2_ETC_AREA_RCPTDE', r.raw->>'GNRL_RNK2_ETC_AREA_ENDDE'),
    ('GNRL',       r.raw->>'GNRL_RCEPT_BGNDE',          r.raw->>'GNRL_RCEPT_ENDDE'),
    ('RCEPT',      coalesce(r.raw->>'RCEPT_BGNDE', r.raw->>'SUBSCRPT_RCEPT_BGNDE'),
                   coalesce(r.raw->>'RCEPT_ENDDE', r.raw->>'SUBSCRPT_RCEPT_ENDDE')),
    ('WINNER',     r.raw->>'PRZWNER_PRESNATN_DE',       r.raw->>'PRZWNER_PRESNATN_DE'),
    ('CONTRACT',   r.raw->>'CNTRCT_CNCLS_BGNDE',        r.raw->>'CNTRCT_CNCLS_ENDDE')
) AS v(stage_cd, b, e)
WHERE core.to_date_any(v.b) IS NOT NULL;


-- ── 5. 주택형 (5종류 통합) ──
-- 평형·평당가·is_valid 를 5종류 모두 같은 공식으로 다시 계산한다 (기준값은 파이썬이 넘겨줌)
--   ::numeric : 숫자 타입 변환. round(값, 자릿수) 는 numeric 에만 쓸 수 있다
--   NULLIF(x, 0): 평형이 0 이면 NULL → 0 으로 나누기 에러 방지
INSERT INTO core.housing_model (
    house_manage_no, pblanc_no, model_no, house_ty, excl_ar, suply_ar, suply_pyeong,
    price_kind, price_amount, price_per_pyeong, subscrpt_reqst_amount, tot_hshldco, is_valid
)
SELECT m.house_manage_no, m.pblanc_no, m.model_no, m.house_ty, m.excl_ar, m.suply_ar, p.pyeong,
       m.price_kind, m.price_amount, p.ppp, m.subscrpt_reqst_amount, m.tot_hshldco,
       coalesce(
           m.price_kind = '분양가'
           AND m.suply_ar BETWEEN %(area_min)s AND %(area_max)s
           AND p.ppp BETWEEN %(ppp_min)s AND %(ppp_max)s
           AND NOT (coalesce(n.house_dtl_secd_nm, '') = '국민' AND p.ppp > %(public_ppp_max)s),
           FALSE)
FROM core.raw_model m
JOIN core.notice n USING (house_manage_no, pblanc_no)
CROSS JOIN LATERAL (
    SELECT round(m.suply_ar / %(pyeong_m2)s::numeric, 2) AS pyeong
) p0
CROSS JOIN LATERAL (
    SELECT p0.pyeong,
           CASE WHEN m.price_kind = '분양가'
                THEN round(m.price_amount / NULLIF(p0.pyeong, 0), 1) END AS ppp
) p;

-- ── 6. 공급유형별 세대수: 주택형 1행의 여러 세대수 항목을 (유형, 세대수) 행으로 펼친다 ──
--   일반공급: 공공지원 민간임대는 GNSPLY_HSHLDCO, 나머지는 SUPLY_HSHLDCO
--   유형 미분류 = 특별공급 합계 - 유형별 합계 (APT 의 일부, 무순위는 전부 여기로)
INSERT INTO core.model_supply (house_manage_no, pblanc_no, model_no, supply_type_cd, hshldco)
SELECT m.house_manage_no, m.pblanc_no, m.model_no, v.cd, v.n
FROM core.raw_model m
CROSS JOIN LATERAL (
    SELECT core.to_int_any(m.raw->>'NWWDS_HSHLDCO')              AS nwwds,
           core.to_int_any(m.raw->>'LFE_FRST_HSHLDCO')           AS lfe_frst,
           core.to_int_any(m.raw->>'MNYCH_HSHLDCO')              AS mnych,
           core.to_int_any(m.raw->>'OLD_PARNTS_SUPORT_HSHLDCO')  AS old_parnts,
           core.to_int_any(m.raw->>'INSTT_RECOMEND_HSHLDCO')     AS instt,
           core.to_int_any(m.raw->>'NWBB_HSHLDCO')               AS nwbb,
           core.to_int_any(m.raw->>'YGMN_HSHLDCO')               AS ygmn,
           core.to_int_any(m.raw->>'TRANSR_INSTT_ENFSN_HSHLDCO') AS transr,
           core.to_int_any(m.raw->>'ETC_HSHLDCO')                AS etc
) s
CROSS JOIN LATERAL (VALUES
    ('GNRL',           CASE WHEN m.type_cd = 'PBLPVT' THEN core.to_int_any(m.raw->>'GNSPLY_HSHLDCO')
                            ELSE core.to_int_any(m.raw->>'SUPLY_HSHLDCO') END),
    ('NWWDS',          coalesce(s.nwwds, core.to_int_any(m.raw->>'SPSPLY_NEW_MRRG_HSHLDCO'))),
    ('LFE_FRST',       s.lfe_frst),
    ('MNYCH',          s.mnych),
    ('OLD_PARNTS',     s.old_parnts),
    ('INSTT_RECOMEND', s.instt),
    ('NWBB',           s.nwbb),
    ('YGMN',           coalesce(s.ygmn, core.to_int_any(m.raw->>'SPSPLY_YGMN_HSHLDCO'))),
    ('TRANSR_INSTT',   s.transr),
    ('AGED',           core.to_int_any(m.raw->>'SPSPLY_AGED_HSHLDCO')),
    ('ETC_SPSPLY',     s.etc),
    ('UNCLS_SPSPLY',   core.to_int_any(m.raw->>'SPSPLY_HSHLDCO')
                       - coalesce(s.nwwds, 0) - coalesce(s.lfe_frst, 0) - coalesce(s.mnych, 0)
                       - coalesce(s.old_parnts, 0) - coalesce(s.instt, 0) - coalesce(s.nwbb, 0)
                       - coalesce(s.ygmn, 0) - coalesce(s.transr, 0) - coalesce(s.etc, 0))
) AS v(cd, n)
WHERE v.n > 0;
