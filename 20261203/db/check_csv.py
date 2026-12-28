"""
CSV 데이터 검사 스크립트 (PostgreSQL 적재 전 품질 점검)

크롤링으로 만든 *.csv 파일을 DB에 넣기 전에, 문제가 될 만한 데이터가 없는지
항목별로 검사하고 결과를 출력합니다.
DB에 잘못된 데이터가 한 번 들어가면 고치기 번거롭기 때문에, 넣기 "전에" 확인하는 것이 중요합니다.

[검사 항목]
  1. 파일 구조   : 파일 존재, 인코딩(UTF-8), 헤더(컬럼 이름), 행마다 컬럼 개수
  2. 필수값      : text, author 가 비어있지 않은지 (NOT NULL 제약조건 대비)
  3. 공백        : 값 앞뒤에 불필요한 공백이 있는지
  4. 금지 문자   : NUL(\\x00) 문자 → PostgreSQL 은 문자열에 NUL 을 저장할 수 없음
                   기타 제어문자(줄바꿈/탭 제외)
  5. 중복        : 완전히 같은 행, 같은 명언(text) 중복 → PRIMARY KEY / UNIQUE 위반 대비
  6. 길이        : 컬럼별 최대 길이 → 컬럼 타입(VARCHAR(n) / TEXT) 결정 근거
  7. URL 형식    : author_url 이 올바른 주소 형식인지
  8. 태그 형식   : 빈 태그, 공백 포함 태그, 대문자 섞임 등
  9. 일관성      : 같은 작가 → 항상 같은 author_url 인지 (작가 테이블 분리 시 충돌 방지)
 10. 파일 간 비교: 여러 CSV 의 내용이 같은지 → 어떤 파일을 적재할지 결정

──────────────────────────────────────────────
[설치한 라이브러리]
  없음 - csv, io, re, sys, pathlib, collections 모두 파이썬 기본 내장 모듈
──────────────────────────────────────────────

실행 방법 (20261203 폴더에서):
    python db/check_csv.py
"""

# ── 파이썬 기본 내장 모듈 (설치 불필요) ──
import csv                       # CSV 파일 읽기
import io                        # 문자열을 파일처럼 다루기 (io.StringIO)
import re                        # 정규표현식: 문자열 "패턴" 검사 (URL 형식, 제어문자 찾기 등)
import sys                       # 프로그램 종료 코드 지정 (sys.exit)
from collections import Counter  # 값별 개수를 세어주는 딕셔너리 (중복 찾기에 편리)
from pathlib import Path         # 파일 경로를 운영체제 상관없이 다루는 도구

# 이 스크립트 위치(db/) 기준으로 한 단계 위 = 20261203 폴더
BASE_DIR = Path(__file__).resolve().parent.parent

# rglob("*.csv"): 하위 폴더까지 모두 뒤져서 .csv 파일을 찾음
CSV_FILES = sorted(BASE_DIR.rglob("*.csv"))

# 각 컬럼에 기대하는 이름 (author_url 은 selenium 버전 CSV 에는 없음)
REQUIRED_COLUMNS = {"text", "author", "tags"}
OPTIONAL_COLUMNS = {"author_url"}

# 정규표현식 패턴 미리 준비 (re.compile: 패턴을 한 번만 해석해 두고 재사용 → 빠름)
# [\x00-\x08\x0b\x0c\x0e-\x1f\x7f] : 줄바꿈(\n=\x0a), 탭(\t=\x09), \r(\x0d) 을 제외한 제어문자
CONTROL_CHAR = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
AUTHOR_URL = re.compile(r"^https://quotes\.toscrape\.com/author/[A-Za-z0-9\-]+/?$")


class Report:
    """검사 결과(통과/경고/오류)를 모아서 보기 좋게 출력하는 도우미 클래스"""

    def __init__(self):
        self.errors = 0    # 반드시 고쳐야 하는 문제 개수
        self.warnings = 0  # 확인이 필요한 문제 개수

    def ok(self, msg):
        print(f"  [OK]    {msg}")

    def warn(self, msg):
        self.warnings += 1
        print(f"  [WARN]  {msg}")

    def error(self, msg):
        self.errors += 1
        print(f"  [ERROR] {msg}")


