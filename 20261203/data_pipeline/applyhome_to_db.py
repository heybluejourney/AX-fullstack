"""
청약홈 분양정보 API → PostgreSQL 적재 스크립트 (데이터 파이프라인)

공공데이터포털(data.go.kr)의 "한국부동산원_청약홈 분양정보 조회 서비스" API 10개를 모두 호출해서
정제한 뒤 PostgreSQL 의 budongsan 데이터베이스에 저장하고, 정규화(core) 테이블까지 만듭니다.

[API 10개 = 분양 종류 5개 × (공고 상세 + 주택형별 상세)]
  종류(key)   내용                               원본 테이블 (public 스키마)
  apt         APT 일반분양                        apt_subscription          / _model
  urbty       오피스텔·도시형생활주택·민간임대      urbty_ofctl_subscription  / _model
  remndr      APT 무순위·잔여세대                  remndr_subscription       / _model
  pblpvt      공공지원 민간임대                    pbl_pvt_rent_subscription / _model
  opt         임의공급                             opt_subscription          / _model

[파이프라인 흐름]
  1. Extract   : API 를 페이지 단위로 반복 호출해서 모든 데이터를 받아온다.
  2. Transform : 날짜·숫자 형식 통일, 빈 값 → None, 평형/평당가 계산, 이상값 표시(is_valid)
  3. Load      : 원본 계층(public) 10개 테이블에 UPSERT                      ← schema.sql
  4. Normalize : 원본 계층을 SQL 로 변환해서 정규화 계층(core) 테이블을 다시 만든다 ← core_schema.sql, normalize.sql
     (이렇게 "원본을 먼저 넣고 DB 안에서 변환" 하는 방식을 ELT 라고 부른다)

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install requests "psycopg[binary]" python-dotenv

  - requests (2.34.2)
      HTTP 요청(API 호출)을 쉽게 보내는 라이브러리.
  - psycopg (3.3.9) + psycopg-binary (3.3.9)
      파이썬에서 PostgreSQL 에 접속해 SQL 을 실행하는 라이브러리 (psycopg2 의 최신 버전).
      [binary] 를 붙이면 컴파일 없이 바로 쓸 수 있는 버전이 같이 설치된다.
  - python-dotenv (1.2.4)  → 코드에서는 `dotenv` 라는 이름으로 import
      .env 파일에 적어둔 값(비밀번호, API 키)을 환경변수로 불러오는 라이브러리.

  ※ argparse, os, re, sys, time, datetime, pathlib, urllib.parse 는 파이썬 기본 내장 모듈
──────────────────────────────────────────────

[준비] 저장소 루트(git-test)의 .env 에 아래 값이 있어야 함
    PGHOST / PGPORT / PGUSER / PGPASSWORD   (DB 접속 정보)
    DATA_KEY=발급받은_인증키                 (DATA_GO_KR_API_KEY 라는 이름도 가능)

실행 방법 (20261203 폴더에서):
    python data_pipeline/applyhome_to_db.py --dry-run             # API 만 호출, DB 저장 안 함
    python data_pipeline/applyhome_to_db.py                       # 10개 API 전체 적재 + 정규화
    python data_pipeline/applyhome_to_db.py --reset               # 테이블을 비우고 처음부터 다시 적재
    python data_pipeline/applyhome_to_db.py --only apt,remndr     # 일부 종류만 적재
    python data_pipeline/applyhome_to_db.py --since 2026-01-01    # 모집공고일이 이 날짜 이후인 것만
    python data_pipeline/applyhome_to_db.py --normalize-only      # API 호출 없이 정규화만 다시
"""

# ── 파이썬 기본 내장 모듈 (설치 불필요) ──
import argparse                        # 명령줄 옵션(--dry-run, --since 등) 처리
import os                              # 환경변수 읽기 (os.getenv)
import re                              # 정규표현식: "084.9900A" 에서 숫자 부분만 꺼내기
import sys                             # 프로그램 종료 (sys.exit)
import time                            # 요청 사이 잠깐 쉬기 (time.sleep)
from datetime import date              # 날짜 타입 (문자열 → date 변환)
from pathlib import Path               # 파일 경로 다루기
from urllib.parse import unquote       # URL 인코딩된 문자열(%2B 등)을 원래 문자로 되돌림

