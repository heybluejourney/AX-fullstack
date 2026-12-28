# 청약홈 분양정보 데이터 파이프라인

공공데이터포털 **한국부동산원_청약홈 분양정보 조회 서비스**의 API 10개를 모두 받아 PostgreSQL(`budongsan` DB)에 저장합니다.
저장한 데이터는 SQL로 **업무 개념에 맞게 정규화**하고, **무결성 테스트**로 검증한 뒤 **제주와 전국을 비교 분석**합니다.

```
                                   ┌─ (1) 원본 계층  public 스키마: 테이블 10개 (API 10개를 하나씩 그대로)
[청약홈 API 10개] ─Extract─▶ [파이썬 정제] ─Load─▶ ┤
                                   └─ (2) 정규화 계층 core 스키마: 테이블 13개 (normalize.sql 이 원본에서 다시 만듦)
                                                        │
                       tests/ (무결성 200개) ◀──────────┤
                       analyze_jeju.py · visualize_price.py ◀──┘ 집계·비교·그래프
```

원본을 먼저 그대로 **적재(Load)** 하고, DB 안에서 SQL로 **변환(Transform)** 하는 흐름을 **ELT**라고 부릅니다.
원본 계층은 API 응답을 잃지 않게 보관하는 곳이고, 정규화 계층은 분석하기 좋은 모양으로 언제든 다시 만들 수 있는 곳입니다.

---

## 0. 작업 순서 한눈에

### 0-1. 파이프라인 실행 순서

```
① API 수집 → ② 정제 → ③ 원본 적재 → ④ 정규화 → ⑤ 무결성 테스트 → ⑥ 분석·시각화 → ⑦ 문서화(README·ERD 검토·아티팩트)
└──────────── applyhome_to_db.py 한 번 실행 ────────────┘
```

| 단계 | 하는 일 | 파일 | 결과 |
|---|---|---|---|
| ① 수집 (Extract) | 청약홈 API 10개를 100건씩 끝까지 받음 | `applyhome_to_db.py` | 응답 JSON |
| ② 정제 (Transform) | 빈 값→NULL, 날짜·숫자 변환, 평당가 계산, 이상값은 `is_valid`로 표시 | 같은 파일 | 깨끗한 행 |
| ③ 원본 적재 (Load) | UPSERT로 원본 테이블에 저장. 원본 JSON도 `raw`에 보관 | `schema.sql` | public 10개 (공고 6,290 · 주택형 26,664) |
| ④ 정규화 | 원본 테이블을 SQL로 단지·지역·업체·일정·공급유형 구조로 다시 만듦 | `core_schema.sql`, `normalize.sql` | core 13개 (단지 3,646) |
| ⑤ 무결성 테스트 | 건수 보존, 외래키, 업무 규칙을 확인 | `tests/` | 200개 통과, 경고 5건 |
| ⑥ 분석·시각화 | 제주 vs 전국 비교, 최고·최저가 공고 그래프 | `analyze_jeju.py`, `visualize_price.py` | 비교표, PNG |
| ⑦ 문서화 | 구조 검토와 개선안, ERD 비교 페이지, 사용법 | `ERD_REVIEW.md`, `erd_compare.html`, `README.md` | 문서와 아티팩트 |

①~④는 `python data_pipeline/applyhome_to_db.py` 명령 하나로 이어서 실행됩니다. ③과 ④는 한 트랜잭션이라서, 정규화가 실패하면 적재도 되돌려집니다.

### 0-2. 실제로 작업한 순서

처음에는 APT만 다루다가, 검토하면서 범위를 넓혔기 때문에 실제 작업 순서는 위와 다릅니다.

