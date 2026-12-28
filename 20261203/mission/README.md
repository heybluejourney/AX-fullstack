# 테크마켓 DB 정제 · 재설계 · 리포트

망가진 쇼핑몰 DB(`techmarket` 스키마)를 **건드리지 않고**,
문제를 찾아 표시하고(`clean`) → 규칙을 DB 가 지키는 새 구조(`core`)로 옮긴 뒤 → R1~R7 리포트를 낸다.

## 산출물

| 번호 | 문서 | 내용 |
|---|---|---|
| 1 | [docs/1_문제점_보고서.md](docs/1_문제점_보고서.md) | 문제 / 근거 쿼리 / 건수 / 해결 방안 (86개 항목) |
| 2 | [docs/2_ERD_REVIEW.md](docs/2_ERD_REVIEW.md) | 기존 구조 검토 + 새 ERD + 규칙 → 제약 대응표 |
| 3 | [docs/3_데이터_정제_이관_SQL.md](docs/3_데이터_정제_이관_SQL.md) | 정제·이관 SQL 파일 4개의 위치와 실행 순서 |
| 4 | [docs/4_리포트_결과.md](docs/4_리포트_결과.md) | R1~R7 결과와 해석 |
| 5 | [docs/5_아티팩트.md](docs/5_아티팩트.md) | 발표 자료 · 이관 보고서 아티팩트 링크 |

## 작업 순서 한눈에

| 단계 | 하는 일 | 파일 | 결과 |
|---|---|---|---|
| ① 조사 | 원본 10개 테이블의 행 수·타입·형식·관계를 읽기 전용으로 조사, 스냅샷 저장 | `refine.py` | `output/source_snapshot.json` |
| ② 정제 | 날짜·숫자·코드 변환 함수, 문제 코드표(`issue_rule`) | `sql/2_3_clean_schema.sql` (앞부분) | `clean.parse_ts()` 등 |
| ③ 정제 계층 | 원본 1행 = clean 1행. 문제 코드(`issues`)와 처리 방향(`action`) 표시 | `sql/2_3_clean_schema.sql` | `clean.*`, `clean.rejected`, `clean.v_hold` |
| 문제 집계 | 비즈니스 규칙 위반 86개 항목 건수 | `sql/problems.sql` | `audit.problem` |
| ④ 정규화 | 새 ERD 를 만들고(제약·트리거), 통과한 행만 이관 | `sql/4_core_schema.sql`, `sql/4_normalize.sql` | `core.*` 20개 테이블 |
| 리포트 | R1~R7 | `sql/reports.sql` | `output/reports/*.csv` |
| ⑤ 테스트 | 정제 함수·보존성·규칙 강제·원본 불변 | `tests/` | pytest 269개 |
| 문서 | 문제점 보고서 생성 | `make_report.py` | `docs/1_문제점_보고서.md` |

②~④와 문제 집계는 **한 트랜잭션**으로 실행된다. 중간에 실패하면 전부 되돌아간다.

## 처리 방향 (action)

원본의 각 행에 붙은 문제 코드 중 **가장 무거운 것**으로 정한다.

| action | 뜻 | 이관 | 예 |
|---|---|---|---|
| `OK` | 문제 없음 | O | |
| `FIX` | 규칙대로 고쳐서 이관 | O | 날짜 형식 통일, 판매가 > 정가 → 정가로 |
| `WARN` | 그대로 이관하되 표시 | O | 쿠폰 할인액이 쿠폰 조건과 다름 |
| `DROP` | 지움 (정보 손실 없음) | X | 완전 중복 행, 0원 결제 |
| `HOLD` | 사람이 확인할 때까지 보류 | X | 배송완료인데 결제 없음, 금액 불일치 |

지우거나 보류한 행도 `clean` 에 그대로 남아 있다(`clean.v_hold` 에서 사유와 함께 조회).

## 실행 방법

준비 : 저장소 루트의 `.env` 에 `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` 가 있어야 한다.

```bash
# 0) 원본 적재 (처음 한 번)
createdb techmarket
psql -d techmarket -f techmarket.sql

# 1) 정제 → 정규화 → 리포트 CSV (mission 폴더에서)
python refine.py --reports       # --dry-run : 끝까지 실행해 보고 ROLLBACK

# 2) 문제점 보고서 생성
python make_report.py

# 3) 테스트
python -m pytest tests -v -rw
```

`clean`·`core`·`audit` 스키마는 실행할 때마다 지우고 다시 만든다. 원본 `techmarket` 스키마는 읽기만 한다.

사용 라이브러리 (`pip install psycopg[binary] python-dotenv pytest`)

| 라이브러리 | 버전 | 역할 |
|---|---|---|
| psycopg | 3.3.9 | PostgreSQL 접속 |
| python-dotenv | 1.2.4 | `.env` 읽기 |
| pytest | 9.2.0 | 테스트 |