def read_csv(path: Path, report: Report):
    """[검사 1] 파일 구조 검사 후, 행 목록(딕셔너리 리스트)을 반환"""
    raw = path.read_bytes()  # 인코딩 검사를 위해 먼저 '바이트' 그대로 읽음

    # BOM: 파일 맨 앞에 붙는 "이 파일은 UTF-8" 표시(EF BB BF). 엑셀 호환용으로 붙여 저장했다.
    if raw.startswith(b"\xef\xbb\xbf"):
        report.ok("인코딩: UTF-8 (BOM 포함 → utf-8-sig 로 읽으면 자동 제거)")
    try:
        # utf-8-sig: BOM 이 있으면 떼고, 없어도 일반 UTF-8 로 읽어주는 인코딩
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        report.error(f"UTF-8 로 읽을 수 없음: {e}")
        return [], []

    # csv.reader: 쉼표/따옴표 규칙에 맞게 한 줄씩 리스트로 나눠줌
    # io.StringIO: 문자열을 "파일처럼" 읽을 수 있게 감싸줌
    # (splitlines() 로 자르면 따옴표 안에 줄바꿈이 있는 값이 깨지므로 사용하지 않음)
    rows = list(csv.reader(io.StringIO(content, newline="")))
    if not rows:
        report.error("빈 파일")
        return [], []

    header, body = rows[0], rows[1:]

    # 헤더 검사: 필수 컬럼이 다 있는지, 모르는 컬럼이 있는지
    missing = REQUIRED_COLUMNS - set(header)        # 집합 차집합: 있어야 하는데 없는 것
    unknown = set(header) - REQUIRED_COLUMNS - OPTIONAL_COLUMNS
    if missing:
        report.error(f"필수 컬럼 없음: {missing}")
    if unknown:
        report.warn(f"알 수 없는 컬럼: {unknown}")
    if not missing and not unknown:
        report.ok(f"헤더: {header}")

    # 행마다 컬럼 개수가 헤더와 같은지 (쉼표/따옴표가 잘못 들어가면 개수가 달라짐)
    # enumerate(body, start=2): 헤더가 1번째 줄이므로 데이터는 2번째 줄부터 번호 매기기
    bad = [i for i, r in enumerate(body, start=2) if len(r) != len(header)]
    if bad:
        report.error(f"컬럼 개수가 맞지 않는 줄: {bad[:10]}")
    else:
        report.ok(f"행 수: {len(body)}개, 모든 행의 컬럼 개수 일치")

    # zip(header, r): ["text","author"] + ["명언","작가"] → {"text":"명언","author":"작가"}
    records = [dict(zip(header, r)) for r in body if len(r) == len(header)]
    return header, records


def check_values(records, header, report: Report):
    """[검사 2~4, 6] 필수값, 공백, 금지 문자, 길이"""
    for col in header:
        values = [r[col] for r in records]

        # 2. 필수값 (tags 는 태그 없는 명언이 있을 수 있어서 빈 값 허용)
        empty = sum(1 for v in values if v.strip() == "")
        if empty and col != "tags":
            report.error(f"[{col}] 빈 값 {empty}개")
        elif empty:
            report.warn(f"[{col}] 빈 값 {empty}개 (태그 없는 명언 - 허용 가능)")

        # 3. 앞뒤 공백: 원래 값과 strip() 한 값이 다르면 공백이 있다는 뜻
        spaced = sum(1 for v in values if v != v.strip())
        if spaced:
            report.warn(f"[{col}] 앞뒤 공백 {spaced}개 → 적재 시 strip() 필요")

        # 4. 금지 문자
        nul = sum(1 for v in values if "\x00" in v)
        ctrl = sum(1 for v in values if CONTROL_CHAR.search(v))
        if nul:
            report.error(f"[{col}] NUL 문자 {nul}개 → PostgreSQL 저장 불가")
        if ctrl:
            report.warn(f"[{col}] 제어문자 포함 {ctrl}개")

        # 6. 길이 → DB 컬럼 타입 정하는 근거
        max_len = max((len(v) for v in values), default=0)
        report.ok(f"[{col}] 빈값 {empty} / 공백 {spaced} / 제어문자 {ctrl} / 최대 길이 {max_len}자")


