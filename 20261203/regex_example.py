"""
정규표현식(Regular Expression) 예제

정규표현식: 문자열에서 "특정 패턴"을 찾거나, 검사하거나, 바꾸기 위한 작은 언어.
  예) "숫자 3개-숫자 4개-숫자 4개" 같은 전화번호 모양을 한 줄로 표현할 수 있다.

[목차]
  1. re 모듈의 기본 함수     : match / search / findall / finditer / sub / split
  2. 자주 쓰는 메타문자      : . ^ $ * + ? {} [] \\d \\w \\s |
  3. 그룹                    : ( ) 로 원하는 부분만 꺼내기, 이름 붙인 그룹
  4. 탐욕적 vs 비탐욕적      : .* 와 .*? 의 차이
  5. 플래그                  : 대소문자 무시, 여러 줄 모드
  6. compile                 : 패턴을 미리 만들어 재사용
  7. 실전 예제               : 이메일, 전화번호, 주민번호 마스킹, 날짜 형식 바꾸기
  8. 크롤링 데이터에 적용    : quotes.csv 에서 패턴 찾기

──────────────────────────────────────────────
[설치한 라이브러리]
  없음 - re, csv, pathlib 모두 파이썬 기본 내장 모듈
──────────────────────────────────────────────

실행 방법 (20261203 폴더에서):
    python regex_example.py
"""

# ── 파이썬 기본 내장 모듈 (설치 불필요) ──
import csv                # 8번 예제에서 quotes.csv 읽기
import re                 # 정규표현식 모듈 (regular expression 의 줄임말)
from pathlib import Path  # 파일 경로 다루기


def title(text):
    """예제 구분용 제목 출력"""
    print(f"\n{'=' * 10} {text} {'=' * 10}")


# ──────────────────────────────────────────────
# 1. re 모듈의 기본 함수
# ──────────────────────────────────────────────
def basic_functions():
    title("1. 기본 함수")
    text = "가격은 3000원, 할인가는 2500원 입니다."

    # 패턴 문자열 앞의 r 은 raw string(원시 문자열)
    # → "\d" 의 역슬래시를 파이썬이 먼저 해석하지 않고 그대로 정규식에 전달한다.
    #   정규표현식은 거의 항상 r"..." 로 쓰는 습관을 들이자.

    # re.match: 문자열 "맨 앞"에서부터 패턴이 맞는지 확인 (중간에 있으면 못 찾음)
    print("match  :", re.match(r"\d+", text))         # 맨 앞이 '가' 라서 None
    print("match  :", re.match(r"가격", text).group())  # .group(): 찾은 문자열 꺼내기

    # re.search: 문자열 "전체"에서 처음 맞는 것 하나 찾기
    m = re.search(r"\d+", text)                        # \d+ : 숫자가 1개 이상 연속
    print("search :", m.group(), "/ 위치:", m.span())   # span(): (시작, 끝) 위치

    # re.findall: 맞는 것을 "전부" 리스트로 반환 ← 가장 많이 쓰는 함수
    print("findall:", re.findall(r"\d+", text))

    # re.finditer: findall 과 같지만, 위치 정보까지 담은 Match 객체를 하나씩 돌려줌
    for m in re.finditer(r"\d+", text):
        print(f"finditer: '{m.group()}' 위치 {m.start()}~{m.end()}")

    # re.sub(패턴, 바꿀 문자열, 원본): 찾아서 바꾸기
    print("sub    :", re.sub(r"\d+", "***", text))

    # re.split: 패턴을 기준으로 자르기 (str.split 보다 여러 구분자를 한 번에 처리 가능)
    print("split  :", re.split(r"[,;/ ]+", "사과, 배;포도 / 귤"))  # 쉼표, 세미콜론, 슬래시, 공백


# ──────────────────────────────────────────────
# 2. 자주 쓰는 메타문자 (특별한 의미를 가진 문자)
# ──────────────────────────────────────────────
def metacharacters():
    title("2. 메타문자")

    # (패턴, 설명, 테스트 문자열) 목록을 만들고 반복문으로 한 번에 실행
    examples = [
        (r"a.c",        ".  : 아무 문자 1개 (줄바꿈 제외)",       "abc a1c ac a-c"),
        (r"^Hello",     "^  : 문자열의 시작",                     "Hello World Hello"),
        (r"World$",     "$  : 문자열의 끝",                       "Hello World"),
        (r"ab*",        "*  : 앞 문자가 0개 이상",                "a ab abbb"),
        (r"ab+",        "+  : 앞 문자가 1개 이상",                "a ab abbb"),
        (r"colou?r",    "?  : 앞 문자가 있어도 되고 없어도 됨",   "color colour"),
        (r"\d{3}",      "{n}: 정확히 n번 반복",                   "1 12 123 1234"),
        (r"\d{2,3}",    "{m,n}: m~n번 반복",                      "1 12 123 1234"),
        (r"[aeiou]",    "[] : 괄호 안 문자 중 하나",              "regex"),
        (r"[^0-9 ]+",   "[^]: 괄호 안 문자를 '제외한' 것",        "abc 123 def"),
        (r"[가-힣]+",   "[가-힣]: 한글 한 글자 (범위 지정)",      "Hello 안녕 123 세상"),
        (r"\d+",        "\\d : 숫자 [0-9]",                       "방 3개, 화장실 2개"),
        (r"\w+",        "\\w : 글자/숫자/밑줄 (한글 포함)",        "user_01 님 hi!"),
        (r"\s+",        "\\s : 공백 문자 (스페이스, 탭, 줄바꿈)",  "a  b\tc"),
        (r"cat|dog",    "|  : 또는(OR)",                          "cat dog bird"),
        (r"\.",         "\\. : 메타문자를 '글자 그대로' 쓰려면 \\ 붙이기", "a.b.c"),
    ]
    for pattern, desc, sample in examples:
        # :<12 → 왼쪽 정렬로 12칸 확보 (출력 줄 맞추기용)
        print(f"{pattern:<12} {desc:<35} {sample!r:<22} → {re.findall(pattern, sample)}")