# ── 외부 라이브러리 (pip install 필요) ──
import psycopg                         # PostgreSQL 접속
import requests                        # API 호출
from dotenv import load_dotenv         # .env 파일 읽기
from psycopg import sql                # DB 이름 같은 "식별자"를 안전하게 SQL 에 넣는 도구
from psycopg.types.json import Jsonb   # 파이썬 dict 를 PostgreSQL JSONB 로 넘겨주는 포장지

# ──────────────────────────────────────────────
# 설정
# ──────────────────────────────────────────────
PIPELINE_DIR = Path(__file__).resolve().parent     # 이 파일이 있는 data_pipeline/ 폴더
SCHEMA_PATH = PIPELINE_DIR / "schema.sql"          # 원본 계층 테이블 생성 SQL
CORE_SCHEMA_PATH = PIPELINE_DIR / "core_schema.sql"  # 정규화 계층 테이블 생성 SQL
NORMALIZE_PATH = PIPELINE_DIR / "normalize.sql"    # 원본 → 정규화 변환 SQL

# 저장소 루트(git-test)의 .env 를 읽어 환경변수로 등록
# parents[0] = 20261203, parents[1] = git-test
load_dotenv(PIPELINE_DIR.parents[1] / ".env")

API_BASE = "https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1"

PER_PAGE = 100          # 한 번 요청에 받을 건수 (너무 크면 응답이 느리거나 실패할 수 있음)
REQUEST_TIMEOUT = 30    # timeout: 서버가 30초 안에 응답 없으면 포기 (무한 대기 방지)
MAX_RETRY = 3           # 일시적 오류(네트워크, 서버 500 등) 시 재시도 횟수
SLEEP_SEC = 0.3         # 페이지 사이 쉬는 시간 → 서버에 부담을 덜 주는 예의

PYEONG_M2 = 3.3058      # 1평 = 3.3058㎡  (평형 = 면적㎡ / 3.3058)

# 주택형 정제 기준 (이 범위를 벗어나면 is_valid = False 로 표시해서 분석에서 제외)
#   - 공급면적  : 10㎡(약 3평) ~ 400㎡(약 121평)  → 0, 오타 같은 값 걸러냄
#   - 평당 분양가: 300만원 ~ 2억원                → 금액 미입력, 단위 실수 등 걸러냄
AREA_RANGE = (10, 400)
PRICE_PER_PYEONG_RANGE = (300, 20000)
# 국민주택(공공분양)은 분양가 상한제가 적용되므로 평당 1억원을 넘으면 입력 오류로 본다.
#   예) 의왕월암 신혼희망타운 추가모집: 461,940만원 (같은 주택형 본청약은 46,194만원 → 0 하나가 더 붙음)
PUBLIC_PRICE_PER_PYEONG_MAX = 10000

# 저장할 데이터베이스 이름.
# .env 의 PGDATABASE(crawling)는 다른 실습(명언 크롤링)용이므로, 부동산 데이터는 따로 budongsan DB 에 담는다.
DEFAULT_DB = "budongsan"

# 접속 정보(호스트/포트/계정/비밀번호)는 .env 에서 읽는다. DB 이름은 DEFAULT_DB 또는 --db 로 정함
DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": int(os.getenv("PGPORT", "5432")),
    "user": os.getenv("PGUSER", "postgres"),
    "password": os.getenv("PGPASSWORD"),
}


def get_api_key():
    """.env 에서 API 인증키를 읽는다.

    data.go.kr 은 같은 키를 두 가지 모양으로 준다.
      - Encoding 키: 특수문자가 %2B, %3D 처럼 바뀐 것
      - Decoding 키: 원래 문자(+, =) 그대로인 것
    requests 는 params 를 보낼 때 자동으로 인코딩해 주므로 Decoding 키가 필요하다.
    Encoding 키를 넣으면 두 번 인코딩되어 "인증 실패"가 나므로, '%' 가 있으면 미리 되돌린다.
    """
    # `a or b`: a 가 비어 있으면(None, "") b 를 사용
    key = (os.getenv("DATA_GO_KR_API_KEY") or os.getenv("DATA_KEY") or "").strip()
    if not key:
        print("API 인증키가 없습니다. 저장소 루트의 .env 에 DATA_KEY=인증키 를 추가해 주세요.")
        sys.exit(1)
    return unquote(key) if "%" in key else key