def check_duplicates(records, report: Report):
    """[검사 5] 중복 행 / 중복 명언"""
    # 딕셔너리는 Counter 의 키로 쓸 수 없으므로 tuple(값들) 로 바꿔서 셈
    row_count = Counter(tuple(r.values()) for r in records)
    dup_rows = {k: c for k, c in row_count.items() if c > 1}

    text_count = Counter(r["text"].strip() for r in records)
    dup_texts = {k: c for k, c in text_count.items() if c > 1}

    if dup_rows:
        report.warn(f"완전히 같은 행 {len(dup_rows)}종류 → 적재 시 한 번만 넣기")
    if dup_texts:
        report.warn(f"같은 명언(text) {len(dup_texts)}종류 → UNIQUE 제약 시 충돌")
        for t, c in list(dup_texts.items())[:3]:
            print(f"           ({c}회) {t[:60]}...")
    if not dup_rows and not dup_texts:
        report.ok("중복 없음 (text 를 UNIQUE 키로 사용 가능)")


def check_urls(records, header, report: Report):
    """[검사 7, 9] URL 형식, 작가-URL 일관성"""
    if "author_url" not in header:
        report.warn("author_url 컬럼 없음 → authors 테이블의 URL 은 비워두거나 다른 파일에서 보충")
        return

    bad = [r["author_url"] for r in records if not AUTHOR_URL.match(r["author_url"].strip())]
    if bad:
        report.error(f"URL 형식 오류 {len(bad)}개: {bad[:3]}")
    else:
        report.ok("author_url 형식 모두 정상")

    # 9. 작가 이름 1개 → URL 1개 이어야 함. setdefault: 키가 없으면 빈 set 을 만들어 줌
    urls_by_author = {}
    for r in records:
        urls_by_author.setdefault(r["author"].strip(), set()).add(r["author_url"].strip())
    conflict = {a: u for a, u in urls_by_author.items() if len(u) > 1}
    if conflict:
        report.error(f"한 작가에 URL 여러 개: {conflict}")
    else:
        report.ok(f"작가 {len(urls_by_author)}명, 작가-URL 1:1 대응")


def check_tags(records, report: Report):
    """[검사 8] 태그 형식"""
    all_tags = []
    for r in records:
        # "a, b, c" → ["a", "b", "c"]  (빈 문자열이면 빈 리스트)
        tags = [t for t in r["tags"].split(",")] if r["tags"].strip() else []
        all_tags.extend(tags)

    stripped = [t.strip() for t in all_tags]
    empty = sum(1 for t in stripped if t == "")              # "a,,b" 처럼 쉼표 사이가 빈 경우
    inner_space = sum(1 for t in stripped if " " in t)       # 태그 안에 공백
    upper = sum(1 for t in stripped if t != t.lower())       # 대문자 섞인 태그

    if empty:
        report.error(f"빈 태그 {empty}개")
    if inner_space:
        report.warn(f"공백이 들어간 태그 {inner_space}개")
    if upper:
        report.warn(f"대문자가 섞인 태그 {upper}개 → 소문자로 통일할지 결정 필요")
    report.ok(f"태그 총 {len(stripped)}개 사용, 고유 태그 {len(set(stripped))}종류")


def compare_files(datasets, report: Report):
    """[검사 10] 파일 간 내용 비교 (text 기준)"""
    names = list(datasets)
    base_name = names[0]
    base = {r["text"].strip() for r in datasets[base_name]}
    for other in names[1:]:
        cur = {r["text"].strip() for r in datasets[other]}
        if cur == base:
            report.ok(f"{other} == {base_name} (명언 {len(cur)}개 동일)")
        else:
            report.warn(f"{other} vs {base_name}: "
                        f"{len(cur - base)}개만 {other}에, {len(base - cur)}개만 {base_name}에 있음")


def main():
    report = Report()
    datasets = {}  # {파일 이름: 행 목록} → 마지막에 파일끼리 비교할 때 사용

    if not CSV_FILES:
        print("CSV 파일을 찾지 못했습니다.")
        sys.exit(1)

    for path in CSV_FILES:
        name = path.relative_to(BASE_DIR).as_posix()  # 보기 좋게 상대 경로로 표시
        print(f"\n===== {name} =====")
        header, records = read_csv(path, report)
        if not records:
            continue
        check_values(records, header, report)
        check_duplicates(records, report)
        check_urls(records, header, report)
        check_tags(records, report)
        datasets[name] = records

    if len(datasets) > 1:
        print("\n===== 파일 간 비교 =====")
        compare_files(datasets, report)

    print(f"\n결과: 오류 {report.errors}개, 경고 {report.warnings}개")
    # 종료 코드 0 = 성공, 1 = 실패 (다른 프로그램이 결과를 판단할 때 사용)
    sys.exit(1 if report.errors else 0)


if __name__ == "__main__":
    main()
