# 2026-12-03 - 웹 크롤링 (requests · bs4 · selenium) → PostgreSQL 적재

오늘은 **웹 크롤링**을 배웠습니다.
연습용 사이트 [quotes.toscrape.com](https://quotes.toscrape.com) 에서 명언(quote), 작가(author), 태그(tags)를 수집하고,
수집한 데이터를 검사한 뒤 **PostgreSQL** 에 저장했습니다.

```
[웹 페이지] ──(requests / selenium)──▶ [HTML] ──(bs4 / selenium)──▶ [CSV, JSON] ──(검사)──▶ [PostgreSQL]
```

---

## 📁 폴더 구조

| 파일 | 내용 |
|------|------|
| [crawling.py](crawling.py) | **requests + bs4** 로 모든 페이지 크롤링 → `quotes.csv`, `quotes.json` 저장 |
| [selenium/crawling_bot.py](selenium/crawling_bot.py) | **selenium** 으로 JavaScript 페이지 크롤링 → `quotes_selenium.csv` 저장 |
| [db/check_csv.py](db/check_csv.py) | DB 에 넣기 전 CSV 데이터 품질 검사 |
| [db/schema.sql](db/schema.sql) | PostgreSQL 테이블 설계 (4개 테이블, 정규화) |
| [db/load_to_db.py](db/load_to_db.py) | CSV → PostgreSQL 적재 (psycopg) |
| [regex_example.py](regex_example.py) | (보충) 정규표현식 예제 |
| `quotes.csv` / `quotes.json` | 크롤링 결과 (명언 100개 / 작가 50명 / 태그 137종류) |

---

## 1. 크롤링이란?

**크롤링(Crawling)** : 프로그램이 웹 페이지를 자동으로 방문해서 원하는 데이터를 꺼내 오는 것.

크롤링은 크게 두 단계입니다.

1. **요청(Request)** : 서버에 페이지를 달라고 요청해서 HTML 을 받아온다.
2. **파싱(Parsing)** : 받은 HTML 에서 원하는 부분(태그, 클래스)만 골라 텍스트를 꺼낸다.

### 크롤링 예절 🙇

- 요청 사이에 `time.sleep()` 으로 잠깐 쉬기 → 서버 부담 줄이기
- `User-Agent` 헤더 넣기 → 누가 요청하는지 알리기 (없으면 봇으로 차단되기도 함)
- 사이트의 `robots.txt`, 이용약관 확인하기

---

## 2. requests + BeautifulSoup (bs4)

```bash
pip install requests beautifulsoup4
```

| 라이브러리 | 역할 |
|-----------|------|
| **requests** | 웹 서버에 HTTP 요청을 보내고 HTML 을 받아온다 (브라우저 주소창 역할) |
| **beautifulsoup4** (`bs4`) | 받아온 HTML 문자열을 분석해서 원하는 태그를 쉽게 찾게 해준다 |

### 2-1. 페이지 요청 (requests)

```python
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; quotes-crawler/1.0)"}

with requests.Session() as session:      # Session: 연결 재사용 → 여러 번 요청할 때 효율적
    session.headers.update(HEADERS)
    res = session.get(url, timeout=10)   # timeout=10 : 10초 안에 응답 없으면 에러
    res.raise_for_status()               # 404, 500 등 에러 응답이면 예외 발생
    html = res.text                      # 받아온 HTML 문자열
```

### 2-2. HTML 파싱 (bs4)

```python
from bs4 import BeautifulSoup

soup = BeautifulSoup(html, "html.parser")   # HTML → 검색 가능한 객체로 변환

for q in soup.select("div.quote"):          # select()     : 조건에 맞는 태그 "전부" (리스트)
    text   = q.select_one("span.text").get_text(strip=True)   # select_one(): "하나"만
    author = q.select_one("small.author").get_text(strip=True)
    link   = q.select_one("span a")["href"]                    # ["속성명"] 으로 속성값 꺼내기
    tags   = [t.get_text(strip=True) for t in q.select("div.tags a.tag")]
```

| 메서드 | 설명 |
|--------|------|
| `select("CSS선택자")` | 조건에 맞는 태그를 **모두** 리스트로 반환 |
| `select_one("CSS선택자")` | 조건에 맞는 태그 **하나** 반환 (없으면 `None`) |
| `get_text(strip=True)` | 태그 안의 글자만 꺼내고 앞뒤 공백 제거 |
| `태그["href"]` | 태그의 속성값 가져오기 |

**CSS 선택자 읽는 법**

| 선택자 | 의미 |
|--------|------|
| `div.quote` | class 가 `quote` 인 `<div>` |
| `span a` | `<span>` **안에 있는** `<a>` |
| `li.next a` | class 가 `next` 인 `<li>` 안의 `<a>` ("Next →" 버튼) |

### 2-3. 여러 페이지 순회

"Next →" 버튼이 있으면 그 링크로 이동, **없으면 마지막 페이지**이므로 종료합니다.

```python
next_link = soup.select_one("li.next a")
next_url = urljoin(BASE_URL, next_link["href"]) if next_link else None   # 상대주소 → 전체 URL
```

### 2-4. 파일로 저장

```python
# CSV : encoding="utf-8-sig" → 엑셀에서 열어도 글자 안 깨짐 / newline="" → 빈 줄 생김 방지
with open("quotes.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=["text", "author", "author_url", "tags"])
    writer.writeheader()
    for q in quotes:
        writer.writerow({**q, "tags": ", ".join(q["tags"])})   # 리스트 → "a, b, c" 문자열

# JSON : ensure_ascii=False → 한글 그대로 저장 / indent=2 → 보기 좋게 들여쓰기
json.dump(quotes, f, ensure_ascii=False, indent=2)
```

---

## 3. Selenium

```bash
pip install selenium
```

### 왜 Selenium 이 필요할까?

[quotes.toscrape.com/js/](https://quotes.toscrape.com/js/) 페이지는 명언이 HTML 에 바로 들어있지 않고,
**브라우저가 JavaScript 를 실행한 뒤에** 화면에 그려집니다.

| 방식 | 동작 | JS 로 만든 내용 |
|------|------|----------------|
| requests + bs4 | HTML **원본**만 받아옴 | ❌ 안 보임 |
| Selenium | **진짜 브라우저**를 띄워서 조종 | ✅ 사람이 보는 화면 그대로 읽음 |

> Selenium 4.6 버전부터는 **Selenium Manager** 가 내장되어 크롬 버전에 맞는 `chromedriver` 를 자동으로 받아줍니다.
> (크롬 브라우저만 설치되어 있으면 됨)

### 3-1. 브라우저 실행

```python
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

options = Options()
# options.add_argument("--headless=new")      # headless: 창을 띄우지 않고 백그라운드 실행
options.add_argument("--window-size=1280,900")
driver = webdriver.Chrome(options=options)

driver.get("https://quotes.toscrape.com/js/")  # 주소창에 URL 입력하는 것과 같음
```

### 3-2. 요소 찾기 & 기다리기

```python
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# JS 가 내용을 다 그릴 때까지 최대 10초 기다림 → 안 기다리면 빈 결과가 나온다!
WebDriverWait(driver, 10).until(
    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.quote"))
)

for q in driver.find_elements(By.CSS_SELECTOR, "div.quote"):
    text = q.find_element(By.CSS_SELECTOR, "span.text").text   # .text : 화면에 보이는 글자
```

| 메서드 | 설명 |
|--------|------|
| `find_elements(By, 값)` | 조건에 맞는 요소 **전부** (없으면 빈 리스트) |
| `find_element(By, 값)` | 조건에 맞는 요소 **하나** (없으면 `NoSuchElementException` 에러) |
| `.text` | 요소 안의 글자 |
| `.click()` | 마우스 클릭 |

| 기다림 조건 (`EC.`) | 의미 |
|--------------------|------|
| `presence_of_all_elements_located` | 요소가 나타날 때까지 대기 |
| `staleness_of(요소)` | 그 요소가 사라질 때까지 대기 → "페이지가 바뀌었다" 확인용 |

### 3-3. 다음 페이지로 이동 (버튼 클릭)

```python
try:
    next_btn = driver.find_element(By.CSS_SELECTOR, "li.next a")
except NoSuchElementException:
    ...  # Next 버튼이 없으면 마지막 페이지 → 종료

old_first = driver.find_element(By.CSS_SELECTOR, "div.quote")
next_btn.click()
WebDriverWait(driver, 10).until(EC.staleness_of(old_first))   # 이전 페이지가 사라질 때까지 대기
```

### 3-4. 브라우저 종료는 꼭!

```python
try:
    ...  # 크롤링
finally:
    driver.quit()   # 에러가 나도 반드시 브라우저 종료 (close() 는 창 하나만 닫음)
```

---

## 4. 크롤링 데이터 → PostgreSQL

### 4-1. 넣기 전에 검사하기 ([db/check_csv.py](db/check_csv.py))

DB 에 잘못된 데이터가 들어가면 고치기 번거롭기 때문에 **넣기 전에** 확인합니다.

| 검사 항목 | 이유 |
|-----------|------|
| 인코딩, 헤더, 컬럼 개수 | 파일 구조가 올바른지 |
| 필수값 (text, author) | `NOT NULL` 제약조건 대비 |
| 앞뒤 공백, 제어문자, NUL(`\x00`) | PostgreSQL 은 NUL 문자를 저장할 수 없음 |
| 중복 | `PRIMARY KEY` / `UNIQUE` 위반 대비 |
| 컬럼별 최대 길이 | `VARCHAR(n)` / `TEXT` 타입 결정 근거 |
| 같은 작가 → 같은 URL 인지 | 작가 테이블을 분리할 때 충돌 방지 |
| 파일 간 비교 | requests 버전과 selenium 버전 중 어떤 걸 넣을지 결정 |

### 4-2. 테이블 설계 ([db/schema.sql](db/schema.sql))

CSV 한 줄에는 "명언 + 작가 + 태그 여러 개"가 함께 있지만,
DB 에서는 중복을 줄이고 검색하기 쉽도록 **4개 테이블로 나눴습니다 (정규화)**.

```
authors (작가)  1 ──< quotes (명언) >──< quote_tags >── tags (태그)
```

- 작가 1명 → 명언 여러 개 : `quotes.author_id` 외래키 (**1:N**)
- 명언 ↔ 태그 : 서로 여러 개 → `quote_tags` 연결 테이블 (**N:M**)

```sql
CREATE TABLE IF NOT EXISTS authors (
    author_id  SERIAL       PRIMARY KEY,       -- 자동 증가 번호
    name       VARCHAR(100) NOT NULL UNIQUE,
    url        TEXT
);

CREATE TABLE IF NOT EXISTS quotes (
    quote_id   SERIAL  PRIMARY KEY,
    text       TEXT    NOT NULL UNIQUE,
    author_id  INTEGER NOT NULL REFERENCES authors(author_id),   -- 외래키
    created_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tags (
    tag_id     SERIAL      PRIMARY KEY,
    name       VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS quote_tags (
    quote_id INTEGER NOT NULL REFERENCES quotes(quote_id) ON DELETE CASCADE,
    tag_id   INTEGER NOT NULL REFERENCES tags(tag_id)     ON DELETE CASCADE,
    PRIMARY KEY (quote_id, tag_id)               -- 같은 연결 중복 금지
);
```

| 키워드 | 의미 |
|--------|------|
| `IF NOT EXISTS` | 이미 있으면 건너뜀 → 여러 번 실행해도 안전 |
| `SERIAL` | 1, 2, 3 ... 자동 증가 |
| `REFERENCES` | 외래키 : 다른 테이블에 실제로 있는 값만 허용 |
| `ON DELETE CASCADE` | 부모 행이 삭제되면 연결된 행도 자동 삭제 |
| `DEFAULT now()` | 값을 안 주면 저장 시각 자동 기록 |

### 4-3. 적재하기 ([db/load_to_db.py](db/load_to_db.py))

```bash
pip install "psycopg[binary]" python-dotenv
```

| 라이브러리 | 역할 |
|-----------|------|
| **psycopg** (v3) | 파이썬에서 PostgreSQL 에 접속해 SQL 실행 |
| **python-dotenv** | `.env` 파일의 DB 비밀번호 등을 환경변수로 불러옴 (비밀번호를 코드/git 에 올리지 않기 위해) |

**진행 순서**

1. CSV 읽기 + 정리 (앞뒤 공백 제거, `"a, b, c"` → `["a", "b", "c"]`)
2. `crawling` 데이터베이스가 없으면 생성
3. `schema.sql` 실행 → 테이블 생성
4. **authors → tags → quotes → quote_tags** 순서로 INSERT
   (외래키 때문에 "참조되는 쪽"을 먼저 넣어야 함)
5. 모두 성공하면 **COMMIT**, 하나라도 실패하면 전부 **ROLLBACK**

**핵심 코드**

```python
import psycopg

# with 블록이 에러 없이 끝나면 자동 COMMIT, 에러가 나면 자동 ROLLBACK (트랜잭션)
with psycopg.connect(host="localhost", user="postgres", password=..., dbname="crawling") as conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO authors (name, url) VALUES (%s, %s)
            ON CONFLICT (name) DO UPDATE SET url = COALESCE(EXCLUDED.url, authors.url)
            RETURNING author_id
            """,
            (name, url),                     # %s 자리에 값을 따로 넘김 → SQL 인젝션 방지
        )
        author_id = cur.fetchone()[0]        # RETURNING 으로 돌려받은 id
```

| 문법 | 의미 |
|------|------|
| `%s` + 튜플로 값 전달 | 파라미터 바인딩 → **SQL 인젝션 방지** (f-string 으로 SQL 만들지 않기!) |
| `ON CONFLICT ... DO NOTHING` | 중복이면 그냥 건너뜀 |
| `ON CONFLICT ... DO UPDATE` | 중복이면 기존 행을 갱신 (`EXCLUDED` = 넣으려던 값) |
| `RETURNING id` | INSERT 한 행의 id 를 바로 돌려받음 |
| `COALESCE(a, b)` | a 가 NULL 이면 b 사용 |
| `executemany()` | 같은 SQL 을 여러 값으로 한 번에 실행 |
| `autocommit=True` | `CREATE DATABASE` 는 트랜잭션 안에서 못 돌려서 필요 |

> `ON CONFLICT` 덕분에 스크립트를 **여러 번 실행해도 데이터가 중복으로 쌓이지 않습니다.**

### 4-4. 저장 확인 SQL

```sql
-- 작가별 명언 개수
SELECT a.name, count(*) AS cnt
FROM quotes q JOIN authors a ON q.author_id = a.author_id
GROUP BY a.name ORDER BY cnt DESC;

-- 특정 태그가 붙은 명언
SELECT q.text
FROM quotes q
JOIN quote_tags qt ON q.quote_id = qt.quote_id
JOIN tags t        ON qt.tag_id  = t.tag_id
WHERE t.name = 'love';
```

---

## 5. (보충) 정규표현식 - [regex_example.py](regex_example.py)

문자열에서 **패턴**을 찾거나 검사·치환하는 도구. 크롤링한 텍스트를 정리할 때 자주 씁니다.

| 함수 | 설명 |
|------|------|
| `re.match` | 문자열 **맨 앞**에서 패턴 확인 |
| `re.search` | 전체에서 **처음** 맞는 것 하나 |
| `re.findall` | 맞는 것 **전부** 리스트로 |
| `re.sub` | 찾아서 **바꾸기** |
| `re.compile` | 패턴을 미리 만들어 재사용 |

> 정규식 패턴은 항상 `r"..."` (raw string) 로 쓰는 습관을 들이자.

---

## ▶ 실행 방법

```bash
# 20261203 폴더에서 실행
python crawling.py                    # requests + bs4 크롤링
python selenium/crawling_bot.py       # selenium 크롤링 (크롬 창이 뜸)
python db/check_csv.py                # CSV 검사
python db/load_to_db.py --dry-run     # DB 접속 없이 미리보기
python db/load_to_db.py               # PostgreSQL 에 저장 (.env 에 DB 접속 정보 필요)
```

---

## ✅ 오늘의 정리

- **requests** 로 HTML 을 받고, **bs4** 로 원하는 태그를 골라낸다.
- JavaScript 로 그려지는 페이지는 requests 로 안 보이므로 **selenium** 으로 브라우저를 직접 조종한다.
- selenium 은 내용이 나타날 때까지 **기다리기(`WebDriverWait`)** 가 핵심이다.
- DB 에 넣기 전에 **데이터 검사** → **테이블 설계(정규화)** → **트랜잭션으로 적재** 순서로 진행한다.
- SQL 에 값을 넣을 때는 반드시 `%s` **파라미터 바인딩**을 사용한다.