# ──────────────────────────────────────────────
# 1. Extract : API 호출
# ──────────────────────────────────────────────
def fetch_page(api_key, url, page):
    """API 한 페이지를 요청해서 JSON(dict) 으로 돌려준다. 실패하면 몇 번 재시도한다."""
    params = {"serviceKey": api_key, "page": page, "perPage": PER_PAGE}

    for attempt in range(1, MAX_RETRY + 1):
        try:
            res = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
            # 401/403 은 인증키 문제 → 재시도해도 소용없으므로 바로 종료
            if res.status_code in (401, 403):
                print(f"인증 실패({res.status_code}): 인증키 또는 활용신청 승인 여부를 확인하세요.")
                print(res.text[:300])
                sys.exit(1)
            # raise_for_status(): 4xx/5xx 응답이면 예외를 발생시킴 → 아래 except 로 이동
            res.raise_for_status()
            return res.json()  # .json(): 응답 본문(JSON 문자열)을 dict 로 변환
        except (requests.RequestException, ValueError) as e:
            # RequestException: 연결 실패, 타임아웃, HTTP 에러 등 requests 의 모든 예외
            # ValueError: 응답이 JSON 이 아닐 때 (서버가 XML/HTML 에러 페이지를 준 경우)
            print(f"  [page {page}] 요청 실패 {attempt}/{MAX_RETRY}: {e}")
            if attempt == MAX_RETRY:
                raise
            time.sleep(2 * attempt)  # 점점 길게 기다렸다가 재시도 (2초, 4초 ...)