# ──────────────────────────────────────────────
# 3. 그룹: ( ) 로 감싼 부분만 따로 꺼내기
# ──────────────────────────────────────────────
def groups():
    title("3. 그룹")
    date = "작성일: 2026-12-03"

    # 괄호마다 번호가 붙는다: group(1), group(2), group(3)
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", date)
    print("전체   :", m.group(0))          # group(0) = 패턴 전체
    print("년/월/일:", m.group(1), m.group(2), m.group(3))
    print("groups :", m.groups())          # 모든 그룹을 튜플로

    # 이름 붙인 그룹 (?P<이름>...) → 번호 대신 이름으로 꺼낼 수 있어 읽기 쉬움
    m = re.search(r"(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})", date)
    print("이름 그룹:", m.group("year"), "/ groupdict:", m.groupdict())

    # findall 에 그룹이 있으면 "그룹 부분만" 튜플로 돌려준다.
    pairs = "name=Kim, age=20, city=Seoul"
    print("findall + 그룹:", re.findall(r"(\w+)=(\w+)", pairs))
    print("→ 딕셔너리로  :", dict(re.findall(r"(\w+)=(\w+)", pairs)))

    # (?:...) : 묶기만 하고 그룹으로 저장하지 않음 (비캡처 그룹)
    print("비캡처 그룹 :", re.findall(r"(?:ha)+", "hahaha hoho ha"))


# ──────────────────────────────────────────────
# 4. 탐욕적(greedy) vs 비탐욕적(non-greedy)
# ──────────────────────────────────────────────
def greedy():
    title("4. 탐욕적 vs 비탐욕적")
    html = "<b>굵게</b> 그리고 <i>기울임</i>"

    # .* 는 "최대한 길게" 잡는다 → 첫 < 부터 마지막 > 까지 한 덩어리
    print("탐욕적  <.*> :", re.findall(r"<.*>", html))
    # .*? 처럼 뒤에 ? 를 붙이면 "최대한 짧게" 잡는다 → 태그 하나씩
    print("비탐욕적 <.*?>:", re.findall(r"<.*?>", html))
    # 응용: 태그를 전부 지우고 글자만 남기기
    print("태그 제거     :", re.sub(r"<.*?>", "", html))


# ──────────────────────────────────────────────
# 5. 플래그: 검색 방식을 바꾸는 옵션
# ──────────────────────────────────────────────
def flags():
    title("5. 플래그")
    text = "Python\npython\nPYTHON"

    # re.IGNORECASE (re.I): 대소문자 구분 안 함
    print("IGNORECASE:", re.findall(r"python", text, re.IGNORECASE))

    # re.MULTILINE (re.M): ^ 와 $ 가 "각 줄"의 시작/끝에도 맞게 됨
    print("기본      ^:", re.findall(r"^\w+", text))               # 전체 문자열의 시작만
    print("MULTILINE ^:", re.findall(r"^\w+", text, re.MULTILINE))  # 줄마다

    # 플래그 여러 개는 | 로 합친다.
    print("I | M     :", re.findall(r"^python$", text, re.I | re.M))


# ──────────────────────────────────────────────
# 6. compile: 같은 패턴을 여러 번 쓸 때 미리 만들어 두기
# ──────────────────────────────────────────────
def compiled():
    title("6. compile")
    # re.compile 로 패턴 객체를 만들면, 매번 패턴을 해석하지 않아 반복 사용 시 효율적
    # re.VERBOSE (re.X): 패턴 안에 공백/줄바꿈/주석(#)을 넣을 수 있어 긴 패턴도 읽기 쉬움
    price = re.compile(r"""
        (?P<amount>[\d,]+)   # 숫자와 쉼표 (예: 12,000)
        \s*                  # 공백이 있어도 되고 없어도 됨
        원                   # '원' 글자
    """, re.VERBOSE)

    for s in ["커피 4,500원", "케이크 12,000 원", "가격 미정"]:
        m = price.search(s)  # 패턴 객체에서 바로 search / findall 등을 호출
        if m:
            # 쉼표를 지우고 int 로 바꾸면 계산 가능한 숫자가 된다.
            print(f"{s:<15} → {int(m.group('amount').replace(',', ''))}")
        else:
            print(f"{s:<15} → 가격 없음")


