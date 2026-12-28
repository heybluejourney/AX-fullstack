"""
quotes.toscrape.com 크롤러

모든 페이지를 순회하며 명언(quote), 작가(author), 태그(tags)를 수집하고
CSV / JSON 파일로 저장합니다.

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install requests beautifulsoup4

  - requests (2.34.2)
      웹 서버에 HTTP 요청을 보내고 응답(HTML)을 받아오는 라이브러리.
      브라우저가 주소창에 URL을 입력해 페이지를 받아오는 일을 코드로 대신한다.

  - beautifulsoup4 (4.15.0)  → 코드에서는 `bs4` 라는 이름으로 import
      받아온 HTML 문자열을 분석(파싱)해서, 원하는 태그/클래스를
      쉽게 찾아 텍스트를 꺼낼 수 있게 해주는 라이브러리.

  ※ csv, json, time, urllib 은 파이썬 기본 내장 모듈이라 설치가 필요 없다.
──────────────────────────────────────────────
"""

# ── 파이썬 기본 내장 모듈 (설치 불필요) ──
import csv                        # CSV(엑셀에서 열 수 있는 표 형식) 파일 저장용
import json                       # JSON(데이터 교환용 텍스트 형식) 파일 저장용
import time                       # time.sleep() 으로 요청 사이에 잠깐 쉬기 위해 사용
from urllib.parse import urljoin  # "/page/2/" 같은 상대 주소를 전체 URL로 합쳐주는 함수

# ── 외부 라이브러리 (pip install 필요) ──
import requests                   # 웹 페이지 요청
from bs4 import BeautifulSoup     # HTML 파싱

# 크롤링할 사이트의 기본 주소
BASE_URL = "https://quotes.toscrape.com"

# User-Agent: "누가 요청을 보냈는지" 서버에 알려주는 정보.
# 일부 사이트는 이 값이 없으면 봇으로 판단해 차단하기 때문에 넣어준다.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; quotes-crawler/1.0)"}


def parse_page(html: str):
    """한 페이지의 HTML에서 명언 목록과 다음 페이지 URL을 추출"""

    # HTML 문자열을 BeautifulSoup 객체로 변환 → 이제 태그를 검색할 수 있다.
    # "html.parser" 는 파이썬에 기본 포함된 HTML 해석기
    soup = BeautifulSoup(html, "html.parser")
    quotes = []  # 이 페이지에서 찾은 명언들을 담을 리스트

    # select("CSS 선택자") : 조건에 맞는 태그를 "전부" 리스트로 반환
    # "div.quote" → class가 quote 인 <div> 태그 (명언 1개를 감싸는 박스)
    for q in soup.select("div.quote"):
        quotes.append({
            # select_one(): 조건에 맞는 태그 "하나"만 반환
            # get_text(strip=True): 태그 안의 글자만 꺼내고 앞뒤 공백 제거
            "text": q.select_one("span.text").get_text(strip=True),
            "author": q.select_one("small.author").get_text(strip=True),
            # ["href"] 로 <a> 태그의 링크 주소(속성값)를 가져온 뒤 전체 URL로 변환
            "author_url": urljoin(BASE_URL, q.select_one("span a")["href"]),
            # 태그는 여러 개이므로 select() 로 모두 찾고, 리스트 컴프리헨션으로 글자만 모음
            "tags": [t.get_text(strip=True) for t in q.select("div.tags a.tag")],
        })

    # 페이지 하단의 "Next →" 버튼 찾기 (<li class="next"><a href="/page/2/">)
    next_link = soup.select_one("li.next a")
    # 버튼이 있으면 다음 페이지 URL, 없으면(마지막 페이지) None
    next_url = urljoin(BASE_URL, next_link["href"]) if next_link else None
    return quotes, next_url


def crawl(start_url: str = BASE_URL, delay: float = 0.5):
    """첫 페이지부터 '다음' 버튼이 없을 때까지 모든 페이지 크롤링"""
    all_quotes = []   # 전체 페이지의 명언을 모을 리스트
    url = start_url   # 현재 요청할 페이지 주소
    page = 1          # 진행 상황 출력용 페이지 번호

    # Session: 같은 사이트에 여러 번 요청할 때 연결을 재사용해서 더 빠르고 효율적
    # with 문을 쓰면 블록이 끝날 때 자동으로 연결을 닫아준다.
    with requests.Session() as session:
        session.headers.update(HEADERS)  # 모든 요청에 User-Agent 헤더 적용

        # url 이 None 이 되면(= 다음 페이지 없음) 반복 종료
        while url:
            print(f"[{page}] 크롤링 중: {url}")

            # GET 요청으로 페이지 받아오기. timeout=10 → 10초 안에 응답 없으면 에러
            res = session.get(url, timeout=10)
            # 응답 코드가 404, 500 같은 에러면 예외를 발생시켜 문제를 바로 알 수 있게 함
            res.raise_for_status()

            # res.text : 받아온 HTML 문자열 → 파싱해서 명언 목록과 다음 URL 얻기
            quotes, url = parse_page(res.text)
            all_quotes.extend(quotes)  # extend: 리스트 안의 요소들을 하나씩 추가

            page += 1
            time.sleep(delay)  # 서버 부담을 줄이기 위해 요청 사이에 잠깐 쉬기 (크롤링 예절)

    return all_quotes


def save_csv(quotes, path="quotes.csv"):
    """수집한 데이터를 CSV 파일로 저장"""
    # encoding="utf-8-sig": 엑셀에서 열어도 한글/특수문자가 깨지지 않게 하는 인코딩
    # newline="": 윈도우에서 줄 사이에 빈 줄이 생기는 문제 방지
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        # DictWriter: 딕셔너리를 CSV 한 줄로 바로 써주는 도구
        writer = csv.DictWriter(f, fieldnames=["text", "author", "author_url", "tags"])
        writer.writeheader()  # 첫 줄에 컬럼 이름(헤더) 쓰기
        for q in quotes:
            # tags 는 리스트라서 CSV 한 칸에 넣기 위해 "a, b, c" 형태의 문자열로 변환
            writer.writerow({**q, "tags": ", ".join(q["tags"])})


def save_json(quotes, path="quotes.json"):
    """수집한 데이터를 JSON 파일로 저장"""
    with open(path, "w", encoding="utf-8") as f:
        # ensure_ascii=False: 한글 등을 \uXXXX 로 바꾸지 않고 그대로 저장
        # indent=2: 사람이 읽기 좋게 들여쓰기
        json.dump(quotes, f, ensure_ascii=False, indent=2)


# 이 파일을 직접 실행했을 때만 아래 코드가 동작
# (다른 파일에서 import 할 때는 실행되지 않음)
if __name__ == "__main__":
    data = crawl()
    print(f"\n총 {len(data)}개의 명언을 수집했습니다.")

    save_csv(data)
    save_json(data)
    print("quotes.csv, quotes.json 파일로 저장 완료")

    # 미리보기: 앞에서 3개만 출력
    for q in data[:3]:
        print(f"\n{q['text']}\n  - {q['author']} | tags: {', '.join(q['tags'])}")