def fetch_all(api_key, operation, label=""):
    """첫 페이지에서 전체 건수를 확인하고, 마지막 페이지까지 반복해서 받는다."""
    url = f"{API_BASE}/{operation}"
    first = fetch_page(api_key, url, 1)
    # matchCount = 조건에 맞는 수 (조건이 없으면 totalCount 와 같음)
    total = first.get("matchCount", first.get("totalCount", 0))
    # 전체 페이지 수 = 올림(total / PER_PAGE).  -(-a // b) 는 정수 올림 나눗셈 요령
    pages = -(-total // PER_PAGE)
    print(f"[{label}] 전체 {total:,}건 / {pages}페이지")

    items = list(first.get("data", []))
    for page in range(2, pages + 1):
        time.sleep(SLEEP_SEC)
        items.extend(fetch_page(api_key, url, page).get("data", []))
        # end="\r": 줄을 바꾸지 않고 같은 줄에 덮어써서 진행 상황을 보여줌
        print(f"  {page}/{pages} 페이지 완료 (누적 {len(items):,}건)", end="\r")
    if pages > 1:
        print()
    return items


# ──────────────────────────────────────────────
# 2. Transform : 형식 통일 (정제)
# ──────────────────────────────────────────────
def clean_str(value):
    """앞뒤 공백 제거, 빈 문자열은 None(→ DB 의 NULL)으로"""
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def to_date(value):
    """'2026-12-03' 또는 '20261203' → date 객체. 형식이 이상하면 None
    (API 마다 날짜 형식이 달라서 두 형식 모두 처리한다)"""
    value = clean_str(value)
    if not value:
        return None
    digits = value.replace("-", "")
    try:
        # date.fromisoformat: 'YYYY-MM-DD' 문자열을 date 로 변환
        return date.fromisoformat(f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}")
    except ValueError:
        return None


def to_int(value):
    """'1,234' 같은 문자열 → 1234. 숫자가 아니면 None"""
    value = clean_str(value)
    if value is None:
        return None
    try:
        return int(float(value.replace(",", "")))
    except ValueError:
        return None


def to_float(value):
    """'79.0470' → 79.047. 숫자가 아니면 None"""
    value = clean_str(value)
    if value is None:
        return None
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


def excl_area_from_house_ty(house_ty):
    """주택형 "084.9900A" → 전용면적 84.99
    re.match: 문자열 "맨 앞"이 패턴과 맞는지 검사. \\d+ 숫자 1개 이상, (\\.\\d+)? 소수점 부분(있어도 되고 없어도 됨)"""
    m = re.match(r"\d+(\.\d+)?", house_ty or "")
    return float(m.group()) if m else None


def pick(item, keys):
    """API 마다 같은 뜻의 항목 이름이 다를 때, 후보 이름 중 처음으로 값이 있는 것을 고른다.
    예) 접수 시작일: APT 는 RCEPT_BGNDE, 나머지는 SUBSCRPT_RCEPT_BGNDE"""
    for k in keys:
        if item.get(k) not in (None, ""):
            return item[k]
    return None


def transform_by_spec(item, spec):
    """설정표(spec)대로 API 응답 1건을 테이블 1행(dict)으로 바꾼다.

    spec: [(DB 컬럼 이름, (API 항목 이름 후보, ...), 변환 함수), ...]
    """
    row = {col: conv(pick(item, keys)) for col, keys, conv in spec}  # 딕셔너리 컴프리헨션
    row["raw"] = Jsonb(item)  # Jsonb(...): dict 를 그대로 JSONB 컬럼에 넣도록 psycopg 에 알려주는 포장
    return row


# ── 공고 설정표 ──
# 키 두 개(주택관리번호, 공고번호)는 모든 테이블 공통
KEY_SPEC = [
    ("house_manage_no", ("HOUSE_MANAGE_NO",), clean_str),
    ("pblanc_no", ("PBLANC_NO",), clean_str),
]

APT_NOTICE_SPEC = KEY_SPEC + [
    ("house_nm", ("HOUSE_NM",), clean_str),
    ("house_secd_nm", ("HOUSE_SECD_NM",), clean_str),
    ("house_dtl_secd_nm", ("HOUSE_DTL_SECD_NM",), clean_str),
    ("rent_secd_nm", ("RENT_SECD_NM",), clean_str),
    ("subscrpt_area_nm", ("SUBSCRPT_AREA_CODE_NM",), clean_str),
    ("hssply_adres", ("HSSPLY_ADRES",), clean_str),
    ("tot_suply_hshldco", ("TOT_SUPLY_HSHLDCO",), to_int),
    ("rcrit_pblanc_de", ("RCRIT_PBLANC_DE",), to_date),
    ("rcept_bgnde", ("RCEPT_BGNDE",), to_date),
    ("rcept_endde", ("RCEPT_ENDDE",), to_date),
    ("przwner_presnatn_de", ("PRZWNER_PRESNATN_DE",), to_date),
    ("cnstrct_entrps_nm", ("CNSTRCT_ENTRPS_NM",), clean_str),
    ("mvn_prearnge_ym", ("MVN_PREARNGE_YM",), clean_str),
    ("pblanc_url", ("PBLANC_URL",), clean_str),
]

# 나머지 4종 공고는 항목이 거의 같아서 설정표 하나를 같이 쓴다
OTHER_NOTICE_SPEC = KEY_SPEC + [
    ("house_nm", ("HOUSE_NM",), clean_str),
    ("house_secd_nm", ("HOUSE_SECD_NM",), clean_str),
    ("house_dtl_secd_nm", ("HOUSE_DTL_SECD_NM", "HOUSE_DETAIL_SECD_NM"), clean_str),  # API 마다 이름이 다름
    ("subscrpt_area_nm", ("SUBSCRPT_AREA_CODE_NM",), clean_str),
    ("hssply_adres", ("HSSPLY_ADRES",), clean_str),
    ("tot_suply_hshldco", ("TOT_SUPLY_HSHLDCO",), to_int),
    ("rcrit_pblanc_de", ("RCRIT_PBLANC_DE",), to_date),
    ("rcept_bgnde", ("SUBSCRPT_RCEPT_BGNDE", "GNRL_RCEPT_BGNDE"), to_date),
    ("rcept_endde", ("SUBSCRPT_RCEPT_ENDDE", "GNRL_RCEPT_ENDDE"), to_date),
    ("przwner_presnatn_de", ("PRZWNER_PRESNATN_DE",), to_date),
    ("cntrct_cncls_bgnde", ("CNTRCT_CNCLS_BGNDE",), to_date),
    ("bsns_mby_nm", ("BSNS_MBY_NM",), clean_str),
    ("mvn_prearnge_ym", ("MVN_PREARNGE_YM",), clean_str),
    ("pblanc_url", ("PBLANC_URL",), clean_str),
]

# ── 주택형 설정표 (APT·무순위는 계산이 필요해서 아래 transform_model 함수를 따로 쓴다) ──
MODEL_KEY_SPEC = KEY_SPEC + [("model_no", ("MODEL_NO",), clean_str)]

URBTY_MODEL_SPEC = MODEL_KEY_SPEC + [
    ("tp", ("TP",), clean_str),
    ("gp", ("GP",), clean_str),
    ("excl_ar", ("EXCLUSE_AR",), to_float),
    ("suply_hshldco", ("SUPLY_HSHLDCO",), to_int),
    ("suply_amount", ("SUPLY_AMOUNT",), to_int),
    ("subscrpt_reqst_amount", ("SUBSCRPT_REQST_AMOUNT",), to_int),
]

PBLPVT_MODEL_SPEC = MODEL_KEY_SPEC + [
    ("tp", ("TP",), clean_str),
    ("gp", ("GP",), clean_str),
    ("excl_ar", ("EXCLUSE_AR",), to_float),
    ("suply_ar", ("SUPLY_AR",), to_float),
    ("cntrct_ar", ("CNTRCT_AR",), to_float),
    ("suply_hshldco", ("SUPLY_HSHLDCO",), to_int),
    ("gnsply_hshldco", ("GNSPLY_HSHLDCO",), to_int),
    ("spsply_aged_hshldco", ("SPSPLY_AGED_HSHLDCO",), to_int),
    ("spsply_new_mrrg_hshldco", ("SPSPLY_NEW_MRRG_HSHLDCO",), to_int),
    ("spsply_ygmn_hshldco", ("SPSPLY_YGMN_HSHLDCO",), to_int),
    ("suply_amount", ("SUPLY_AMOUNT",), to_int),
    ("subscrpt_reqst_amount", ("SUBSCRPT_REQST_AMOUNT",), to_int),
]


def transform_opt_model(item):
    """임의공급 주택형: 설정표로 바꾼 뒤 전용면적만 주택형 이름에서 계산"""
    row = transform_by_spec(item, MODEL_KEY_SPEC + [
        ("house_ty", ("HOUSE_TY",), clean_str),
        ("suply_hshldco", ("SUPLY_HSHLDCO",), to_int),
        ("lttot_top_amount", ("LTTOT_TOP_AMOUNT",), to_int),
    ])
    row["excl_ar"] = excl_area_from_house_ty(row["house_ty"])
    return row


def transform_model(item):
    """APT·무순위 주택형 1건 정제 + 평형/평당가 계산 + 이상값 판정"""
    house_ty = clean_str(item.get("HOUSE_TY"))           # 예: "084.9900A" (전용 84.99㎡, A타입)
    suply_ar = to_float(item.get("SUPLY_AR"))            # 공급면적 ㎡ (전용 + 주거공용)
    top_amount = to_int(item.get("LTTOT_TOP_AMOUNT"))    # 분양최고금액 (단위: 만원)
    gnrl = to_int(item.get("SUPLY_HSHLDCO")) or 0        # 일반공급 세대수 (없으면 0)
    spsply = to_int(item.get("SPSPLY_HSHLDCO")) or 0     # 특별공급 세대수

    # 금액 0 이하 = "미입력" 이므로 None 처리
    if top_amount is not None and top_amount <= 0:
        top_amount = None

    # 평형 = ㎡ / 3.3058,  평당 분양가 = 분양가 / 평형
    # `A if 조건 else B`: 조건이 참이면 A, 아니면 B (한 줄 if 문)
    suply_pyeong = round(suply_ar / PYEONG_M2, 2) if suply_ar else None
    price_per_pyeong = round(top_amount / suply_pyeong, 1) if top_amount and suply_pyeong else None

    # 분석에 써도 되는 행인지 판단 (면적과 평당가가 모두 정상 범위)
    is_valid = (
        suply_ar is not None
        and AREA_RANGE[0] <= suply_ar <= AREA_RANGE[1]
        and price_per_pyeong is not None
        and PRICE_PER_PYEONG_RANGE[0] <= price_per_pyeong <= PRICE_PER_PYEONG_RANGE[1]
    )

    return {
        "house_manage_no": clean_str(item.get("HOUSE_MANAGE_NO")),
        "pblanc_no": clean_str(item.get("PBLANC_NO")),
        "model_no": clean_str(item.get("MODEL_NO")),
        "house_ty": house_ty,
        "excl_ar": excl_area_from_house_ty(house_ty),
        "suply_ar": suply_ar,
        "suply_pyeong": suply_pyeong,
        "gnrl_hshldco": gnrl,
        "spsply_hshldco": spsply,
        "tot_hshldco": gnrl + spsply,
        "lttot_top_amount": top_amount,
        "price_per_pyeong": price_per_pyeong,
        "is_valid": is_valid,
        "raw": Jsonb(item),
    }


def transform_notices(items, spec, since=None, until=None):
    """공고 전체 변환 + 기본키 없는 행 제외 + 날짜 범위 필터 + 같은 공고 중복 제거
    → {(주택관리번호, 공고번호): 행} 딕셔너리로 돌려준다"""
    rows = {}
    for item in items:
        row = transform_by_spec(item, spec)
        if not row["house_manage_no"] or not row["pblanc_no"]:
            continue  # 기본키가 비면 DB 에 넣을 수 없음 (NOT NULL)
        # 날짜 필터: API 마다 날짜 형식이 달라서 API 조건 대신 정제 후 파이썬에서 거른다
        de = row["rcrit_pblanc_de"]
        if (since and (de is None or de < since)) or (until and (de is None or de > until)):
            continue
        # 딕셔너리 키로 (주택관리번호, 공고번호) 를 쓰면 같은 공고는 마지막 것 하나만 남는다
        rows[(row["house_manage_no"], row["pblanc_no"])] = row
    return rows


def transform_models_all(items, notices, model_fn=transform_model):
    """주택형 전체 정제. 공고 테이블에 있는 공고에 속한 주택형만 남긴다.

    notices : {(주택관리번호, 공고번호): 공고 행} 딕셔너리
              → 공고 정보(국민/민영 구분)를 보고 추가로 이상값을 판단하는 데 쓴다.
    model_fn: 주택형 1건을 바꾸는 함수 (API 마다 다름)
    """
    rows = {}
    for item in items:
        row = model_fn(item)
        key = (row["house_manage_no"], row["pblanc_no"])
        if not all(key) or not row["model_no"]:
            continue  # 기본키 누락
        if key not in notices:
            continue  # 공고가 없는 주택형 → 외래키(FOREIGN KEY) 위반이 되므로 제외
        # 국민주택인데 평당가가 상한을 넘으면 입력 오류로 표시 (is_valid 가 있는 주택형만)
        if (
            "is_valid" in row
            and notices[key].get("house_dtl_secd_nm") == "국민"
            and row["price_per_pyeong"]
            and row["price_per_pyeong"] > PUBLIC_PRICE_PER_PYEONG_MAX
        ):
            row["is_valid"] = False
        rows[key + (row["model_no"],)] = row  # 튜플 + 튜플 = 이어 붙인 튜플
    return list(rows.values())


# ──────────────────────────────────────────────
# 분양 종류 5개의 설정 (이 표만 보면 어떤 API 가 어느 테이블로 가는지 알 수 있다)
# ──────────────────────────────────────────────
DATASETS = [
    {
        "key": "apt", "label": "APT 일반분양",
        "detail_op": "getAPTLttotPblancDetail", "model_op": "getAPTLttotPblancMdl",
        "notice_table": "apt_subscription", "model_table": "apt_subscription_model",
        "notice_spec": APT_NOTICE_SPEC, "model_fn": transform_model,
    },
    {
        "key": "urbty", "label": "오피스텔·도시형·민간임대",
        "detail_op": "getUrbtyOfctlLttotPblancDetail", "model_op": "getUrbtyOfctlLttotPblancMdl",
        "notice_table": "urbty_ofctl_subscription", "model_table": "urbty_ofctl_subscription_model",
        "notice_spec": OTHER_NOTICE_SPEC,
        # lambda: 이름 없는 짧은 함수. 설정표를 정해 둔 transform_by_spec 을 만든다
        "model_fn": lambda item: transform_by_spec(item, URBTY_MODEL_SPEC),
    },
    {
        "key": "remndr", "label": "APT 무순위·잔여세대",
        "detail_op": "getRemndrLttotPblancDetail", "model_op": "getRemndrLttotPblancMdl",
        "notice_table": "remndr_subscription", "model_table": "remndr_subscription_model",
        "notice_spec": OTHER_NOTICE_SPEC, "model_fn": transform_model,   # APT 와 항목이 같음
    },
    {
        "key": "pblpvt", "label": "공공지원 민간임대",
        "detail_op": "getPblPvtRentLttotPblancDetail", "model_op": "getPblPvtRentLttotPblancMdl",
        "notice_table": "pbl_pvt_rent_subscription", "model_table": "pbl_pvt_rent_subscription_model",
        "notice_spec": OTHER_NOTICE_SPEC,
        "model_fn": lambda item: transform_by_spec(item, PBLPVT_MODEL_SPEC),
    },
    {
        "key": "opt", "label": "임의공급",
        "detail_op": "getOPTLttotPblancDetail", "model_op": "getOPTLttotPblancMdl",
        "notice_table": "opt_subscription", "model_table": "opt_subscription_model",
        "notice_spec": OTHER_NOTICE_SPEC, "model_fn": transform_opt_model,
    },
]


# ──────────────────────────────────────────────
# 3. Load : 원본 계층에 UPSERT
# ──────────────────────────────────────────────
def upsert_sql(table, columns, key_columns):
    """UPSERT SQL 을 만들어 준다.

    %(이름)s : 딕셔너리의 같은 이름 값을 넣는 자리표시자
      → 값을 SQL 문자열에 직접 붙이지 않으므로 SQL 인젝션이 일어나지 않는다.
    ON CONFLICT (기본키) DO UPDATE : 이미 있는 행이면 새 값으로 덮어쓴다 (UPSERT)
      EXCLUDED.컬럼 = "이번에 넣으려던 값"
    sql.Identifier: 테이블/컬럼 이름을 SQL 에 안전하게 넣는 도구 (따옴표 처리 자동)
    """
    others = [c for c in columns if c not in key_columns]
    return sql.SQL(
        "INSERT INTO {table} ({cols}) VALUES ({vals}) "
        "ON CONFLICT ({keys}) DO UPDATE SET {sets}, collected_at = now()"
    ).format(
        table=sql.Identifier(table),
        cols=sql.SQL(", ").join(map(sql.Identifier, columns)),
        vals=sql.SQL(", ").join(sql.Placeholder(c) for c in columns),   # Placeholder(c) → %(c)s
        keys=sql.SQL(", ").join(map(sql.Identifier, key_columns)),
        sets=sql.SQL(", ").join(
            sql.SQL("{c} = EXCLUDED.{c}").format(c=sql.Identifier(c)) for c in others
        ),
    )


def ensure_database(db_name):
    """데이터베이스가 없으면 생성한다."""
    # DB 를 만들려면 이미 존재하는 기본 DB(postgres)에 먼저 접속해야 한다.
    # autocommit=True: CREATE DATABASE 는 트랜잭션 안에서 실행할 수 없기 때문에 필요
    with psycopg.connect(**DB_CONFIG, dbname="postgres", autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)
        ).fetchone()
        if not exists:
            # DB 이름은 %s 로 넣을 수 없어서 sql.Identifier 로 안전하게 감싼다.
            conn.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(sql.Identifier(db_name)))
            print(f"데이터베이스 '{db_name}' 생성 완료")