DB 확장 : `pgcrypto` (비밀번호 bcrypt 해시)

## 폴더 구조

```
mission/
├─ techmarket.sql            원본 데이터 (과제 제공)
├─ refine.py                 전체 실행
├─ make_report.py            문제점 보고서 생성
├─ export_dashboard.py       이관 보고서 아티팩트용 CSV 내보내기
├─ sql/
│  ├─ 2_3_clean_schema.sql   정제 함수 + clean 계층
│  ├─ problems.sql           문제 집계 (audit.problem)
│  ├─ 4_core_schema.sql      새 ERD (core)
│  ├─ 4_normalize.sql        clean → core 이관
│  └─ reports.sql            R1~R7
├─ tests/                    무결성 테스트
├─ output/
│  ├─ source_snapshot.json   원본 스냅샷 (불변 확인용)
│  ├─ reports/               R1~R7 CSV (엑셀용 utf-8-sig)
│  └─ dashboard/             이관 보고서 아티팩트에 올리는 CSV 5개
└─ docs/
   ├─ 1_문제점_보고서.md      산출물 1 : 문제 / 근거 쿼리 / 건수 / 해결 방안
   ├─ 2_ERD_REVIEW.md        산출물 2 : 기존 구조 검토 + 새 ERD
   ├─ 3_데이터_정제_이관_SQL.md 산출물 3 : 정제·이관 SQL 위치와 실행 순서 (SQL 본문은 sql/)
   ├─ 4_리포트_결과.md        산출물 4 : R1~R7 결과와 해석
   └─ 5_아티팩트.md          산출물 5 : 발표 자료 · 이관 보고서 링크
```

## 테이블 구조

| 스키마 | 테이블 | 설명 |
|---|---|---|
| `techmarket` | 원본 10개 | 읽기 전용 |
| `clean` | 원본과 같은 10개 | 타입 변환 + `src_ctid`(원본 행 위치), `issues`(문제 코드), `action`, `is_valid` |
| | `rejected` | PK 중복이거나 부모(회원·주문·상품)가 없어 FK 때문에 clean 에 넣을 수 없는 행과 그 하위 행 (3,372행, 사유 코드 + 원본 값 `row_data` jsonb) |
| | `issue_rule` | 문제 코드 약 95개와 처리 방향 |
| `audit` | `problem` | 문제 항목 86개의 건수 |
| `core` | 코드표 5개 | `member_grade`, `order_status`, `order_status_transition`, `payment_method`, `courier` |
| | 엔티티 15개 | `member`, `point_history`, `category`, `seller`, `product`, `coupon`, `member_coupon`, `cart_item`, `orders`, `order_item`, `order_status_history`, `payment`, `payment_refund`, `delivery`, `review` |

ERD 와 규칙 → 제약 대응표는 [docs/2_ERD_REVIEW.md](docs/2_ERD_REVIEW.md).

## 테스트

| 파일 | 확인하는 것 |
|---|---|
| `test_clean_functions.py` | 정제 함수에 값을 넣어 결과 확인 (날짜 8가지 형식, 쉼표·단위 숫자, 코드 매핑, 실패 시 NULL) |
| `test_clean_integrity.py` | 원본 행 수 = clean + rejected, 모든 행이 원본으로 추적됨, 다시 변환하면 같은 값, action 이 문제 코드와 일치, 보류 주문의 하위 행이 새지 않음, 평문 비밀번호 없음 |
| `test_core_integrity.py` | 테이블·FK 존재, clean → core 건수·금액 보존, 비즈니스 규칙 21개를 데이터가 지키는지, **위반 데이터를 넣으면 DB 가 거부하는지**(약 30개, ROLLBACK) |
| `test_source_untouched.py` | 원본 테이블별 행 수·md5 해시가 스냅샷과 같은지, 원본에 제약을 추가하지 않았는지 |

- 반드시 지켜야 하는 규칙은 `assert` 로 실패시키고, 원본 품질 문제는 `soft_check` 경고(허용 1%)로 둔다.
- DB 에 접속할 수 없으면 테스트는 skip 된다.

## 주요 숫자

| | 원본 | 이관(core) |
|---|---:|---:|
| 주문 | 3,000 | 370 (12.3%) |
| 결제 | 3,220 | 235 |
| 배송 | 2,790 | 220 |
| 리뷰 | 1,500 | 57 |
| 장바구니 | 1,350 | 844 |
| 회원 · 상품 | 500 · 300 | 500 · 300 |

주문 대부분이 보류된 이유는 **배송완료·배송중인데 결제가 없는 주문**(1,830건)과 **금액이 맞지 않는 주문**(504건)이다.
자세한 내용은 [docs/1_문제점_보고서.md](docs/1_문제점_보고서.md).