# ──────────────────────────────────────────────
# 7. 실전 예제
# ──────────────────────────────────────────────
def practical():
    title("7. 실전 예제")

    # (1) 이메일 형식 검사
    # re.fullmatch: 문자열 "전체"가 패턴과 정확히 일치해야 함 → 입력값 검증에 사용
    email = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
    for e in ["user@example.com", "kim.01@mail.co.kr", "wrong@", "no-at-sign.com"]:
        print(f"이메일 {e:<20} → {'올바름' if email.fullmatch(e) else '형식 오류'}")

    # (2) 휴대폰 번호 찾기: 하이픈(-)이 있어도, 없어도, 공백이어도 찾기
    text = "연락처: 010-1234-5678, 01098765432, 010 1111 2222"
    phone = re.compile(r"01[016789][-\s]?\d{3,4}[-\s]?\d{4}")
    print("\n휴대폰 번호 :", phone.findall(text))

    # (3) 개인정보 마스킹: 그룹 + sub 의 \1 (첫 번째 그룹을 그대로 다시 넣기)
    # 주민번호 뒷자리 중 첫 숫자(성별)만 남기고 나머지를 * 로 가림
    jumin = "주민번호: 990101-1234567"
    print("마스킹      :", re.sub(r"(\d{6})-(\d)\d{6}", r"\1-\2******", jumin))

    # (4) 날짜 형식 바꾸기: 2026/12/03 → 2026년 12월 03일
    # sub 에 이름 그룹을 쓸 때는 \g<이름>
    print("날짜 변환   :", re.sub(r"(?P<y>\d{4})/(?P<m>\d{2})/(?P<d>\d{2})",
                                 r"\g<y>년 \g<m>월 \g<d>일", "마감: 2026/12/03"))

    # (5) 여러 개의 공백을 하나로 정리 (크롤링 데이터 정리에 자주 사용)
    messy = "  너무    많은   공백이\t\t들어간   문장  "
    print("공백 정리   :", repr(re.sub(r"\s+", " ", messy).strip()))

    # (6) sub 에 "함수"를 넘기면, 찾은 값마다 함수 결과로 바꿔줌
    # lambda m: ... → 찾은 Match 객체 m 을 받아서 바꿀 문자열을 돌려주는 짧은 함수
    print("숫자 2배    :", re.sub(r"\d+", lambda m: str(int(m.group()) * 2), "사과 3개, 배 5개"))


# ──────────────────────────────────────────────
# 8. 크롤링한 데이터(quotes.csv)에 정규표현식 적용
# ──────────────────────────────────────────────
def with_crawled_data():
    title("8. quotes.csv 에 적용")
    path = Path(__file__).resolve().parent / "quotes.csv"
    if not path.exists():
        print("quotes.csv 가 없습니다. 먼저 crawling.py 를 실행하세요.")
        return

    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    # (1) 명언 앞뒤의 특수 따옴표(“ ”) 제거
    #     ^[“"] : 맨 앞의 따옴표 / [”"]$ : 맨 뒤의 따옴표 / | : 둘 중 하나
    first = rows[0]["text"]
    print("따옴표 제거 전:", first[:40])
    print("따옴표 제거 후:", re.sub(r'^[“"]|[”"]$', "", first)[:40])

    # (2) 'love' 라는 "단어"가 들어간 명언 개수 (lovely, beloved 는 제외)
    #     \b : 단어의 경계 → 단어 전체가 정확히 love 인 경우만 찾음
    love = re.compile(r"\blove\b", re.IGNORECASE)
    hits = [r for r in rows if love.search(r["text"])]
    print(f"\n'love' 단어가 들어간 명언: {len(hits)}개")

    # (3) author_url 에서 작가 ID 부분만 추출
    #     https://quotes.toscrape.com/author/Albert-Einstein → Albert-Einstein
    ids = {re.search(r"/author/([^/]+)", r["author_url"]).group(1) for r in rows}
    print(f"작가 ID {len(ids)}개 중 예시:", sorted(ids)[:3])

    # (4) 이름에 마침표(.)가 들어간 작가 (예: J.K. Rowling) → \. 로 '진짜 마침표' 찾기
    dotted = sorted({r["author"] for r in rows if re.search(r"\.", r["author"])})
    print("이름에 마침표가 있는 작가:", dotted)

    # (5) 10단어 이하의 짧은 명언 찾기: \S+ (공백이 아닌 덩어리) = 단어 하나로 계산
    short = [r["text"] for r in rows if len(re.findall(r"\S+", r["text"])) <= 10]
    print(f"\n10단어 이하 짧은 명언 {len(short)}개, 예시:")
    for t in short[:3]:
        print("  ", t)


# 이 파일을 직접 실행했을 때만 아래 예제들이 순서대로 실행됨
if __name__ == "__main__":
    basic_functions()
    metacharacters()
    groups()
    greedy()
    flags()
    compiled()
    practical()
    with_crawled_data()