def load_raw(conn, ds, notice_rows, model_rows):
    """분양 종류 하나의 공고·주택형을 원본 테이블에 저장"""
    with conn.cursor() as cur:
        # 공고를 먼저 넣어야 한다 (주택형이 공고를 외래키로 참조하므로)
        if notice_rows:
            cols = list(notice_rows[0].keys())
            # executemany: 같은 SQL 을 여러 값으로 한 번에 실행
            cur.executemany(upsert_sql(ds["notice_table"], cols, ["house_manage_no", "pblanc_no"]), notice_rows)
        if model_rows:
            cols = list(model_rows[0].keys())
            cur.executemany(
                upsert_sql(ds["model_table"], cols, ["house_manage_no", "pblanc_no", "model_no"]), model_rows
            )


def split_statements(text):
    """SQL 파일을 문장 단위로 나눈다 (줄 끝의 ; 기준).
    값을 %(이름)s 로 넘기는 실행 방식은 한 번에 SQL 문장 하나만 받기 때문에 나눠서 실행한다."""
    # 주석 줄(--)을 먼저 지우고, 줄 끝(또는 파일 끝)의 ; 로 자른 뒤 빈 문장은 버린다
    #   (?:\n|$) : 줄바꿈 또는 문자열의 끝. 마지막 문장 뒤에 줄바꿈이 없어도 ; 가 남지 않게 한다
    body = "\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    return [s.strip() for s in re.split(r";\s*(?:\n|$)", body) if s.strip()]