1. APT API 2개 수집 → PostgreSQL `budongsan`에 적재
2. 정제 규칙을 추가해 다시 적재 → 제주 vs 전국 분석 → README 작성
3. 최고·최저 분양가 공고 그래프
4. 무결성 테스트 + ERD 검토 (`ERD_REVIEW.md`)
5. **나머지 API 8개 추가 적재** (원본 10개)
6. **정규화** (ERD 검토 개선안을 core 13개로 적용)
7. 정규화 결과 무결성 테스트 (200개)
8. ERD 비교 아티팩트 생성 → 10개 데이터 기준으로 다시 만듦
9. README 갱신

### 0-3. 주의할 점

- **아티팩트(`erd_compare.html`)는 자동으로 갱신되지 않습니다.** 수치를 HTML에 직접 적어 넣었으므로, 데이터를 다시 수집하면 따로 고쳐야 합니다.
- **분석(⑥)은 아직 APT 원본 테이블 기준입니다.** 정규화(④) 전에 만든 코드라서 core 테이블을 쓰지 않습니다.

---

## 1. 폴더 구성

| 파일 | 역할 |
|---|---|
| [applyhome_to_db.py](applyhome_to_db.py) | API 10개 호출 → 정제 → 원본 계층 적재 → 정규화 실행 (파이프라인 본체) |
| [schema.sql](schema.sql) | 원본 계층(public) 테이블 10개 |
| [core_schema.sql](core_schema.sql) | 정규화 계층(core) 테이블 13개 + 정제 함수·뷰 (실행할 때마다 지우고 새로 만듦) |
| [normalize.sql](normalize.sql) | 원본 10개 → core 13개 변환 SQL (단지·지역·업체·일정·공급유형) |
| [tests/](tests/) | 무결성 테스트 200개 (아래 7장) |
| [ERD_REVIEW.md](ERD_REVIEW.md) | DB 구조(ERD)의 업무 관점 검토, 개선안, 적용 현황 |
| [erd_compare.html](erd_compare.html) | 데이터 10개 기준 기존 ERD vs 개선 ERD 비교 페이지 (아티팩트로도 게시) |
| [analyze_jeju.py](analyze_jeju.py) | 제주 vs 전국 비교표 출력 (APT 일반분양 기준) |
| [visualize_price.py](visualize_price.py) | 평균 분양가 최고·최저 공고 3개씩 + 제주 vs 전국 평균 그래프 (`output/price_top_bottom.png`) |

---

## 2. 준비

### 2-1. 라이브러리 설치

```bash
pip install requests "psycopg[binary]" python-dotenv matplotlib pytest
```

| 라이브러리 | 버전 | 역할 | 쓰는 파일 |
|---|---|---|---|
| requests | 2.34.2 | API에 HTTP 요청 보내기 | applyhome_to_db.py |
| psycopg (+ psycopg-binary) | 3.3.9 | 파이썬에서 PostgreSQL 접속, SQL 실행 | 전체 |
| python-dotenv | 1.2.4 | `.env` 파일의 비밀번호·API 키를 환경변수로 읽기 | applyhome_to_db.py |
| matplotlib | 3.11.2 | 그래프 그리기 | visualize_price.py |
| pytest | 9.2.0 | 테스트 실행 | tests/ |

### 2-2. API 인증키 발급

