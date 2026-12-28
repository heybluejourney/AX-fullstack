# budongsan DB ERD 검토와 개선안

현재 구조가 **"청약 분양 시장 분석"이라는 업무 목적**에 맞는지 검토하고, 개선 방향을 정리했습니다.
수치는 2026-12-03 적재 데이터(공고 2,966건, 주택형 15,148건) 기준입니다.

> **적용 현황 (2026-12-03 갱신)**: API 10개 전체를 원본 계층(public 10개)에 적재했고, 아래 ①③④⑤⑥과 ②(규제 컬럼)를 정규화 계층(core 13개 테이블)에 적용했습니다.
> 남은 것: ⑦ 이력, 행정표준코드 연계, 단지 매칭 수동 보정, 경쟁률 API.
> 기존·개선 ERD 비교는 [erd_compare.html](erd_compare.html), 검증은 `tests/test_core_integrity.py` 참고.

---

## 1. 현재 구조

```mermaid
erDiagram
    apt_subscription ||--|{ apt_subscription_model : "공고 1 : 주택형 N"
    apt_subscription {
        varchar house_manage_no PK
        varchar pblanc_no PK
        text house_nm
        varchar subscrpt_area_nm "시도 이름만"
        varchar rent_secd_nm "코드 없이 이름"
        date rcrit_pblanc_de
        date rcept_bgnde
        date rcept_endde
        date przwner_presnatn_de
        text cnstrct_entrps_nm "시공사 이름 문자열"
        jsonb raw "API 항목 50개 원본"
    }
    apt_subscription_model {
        varchar house_manage_no PK,FK
        varchar pblanc_no PK,FK
        varchar model_no PK
        numeric suply_ar
        int gnrl_hshldco
        int spsply_hshldco "특별공급 합계만"
        int lttot_top_amount "최고가만"
        numeric price_per_pyeong
        boolean is_valid
        jsonb raw
    }
```

**잘 된 점**
- 공고 1 : 주택형 N 관계를 외래키로 강제합니다. 고아 데이터 0건이 테스트로 확인되었습니다.
- `raw`(JSONB)에 원본을 보관하므로, 컬럼을 추가해도 API를 다시 호출할 필요가 없습니다.
- 이상값을 지우지 않고 `is_valid`로 표시하므로, 정제 기준을 바꿔도 다시 판단할 수 있습니다.

---

## 2. 업무 관점의 개선점 (중요도 순)

### ① "단지(분양 사업)" 엔티티가 없다 → 같은 아파트가 여러 공고로 흩어짐 ★★★

청약 업무에서 공고는 **하나의 분양 사업이 거치는 단계**입니다. 사전청약 → 본청약 → 추가모집 → 잔여세대 순서로 나옵니다.

| 공고 단계 | 건수 |
|---|---|
| 일반 | 2,666 |
| 추가·잔여·취소분 | 162 |
| 본청약 | 93 |
| 사전청약 | 45 |

현재는 공고가 최상위 엔티티라서 같은 단지를 연결할 방법이 없습니다.

- 예) 의왕월암 A-3블록 신혼희망타운: 본청약(`2024820015`)과 추가모집(`2025820006`)이 **서로 다른 번호**로 저장되어 연결되지 않습니다.
- **분석 왜곡**: 같은 단지가 2~3번 집계되어 "공고 수"와 "평균 분양가"가 부풀려집니다.
- **못 하는 분석**: "사전청약 대비 본청약 분양가 상승률", "잔여세대가 나온 단지 비율(미분양 신호)"

**개선**: `complex`(단지) 테이블을 만들고, 공고에 `complex_id`와 `notice_stage`(사전/본/추가/잔여)를 둡니다.
단지는 주소 + 블록명 + 시공사로 묶습니다. 처음에는 자동 매칭하고, 애매한 것은 수동으로 보정합니다.

### ② 규제 정보가 raw 안에 묻혀 있다 → 분양가를 설명하는 핵심 변수 ★★★

분양가상한제, 투기과열지구, 조정대상지역 여부가 `raw`에만 있습니다. 그런데 분양가에 직접 영향을 줍니다.