def normalize(conn):
    """원본 계층(public) → 정규화 계층(core) 다시 만들기.
    정제 기준값은 파이썬 상수를 SQL 에 넘겨서, 기준이 한 곳(이 파일)에서만 관리되게 한다."""
    conn.execute(CORE_SCHEMA_PATH.read_text(encoding="utf-8"))
    params = {
        "pyeong_m2": PYEONG_M2,
        "area_min": AREA_RANGE[0], "area_max": AREA_RANGE[1],
        "ppp_min": PRICE_PER_PYEONG_RANGE[0], "ppp_max": PRICE_PER_PYEONG_RANGE[1],
        "public_ppp_max": PUBLIC_PRICE_PER_PYEONG_MAX,
    }
    for stmt in split_statements(NORMALIZE_PATH.read_text(encoding="utf-8")):
        # 문장에 %( 자리표시자가 있을 때만 값을 넘긴다 (없는데 넘기면 % 기호를 잘못 해석할 수 있음)
        conn.execute(stmt, params if "%(" in stmt else None)

    counts = conn.execute(
        """SELECT table_name, (xpath('/row/c/text()',
                  query_to_xml(format('SELECT count(*) AS c FROM core.%I', table_name), false, true, '')))[1]::text
           FROM information_schema.tables WHERE table_schema = 'core' AND table_type = 'BASE TABLE'
           ORDER BY table_name"""
    ).fetchall()
    # 위 SQL: core 스키마의 모든 테이블 행 수를 한 번에 세는 요령 (query_to_xml 로 동적 SQL 실행)
    print("정규화(core) 완료: " + ", ".join(f"{t} {int(n):,}" for t, n in counts))