1. [공공데이터포털](https://www.data.go.kr)에서 「한국부동산원_청약홈 분양정보 조회 서비스」 **활용신청**을 합니다. 신청 한 번으로 API 10개를 모두 쓸 수 있습니다.
2. 마이페이지에서 **일반 인증키**를 복사합니다. Encoding 키와 Decoding 키 중 어느 쪽이든 됩니다. (코드가 자동으로 처리함)

### 2-3. `.env` 작성

저장소 루트(`git-test/.env`)에 아래 값을 적습니다. `.env`는 `.gitignore`에 등록되어 있어서 git에 올라가지 않습니다.

```ini
PGHOST=localhost
PGPORT=5432
PGUSER=postgres
PGPASSWORD=내_DB_비밀번호
DATA_KEY=발급받은_인증키
```

> `PGDATABASE`는 이 실습에서 쓰지 않습니다. 데이터는 항상 **`budongsan`** DB에 저장하고, 이 DB가 없으면 코드가 직접 만듭니다.

---

## 3. 실행 방법

`20261203` 폴더에서 실행합니다.

```bash
# ① 수집 → 원본 적재 → 정규화 (한 번에)
python data_pipeline/applyhome_to_db.py --dry-run           # API만 호출하고 미리보기 (DB 저장 안 함)
python data_pipeline/applyhome_to_db.py                     # 10개 전체 저장 (같은 공고는 갱신) + 정규화
python data_pipeline/applyhome_to_db.py --only apt,remndr   # 일부 종류만
python data_pipeline/applyhome_to_db.py --reset             # 원본 테이블을 비우고 처음부터 다시
python data_pipeline/applyhome_to_db.py --normalize-only    # API 호출 없이 정규화만 다시 (normalize.sql 고친 뒤)

# ② 검증
python -m pytest data_pipeline/tests -v -rw                 # -rw: 경고(원본 데이터 품질 문제)도 요약해서 보여 줌

# ③ 분석
python data_pipeline/analyze_jeju.py                        # 제주 vs 전국
python data_pipeline/analyze_jeju.py --region 서울          # 다른 지역과 비교
python data_pipeline/visualize_price.py                     # 그래프 저장
```

| 옵션 | 설명 |
|---|---|
| `--since`, `--until` | 모집공고일 범위 (`YYYY-MM-DD`) |
| `--only` | 일부 종류만 적재: `apt`, `urbty`, `remndr`, `pblpvt`, `opt` (쉼표로 여러 개) |
| `--db` | 저장/조회할 DB 이름 (기본값 `budongsan`) |
| `--reset` | 원본 공고 테이블을 `TRUNCATE ... CASCADE`로 비우고 다시 적재 (주택형도 같이 비워짐) |
| `--normalize-only` | API를 부르지 않고 core 스키마만 다시 만듦 |
| `--dry-run` | DB에 연결하지 않고 결과만 출력 |
| `--region` | (분석) 비교할 지역 이름 (기본값 `제주`) |

> Windows 터미널에서 한글이 깨지면 `PYTHONIOENCODING=utf-8`을 설정하고 실행합니다.

---

## 4. 데이터 10개

분양 종류 5개마다 **공고 API**와 **주택형 API**가 한 쌍씩 있습니다. (2026-12-03 수집 기준)

| 분양 종류 (`--only` 키) | API | 원본 테이블 | 행 수 | 특이사항 |
|---|---|---|---|---|
| APT 일반분양 (`apt`) | getAPTLttotPblancDetail | apt_subscription | 2,966 | 규제·1·2순위 일정·시공사가 있는 유일한 API |
| | getAPTLttotPblancMdl | apt_subscription_model | 15,148 | 특별공급 유형별 세대수 |
| 오피스텔·도시형·민간임대 (`urbty`) | getUrbtyOfctlLttotPblancDetail | urbty_ofctl_subscription | 637 | |
| | getUrbtyOfctlLttotPblancMdl | urbty_ofctl_subscription_model | 3,293 | 공급면적 없음(전용면적만), 금액은 `SUPLY_AMOUNT` |
| APT 무순위·잔여세대 (`remndr`) | getRemndrLttotPblancDetail | remndr_subscription | 1,774 | 청약 지역이 "경기,서울,인천"처럼 여러 개인 공고 63건 |
| | getRemndrLttotPblancMdl | remndr_subscription_model | 4,914 | 공급면적 90% 비어 있음 |
| 공공지원 민간임대 (`pblpvt`) | getPblPvtRentLttotPblancDetail | pbl_pvt_rent_subscription | 195 | 날짜가 `20261123` 형식 |
| | getPblPvtRentLttotPblancMdl | pbl_pvt_rent_subscription_model | 1,046 | 금액이 분양가가 아니라 **임대보증금** |
| 임의공급 (`opt`) | getOPTLttotPblancDetail | opt_subscription | 718 | 날짜가 `20261130` 형식 |
| | getOPTLttotPblancMdl | opt_subscription_model | 2,263 | 면적 항목 없음, 금액에 쉼표(`"59,730"`) |
| **합계** | **10개** | **10개** | **공고 6,290 · 주택형 26,664** | |

같은 서비스인데도 API마다 항목 이름(`RCEPT_BGNDE` / `SUBSCRPT_RCEPT_BGNDE`), 날짜 형식, 면적 유무가 다릅니다.
이 차이를 흡수하는 것이 정제(5장)와 정규화(6장)의 일입니다.

---

## 5. `applyhome_to_db.py` 설명

### (1) Extract: API 호출

- 주소: `https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1/{API 이름}`
- 한 번에 100건씩 **페이지를 넘기면서** 끝까지 받습니다. 첫 응답의 `matchCount`(조건에 맞는 건수)로 전체 페이지 수를 계산합니다.
- `--since`, `--until` 날짜 조건은 받은 뒤 파이썬에서 거릅니다. 날짜 형식이 API마다 달라서 서버 조건보다 이쪽이 정확합니다.
  주택형 API에는 날짜 항목이 없으므로, **남은 공고에 딸린 주택형만** 남깁니다.
- `timeout=30`으로 무한 대기를 막고, 네트워크 오류가 나면 최대 3번까지 다시 시도합니다.
  인증 실패(401/403)는 다시 시도해도 소용없으므로 바로 종료합니다.

### (2) Transform: 정제

API 10개를 함수 10개로 따로 처리하지 않습니다. 파일 안의 **`DATASETS` 설정표** 하나에 "어느 API → 어느 테이블, 어떤 정제 규칙"을 적어 두고, 같은 코드가 표를 따라 5종류를 차례로 처리합니다.
항목 이름이 API마다 다르면 `pick(item, ("RCEPT_BGNDE", "SUBSCRPT_RCEPT_BGNDE"))`처럼 후보 중 값이 있는 것을 고릅니다.

| 원본 값 | 정제 결과 | 함수 |
|---|---|---|
| `" 서울 "`, `""` | `"서울"`, `None`(NULL) | `clean_str` |
| `"2026-12-03"`, `"20261203"` | `date(2026, 12, 3)` | `to_date` |
| `"1,234"`, `"12.0"` | `1234`, `12` | `to_int` |
| `"79.0470"` | `79.047` | `to_float` |
| `HOUSE_TY = "084.9900A"` | 전용면적 `84.99` | `excl_area_from_house_ty` (정규표현식) |

APT·무순위 주택형에서는 아래 값을 **새로 계산**합니다.

- **공급평형** = 공급면적(㎡) ÷ 3.3058
- **평당 분양가** = 분양최고금액(만원) ÷ 공급평형
- **is_valid**: 분석에 써도 되는 행인지 표시합니다.

| 기준 | 정상 범위 | 걸러내는 예 |
|---|---|---|
| 공급면적 | 10 ~ 400㎡ | 0, 오타 |
| 평당 분양가 | 300만 ~ 2억원 | 금액 미입력(0), 임대 보증금, `693790`만원 같은 오타 |
| 국민주택 평당 분양가 | 1억원 이하 | `461940`(실제 46,194)처럼 0이 하나 더 붙은 입력 |

이상값은 **삭제하지 않고** `is_valid = FALSE`로 표시만 해 둡니다. 원본을 남겨 두면 나중에 기준을 바꿔도 다시 수집할 필요가 없습니다.
기준값은 파일 상단의 `AREA_RANGE`, `PRICE_PER_PYEONG_RANGE`, `PUBLIC_PRICE_PER_PYEONG_MAX`에서 바꿀 수 있습니다.

### (3) Load: 원본 계층 적재

- **UPSERT** (`INSERT ... ON CONFLICT DO UPDATE`): 이미 있는 공고는 새 값으로 갱신하고, 없는 공고는 추가합니다. 여러 번 실행해도 중복이 생기지 않습니다.
- 테이블·컬럼 이름은 `psycopg.sql.Identifier`로, 값은 `%(이름)s` 자리표시자로 넘깁니다. SQL 문자열에 직접 붙이지 않으므로 **SQL 인젝션**을 막을 수 있습니다.
- 공고 → 주택형 순서로 넣습니다. 주택형이 공고를 **외래키**로 참조하기 때문입니다.

### (4) Normalize: 정규화 계층 만들기

`core_schema.sql`로 core 스키마를 새로 만든 뒤, `normalize.sql`의 문장을 하나씩 실행합니다.
**적재와 정규화는 한 트랜잭션**입니다. 중간에 하나라도 실패하면 전부 ROLLBACK 되어 "원본만 새것, core는 옛것" 같은 어긋난 상태가 생기지 않습니다.

---

## 6. 테이블 구조

### 6-1. 원본 계층 (public, `schema.sql`): 10개

```
apt_subscription          1 ───< N  apt_subscription_model
urbty_ofctl_subscription  1 ───< N  urbty_ofctl_subscription_model
remndr_subscription       1 ───< N  remndr_subscription_model
pbl_pvt_rent_subscription 1 ───< N  pbl_pvt_rent_subscription_model
opt_subscription          1 ───< N  opt_subscription_model
   PK: house_manage_no + pblanc_no        PK: house_manage_no + pblanc_no + model_no
```

- 공고 테이블 5개는 공통 컬럼(주택명, 공급지역, 모집공고일, 접수 시작·종료일, 시행사 등)을 같은 이름으로 가집니다. APT 외 4개는 `LIKE ... INCLUDING ALL`로 같은 모양을 복사했습니다.
- 주택형 테이블 5개는 API가 주는 항목이 달라서 컬럼이 서로 다릅니다.
- 모든 테이블에 `raw`(JSONB) 컬럼이 있습니다. API 항목은 많게는 49개입니다. 자주 쓰는 항목만 컬럼으로 만들고 나머지는 원본으로 보관해 두면 `raw->>'HMPG_ADRES'`처럼 꺼내 쓸 수 있습니다.

원본 계층의 한계: 5종류가 서로 연결되지 않아 같은 아파트의 일반분양 → 무순위 → 임의공급 흐름을 볼 수 없고, 규제·일정·특별공급 유형이 `raw` 속에 묻혀 있습니다. 자세한 검토는 [ERD_REVIEW.md](ERD_REVIEW.md)에 있습니다.

### 6-2. 정규화 계층 (core, `core_schema.sql` + `normalize.sql`): 13개

```
sido ─< sigungu ─< complex >─ company (시공·시행)
                     │
notice_type ──────< notice ─< notice_area >─ sido          (청약 지역 N:M)
                     │  └──< notice_schedule >─ schedule_stage  (일정 1:N)
                     └──< housing_model ─< model_supply >─ supply_type  (공급유형별 세대수)
                                     sido_alias: 주소 표기("경기도", "제주특별자치도" …) → 시도 코드
```

| 테이블 | 의미 | 행 수 |
|---|---|---|
| notice_type · sido · sido_alias · schedule_stage · supply_type | 코드표 (종류 5, 시도 17, 일정 단계 11, 공급유형 12) | |
| sigungu | 시군구 | 233 |
| company | 업체. `(주)`·`㈜`·`주식회사`·공백을 지운 이름으로 통일 (표기 2,607 → 2,176) | 2,176 |
| complex | **단지**. 시도 + 단계 표기(`(2차)`, `잔여세대` 등)를 지운 이름으로 5종류 공고를 묶음 | 3,646 |
| notice | 공고 5종류를 하나로. 종류 코드, 공고 단계(일반·사전청약·본청약·추가모집·무순위·재공급·임의공급), 규제 여부 5개 | 6,290 |
| notice_area | 공고 ↔ 청약 지역 | 6,471 |
| notice_schedule | 청약 일정 (특별공급, 1·2순위, 당첨자 발표, 계약 …) | 34,077 |
| housing_model | 주택형 5종류를 하나로. `price_kind`(분양가 / 임대보증금) | 26,664 |
| model_supply | 주택형 × 공급유형별 세대수 (세로형) | 75,161 |

정규화로 새로 보이는 것:
- 단지 3,646개 중 **978개는 두 종류 이상의 공고**가 묶였습니다. 무순위 단지의 79%, 임의공급 단지의 77%가 다른 공고의 후속 공고입니다.
- 후속 공고(무순위·재공급·임의공급·추가모집)가 나온 단지 963개를 쿼리 하나로 찾을 수 있습니다. 미분양 신호로 쓸 수 있습니다.

DB에서 직접 확인하기:

```sql
-- 한 단지의 공고 흐름 (일반분양 → 무순위 → 임의공급)
SELECT n.rcrit_pblanc_de, n.type_cd, n.notice_stage, n.house_nm
FROM core.notice n
JOIN core.complex c USING (complex_id)
WHERE c.complex_nm LIKE '%리아츠 더 인천%'
ORDER BY n.rcrit_pblanc_de;
```

> 기존 구조와 개선 구조의 그림, 10개 데이터별 행 흐름, 5종류 비교는 [erd_compare.html](erd_compare.html)에 있습니다.

---

## 7. 무결성 테스트 (`tests/`)

| 파일 | 대상 | 확인하는 것 |
|---|---|---|
| `test_transform.py` | 정제 함수 (DB 없이 실행) | 날짜·숫자 변환, 이상값 표시, 항목 이름 후보 고르기, SQL 문장 자르기 |
| `test_data_integrity.py` | 원본 10개 | 기본키·외래키, 고아 주택형, 주택형 없는 공고, 필수값, 지역 표기, 접수일 순서, 원본(raw)과 컬럼 값 일치, API 간 주택관리번호 중복 |
| `test_core_integrity.py` | core 13개 | 원본 건수 = core 건수(종류별), 세대수 보존, 외래키 14개, 단지·지역·일정·공급유형 규칙, 코드 일관성 |

- **반드시 지켜야 하는 규칙**(외래키, 건수 보존 등)은 `assert`로 실패 처리합니다.
- **원본 데이터 품질 규칙**(당첨자 발표일이 접수 종료일보다 빠른 공고 등)은 경고로 보여 주고, 비율이 1%를 넘을 때만 실패합니다. 원본 오류를 DB 제약으로 막으면 적재 자체가 실패하기 때문입니다.
- 현재 결과: **200개 통과, 경고 5건**.

---

## 8. `analyze_jeju.py` 설명

> 분석 스크립트(`analyze_jeju.py`, `visualize_price.py`)는 **APT 일반분양**(원본 `apt_subscription`) 기준입니다.
> 다른 종류는 평당 분양가를 비교할 수 없습니다. 오피스텔·임의공급은 공급면적이 없고, 무순위는 90%가 비어 있고, 민간임대는 금액이 보증금이기 때문입니다.

DB에 쌓인 데이터를 SQL로 집계해서 **전국 / 제주 / 제주 제외** 세 그룹으로 비교합니다.

### 분석 기준

- **공고 수**는 모든 APT 공고(임대 포함)로 셉니다.
- **평형·분양가**는 `분양주택`이면서 `is_valid = TRUE`인 주택형만 사용합니다. 임대의 금액은 보증금이라서 분양가와 성격이 다릅니다.
- 분양가는 주택형별 **분양최고금액**입니다. 같은 주택형도 층·동에 따라 가격이 다르며, 그중 가장 비싼 값입니다.
- **단순 평균**은 주택형 1개를 1표로 셉니다. **세대가중 평균**은 세대수가 많은 주택형에 더 큰 비중을 둡니다.

### 출력되는 표

1. 공고 수 (전체 기간): 전국 대비 제주 비중
2. 연도별 공고 수 / 공급 세대수
3. 공급 평형 / 분양가 (전체 기간)
4. 연도별 평당 분양가 / 평균 공급평형
5. 평형대별 분양가: 같은 크기끼리 비교 (20평 미만 / 20평대 / 30평대 / 40평 이상)

### 사용한 SQL 문법

| 문법 | 의미 |
|---|---|
| `WITH base AS (...)` | CTE. 긴 쿼리의 일부에 이름을 붙여 임시 테이블처럼 사용 |
| `JOIN ... USING (a, b)` | 두 테이블을 같은 이름의 컬럼으로 연결 |
| `avg(x) FILTER (WHERE 조건)` | 조건에 맞는 행만으로 평균. GROUP BY 없이 한 줄에서 여러 그룹을 계산 |
| `sum(x * w) / NULLIF(sum(w), 0)` | 가중 평균. `NULLIF`로 0으로 나누는 에러를 방지 |
| `CASE WHEN ... THEN ... END` | SQL의 if 문 (평형대 나누기) |
| `EXTRACT(YEAR FROM 날짜)` | 날짜에서 연도만 꺼내기 |

---

## 9. 분석 결과 요약 (APT 일반분양, 2020-02 ~ 2026-12 데이터)

| 항목 | 전국 | 제주 | 제주 vs 전국 |
|---|---|---|---|
| 공고 수 | 2,966건 | 63건 (2.1%) | 시도 평균(174.5건)의 약 1/3 |
| 평균 공급평형 | 33.7평 | 34.9평 | +3.5% |
| 평균 분양가 (주택형) | 6억 7,317만원 | 7억 3,789만원 | +9.6% |
| 평당 분양가 (단순) | 1,967만원 | 2,025만원 | +2.9% |
| 평당 분양가 (세대가중) | 1,713만원 | 2,303만원 | +34.4% |

평형대별 평당 분양가 (제주 vs 전국):

| 20평 미만 | 20평대 | 30평대 | 40평 이상 |
|---|---|---|---|
| −42.1% | −7.4% | +6.6% | +13.5% |

제주 공고를 5종류 전체로 세면 76건입니다. (APT 63 · 오피스텔 5 · 임의공급 5 · 무순위 2 · 민간임대 1)

**해석**

- **공고 수**: 제주는 공고가 적습니다. 전국의 2~3% 수준이고, 2024~2025년에는 연 3건뿐이었습니다.
- **평형**: 제주가 약간 넓고, 세대가중으로 보면 +7%입니다.
- **분양가**: 단순 평균으로는 비슷하지만(+2.9%), 세대가중으로는 크게 비쌉니다(+34%). 세대수가 많은 대단지에 비싼 주택형이 몰려 있다는 뜻입니다.
- **평형대별**: 제주는 작은 집은 전국보다 싸고, 큰 집은 비쌉니다.

**주의할 점**

- 제주는 연도별 표본이 적습니다(연 21~144개 주택형). 단지 하나에 따라 연도별 평균이 크게 흔들리므로, 연도별 수치보다 **전체 기간 수치**를 보는 것이 안전합니다.
- 분양가는 **최고가** 기준이라서 실제 평균 분양가보다 다소 높습니다.
- 분양가상한제 적용 주택형(평당 1,826만원)과 미적용(2,011만원)은 차이가 큽니다. 지역 비교 때 상한제 비율도 함께 봐야 합니다. (`core.notice.parcprc_uls_at`)
- 위 수치는 실행 시점의 데이터 기준입니다. 다시 수집하면 값이 달라질 수 있습니다.