| 분양가상한제 | 평균 평당가 | 주택형 수 |
|---|---|---|
| 적용 (Y) | **1,826만원** | 3,490 |
| 미적용 (N) | **2,011만원** | 10,956 |

"제주가 전국보다 비싸다"는 결론도, 상한제 적용 비율이 다르면 해석이 달라집니다.
**개선**: `parcprc_uls_at`, `speclt_rdn_earth_at`, `mdat_trget_area_secd`, `public_house_earth_at`, `lrscl_bldlnd_at`를 BOOLEAN 컬럼으로 꺼냅니다.

### ③ 지역이 "시도 이름"뿐이다 → 시군구 분석 불가, 코드 없음 ★★☆

- `subscrpt_area_nm`에는 '제주' 같은 이름만 있습니다. 코드(`SUBSCRPT_AREA_CODE`)는 raw에 있습니다.
- 제주 공고 63건은 제주시 47건, 서귀포시 15건으로 나뉘지만, 주소 문자열을 잘라야만 알 수 있습니다.
- 정부 통계(인구, 소득, 미분양)와 붙이려면 **행정구역 코드**가 필요합니다.

**개선**: `region`(시도코드, 시도명, 시군구코드, 시군구명) 차원 테이블을 만들고, 공고는 `region_id`(FK)로 참조합니다.

### ④ 청약 일정이 접수 시작·종료 2개뿐이다 ★★☆

실제 일정은 특별공급 → 1순위(해당지역 / 기타지역 / 기타경기) → 2순위 → 당첨자 발표 → 계약입니다. 날짜가 10개가 넘고, 모두 raw에 있습니다.
현재 `rcept_bgnde`, `rcept_endde`는 어느 단계의 날짜인지 모호합니다.

**개선**: `notice_schedule`(공고 FK, `stage` 코드, 시작일, 종료일) 테이블을 만듭니다. 1:N 구조라서 단계가 늘어나도 컬럼을 추가할 필요가 없습니다.
"이번 주 청약 캘린더" 같은 서비스 기능도 바로 만들 수 있습니다.

### ⑤ 특별공급이 합계 하나뿐이다 ★★☆

주택형 원본에는 특별공급 유형별 세대수가 있습니다. 신혼부부(`NWWDS`), 생애최초(`LFE_FRST`), 다자녀(`MNYCH`), 노부모부양(`OLD_PARNTS`), 기관추천(`INSTT_RECOMEND`), 신생아(`NWBB`), 청년(`YGMN`), 이전기관(`TRANSR_INSTT`)이 있지만, 지금은 `spsply_hshldco` 합계 하나만 저장합니다.
"제주는 신혼부부 물량 비중이 높은가?" 같은 정책 분석을 할 수 없습니다.

**개선**: `model_supply`(주택형 FK, `supply_type` 코드, 세대수) 테이블을 만듭니다. 세로(long) 형태라서 정책으로 새 유형이 생겨도 행만 추가하면 됩니다.

### ⑥ 업체가 문자열이다 → 같은 회사가 여러 이름으로 ★☆☆

시공사 이름은 976종이지만, `(주)`, `㈜`, `주식회사`, 공백을 정리하면 **682종**입니다. 약 30%가 표기만 다른 중복입니다.
"시공사별 평균 분양가" 같은 순위를 내면 같은 회사가 여러 줄로 나뉩니다.

**개선**: `company`(정규화된 이름, 사업자번호) 테이블을 만들고, 공고는 시공사 FK와 시행사(`BSNS_MBY_NM`) FK를 가집니다.

### ⑦ 이력이 남지 않는다 ★☆☆

UPSERT로 덮어쓰므로, 청약홈에서 공고 내용이 정정되면 이전 값이 사라집니다. `collected_at`도 마지막 시각만 남습니다.
**개선**: 적재 실행 기록 테이블(`etl_run`: 실행 시각, 건수, 결과)을 둡니다. 필요하면 변경 이력 테이블(`*_history`)도 둡니다.

### ⑧ 기본키 중복 ★☆☆