# ──────────────────────────────────────────────
# 실행
# ──────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="청약홈 분양정보(API 10개) → PostgreSQL")
    parser.add_argument("--since", type=date.fromisoformat, help="모집공고일 시작 (YYYY-MM-DD)")
    parser.add_argument("--until", type=date.fromisoformat, help="모집공고일 끝 (YYYY-MM-DD)")
    parser.add_argument("--only", help="일부 종류만: " + ",".join(d["key"] for d in DATASETS))
    parser.add_argument("--db", default=DEFAULT_DB, help=f"저장할 데이터베이스 이름 (기본: {DEFAULT_DB})")
    parser.add_argument("--reset", action="store_true", help="원본 테이블을 비우고 다시 적재")
    parser.add_argument("--normalize-only", action="store_true", help="API 호출 없이 정규화만 다시 실행")
    parser.add_argument("--dry-run", action="store_true", help="API 만 호출하고 DB 에는 저장하지 않음")
    args = parser.parse_args()

    if not args.dry_run and not DB_CONFIG["password"]:
        print("PGPASSWORD 가 없습니다. 저장소 루트의 .env 에 비밀번호를 적어주세요.")
        sys.exit(1)

    if args.normalize_only:
        with psycopg.connect(**DB_CONFIG, dbname=args.db) as conn:
            normalize(conn)
        return

    datasets = DATASETS
    if args.only:
        wanted = set(args.only.split(","))
        datasets = [d for d in DATASETS if d["key"] in wanted]

    api_key = get_api_key()

    # 1~2. Extract + Transform : 종류별로 받아서 바로 정제
    results = []
    for ds in datasets:
        notices = transform_notices(
            fetch_all(api_key, ds["detail_op"], f"{ds['label']} 공고"), ds["notice_spec"], args.since, args.until
        )
        models = transform_models_all(
            fetch_all(api_key, ds["model_op"], f"{ds['label']} 주택형"), notices, ds["model_fn"]
        )
        invalid = sum(1 for m in models if m.get("is_valid") is False)
        print(f"  → 정제: 공고 {len(notices):,}건 / 주택형 {len(models):,}건"
              + (f" (이상값 {invalid}건)" if "is_valid" in (models[0] if models else {}) else ""))
        results.append((ds, list(notices.values()), models))

    if args.dry_run:
        for ds, notices, models in results:
            print(f"\n[dry-run] {ds['label']} 첫 공고: {notices[0]['house_nm'] if notices else '-'}")
        return

    # 3. Load + 4. Normalize : 한 트랜잭션 → 중간에 실패하면 전부 취소(ROLLBACK)
    ensure_database(args.db)
    with psycopg.connect(**DB_CONFIG, dbname=args.db) as conn:
        conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))  # 원본 테이블 생성 (있으면 건너뜀)
        if args.reset:
            # TRUNCATE: 테이블의 모든 행을 한 번에 삭제. CASCADE: 참조하는 주택형 테이블도 같이 비움
            tables = sql.SQL(", ").join(sql.Identifier(ds["notice_table"]) for ds, _, _ in results)
            conn.execute(sql.SQL("TRUNCATE {} CASCADE").format(tables))
            print("기존 원본 데이터 삭제 (--reset)")
        for ds, notices, models in results:
            load_raw(conn, ds, notices, models)
        print("원본(public) 적재 완료: " + ", ".join(
            f"{ds['notice_table']} {len(n):,} / {ds['model_table']} {len(m):,}" for ds, n, m in results
        ))
        normalize(conn)


# 이 파일을 직접 실행했을 때만 main() 실행 (다른 파일에서 import 할 때는 실행 안 됨)
if __name__ == "__main__":
    main()