`house_manage_no = pblanc_no`인 행이 **100%**(2,966건 모두)입니다. 복합키 2개 컬럼이 사실상 같은 값입니다.
API 명세상 두 값이 다를 수도 있으므로 지금 구조를 유지해도 됩니다. 다만 이 사실을 알고 있어야 합니다.

### ⑨ 업무 규칙이 DB가 아니라 테스트에만 있다 ★☆☆

`tot_hshldco = 일반 + 특별`이나 평당가 공식은 파이썬이 계산하고, 테스트가 확인합니다.
**개선**: DB가 직접 보장하게 바꿀 수 있습니다.
- `GENERATED ALWAYS AS (gnrl_hshldco + spsply_hshldco) STORED` 컬럼
- `CHECK (rcept_bgnde <= rcept_endde)` 제약

단, 원본 오류(예: 당첨자 발표일이 접수 종료일보다 빠른 1건)까지 CHECK로 막으면 **적재가 실패**합니다. 원본 품질 규칙은 테스트(경고)로 남겨 두는 편이 낫습니다.

---

## 3. 개선된 ERD (제안)

```mermaid
erDiagram
    region ||--o{ complex : "위치"
    company ||--o{ complex : "시공/시행"
    complex ||--|{ notice : "단지 1 : 공고 N (사전/본/추가/잔여)"
    notice ||--|{ notice_schedule : "일정"
    notice ||--|{ housing_model : "주택형"
    housing_model ||--|{ model_supply : "공급유형별 세대수"
    supply_type ||--o{ model_supply : "코드"

    region {
        varchar region_cd PK "법정동 시군구 코드"
        varchar sido_nm
        varchar sigungu_nm
    }
    company {
        int company_id PK
        varchar company_nm "정규화된 이름"
    }
    complex {
        int complex_id PK
        varchar complex_nm
        varchar region_cd FK
        text address
        int builder_id FK
        int developer_id FK
        varchar mvn_prearnge_ym
    }
    notice {
        varchar house_manage_no PK
        varchar pblanc_no PK
        int complex_id FK
        varchar notice_stage "사전/본/추가/잔여"
        varchar house_secd "APT/신혼희망타운/민간사전청약"
        varchar rent_secd
        boolean parcprc_uls_at "분양가상한제"
        boolean speclt_rdn_earth_at "투기과열"
        boolean mdat_trget_area "조정대상"
        date rcrit_pblanc_de
        int tot_suply_hshldco
        jsonb raw
    }
    notice_schedule {
        varchar house_manage_no FK
        varchar stage "특공/1순위해당/1순위기타/2순위/발표/계약"
        date begin_de
        date end_de
    }
    housing_model {
        varchar house_manage_no FK
        varchar model_no PK
        numeric excl_ar
        numeric suply_ar
        int lttot_top_amount
        numeric price_per_pyeong
        boolean is_valid
    }
    supply_type {
        varchar supply_type PK "GNRL/NWWDS/LFE_FRST/MNYCH..."
        varchar supply_type_nm
    }
    model_supply {
        varchar model_key FK
        varchar supply_type FK
        int hshldco
    }
```

## 4. 추천 진행 순서

| 순서 | 작업 | 이유 |
|---|---|---|
| 1 | ② 규제 컬럼 꺼내기 | raw에서 컬럼만 추가하면 됨. 비용이 가장 작고, 분양가 분석의 해석력이 바로 좋아짐 |
| 2 | ① 단지 엔티티 + 공고 단계 | 중복 집계를 없앰. 현재 분석 결과의 정확도에 직접 영향 |
| 3 | ③ 지역 차원 | 시군구 분석, 외부 통계 연계 |
| 4 | ④⑤ 일정·공급유형 테이블 | 서비스 기능(캘린더)과 정책 분석용 |
| 5 | ⑥⑦⑨ | 데이터 품질과 운영 안정성 |

> 다음 단계로 **청약 경쟁률·당첨가점 API**(같은 청약홈 서비스 계열)를 `housing_model`에 붙이면,
> "분양가 대비 인기도"라는 이 데이터의 핵심 업무 질문에 답할 수 있습니다.
