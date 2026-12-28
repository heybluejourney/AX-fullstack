"""
Selenium 크롤링 예제 - quotes.toscrape.com/js/

이 페이지는 명언이 HTML에 바로 들어있지 않고, 브라우저가 JavaScript를 실행한 뒤에
화면에 그려집니다. 그래서 requests + BeautifulSoup(crawling.py 방식)으로는
명언을 가져올 수 없고, 진짜 브라우저를 띄워서 움직이는 Selenium이 필요합니다.

  requests 방식 : HTML 원본만 받음      → JS로 만든 내용은 안 보임
  Selenium 방식 : 브라우저를 직접 조종  → 사람이 보는 화면 그대로 읽을 수 있음

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install selenium

  - selenium (4.54.0)
      코드로 크롬 같은 웹 브라우저를 열고, 클릭/입력/스크롤 등을
      자동으로 수행하게 해주는 라이브러리.
      4.6 버전부터는 "Selenium Manager"가 내장되어 있어서
      크롬 버전에 맞는 드라이버(chromedriver)를 자동으로 내려받는다.
      → 따로 chromedriver.exe 를 설치할 필요 없음 (크롬 브라우저만 설치되어 있으면 됨)

  ※ csv, time 은 파이썬 기본 내장 모듈이라 설치가 필요 없다.
──────────────────────────────────────────────
"""

# ── 파이썬 기본 내장 모듈 (설치 불필요) ──
import csv   # 결과를 CSV 파일로 저장
import time  # 페이지 이동 사이에 잠깐 쉬기 위해 사용

# ── 외부 라이브러리 (pip install selenium 필요) ──
from selenium import webdriver                                   # 브라우저를 실행/조종하는 핵심 모듈
from selenium.webdriver.chrome.options import Options            # 크롬 실행 옵션 설정
from selenium.webdriver.common.by import By                      # 요소를 "무엇으로" 찾을지 지정 (CSS, ID 등)
from selenium.webdriver.support.ui import WebDriverWait          # 특정 조건이 될 때까지 기다리는 도구
from selenium.webdriver.support import expected_conditions as EC  # 기다릴 "조건" 모음
from selenium.common.exceptions import NoSuchElementException    # 요소를 못 찾았을 때 나는 에러

# JavaScript로 내용이 그려지는 버전의 페이지
START_URL = "https://quotes.toscrape.com/js/"


def create_driver(headless: bool = False):
    """크롬 브라우저(드라이버)를 만들어서 반환"""
    options = Options()

    # headless: 브라우저 창을 화면에 띄우지 않고 백그라운드에서 실행하는 모드
    # 학습할 때는 False 로 두고 브라우저가 움직이는 모습을 직접 보는 것을 추천
    if headless:
        options.add_argument("--headless=new")

    options.add_argument("--window-size=1280,900")  # 브라우저 창 크기 지정

    # webdriver.Chrome(): 크롬 브라우저를 실행
    # 이 때 Selenium Manager가 알맞은 chromedriver를 자동으로 준비해 준다.
    return webdriver.Chrome(options=options)


def scrape_current_page(driver):
    """현재 브라우저에 떠 있는 페이지에서 명언 목록을 추출"""

    # WebDriverWait(driver, 10): 최대 10초까지 기다림
    # presence_of_all_elements_located: 해당 요소가 화면(HTML)에 나타날 때까지 대기
    # → JS가 명언을 다 그리기 전에 읽으려고 하면 빈 결과가 나오기 때문에 꼭 기다려야 한다.
    WebDriverWait(driver, 10).until(
        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.quote"))
    )

    quotes = []
    # find_elements: 조건에 맞는 요소를 "전부" 리스트로 반환 (없으면 빈 리스트)
    # find_element : 조건에 맞는 요소 "하나" 반환 (없으면 에러 발생)
    for q in driver.find_elements(By.CSS_SELECTOR, "div.quote"):
        quotes.append({
            # .text: 요소 안의 글자를 화면에 보이는 그대로 가져옴
            "text": q.find_element(By.CSS_SELECTOR, "span.text").text,
            "author": q.find_element(By.CSS_SELECTOR, "small.author").text,
            # 태그는 여러 개 → find_elements 로 모두 찾아서 글자만 리스트로 모음
            "tags": [t.text for t in q.find_elements(By.CSS_SELECTOR, "a.tag")],
        })
    return quotes


def go_next_page(driver):
    """'Next →' 버튼을 클릭해서 다음 페이지로 이동. 버튼이 없으면 False 반환"""
    try:
        next_btn = driver.find_element(By.CSS_SELECTOR, "li.next a")
    except NoSuchElementException:
        # 마지막 페이지에는 Next 버튼이 없어서 에러가 난다 → 크롤링 종료 신호로 사용
        return False

    # 클릭하기 전의 첫 번째 명언 요소를 기억해 둔다.
    old_first_quote = driver.find_element(By.CSS_SELECTOR, "div.quote")

    next_btn.click()  # 사람이 마우스로 클릭하는 것과 같은 동작

    # staleness_of: 기억해 둔 요소가 페이지에서 사라질 때까지 대기
    # → "이전 페이지가 없어지고 새 페이지로 바뀌었다"는 것을 확인하는 방법
    WebDriverWait(driver, 10).until(EC.staleness_of(old_first_quote))
    return True


def crawl(headless: bool = False, delay: float = 0.5):
    """첫 페이지부터 마지막 페이지까지 Next 버튼을 눌러가며 크롤링"""
    driver = create_driver(headless)
    all_quotes = []
    page = 1

    # try ~ finally: 중간에 에러가 나더라도 finally 부분은 반드시 실행됨
    # → 에러가 나도 브라우저가 열린 채로 남지 않도록 꼭 닫아주기 위해 사용
    try:
        driver.get(START_URL)  # 주소창에 URL을 입력하고 이동하는 것과 같음

        while True:
            print(f"[{page}] 크롤링 중: {driver.current_url}")  # current_url: 현재 페이지 주소
            all_quotes.extend(scrape_current_page(driver))

            time.sleep(delay)  # 서버에 부담을 주지 않도록 잠깐 쉬기 (크롤링 예절)

            if not go_next_page(driver):  # 다음 페이지가 없으면 반복 종료
                break
            page += 1
    finally:
        driver.quit()  # 브라우저 완전히 종료 (close()는 창 하나만 닫음)

    return all_quotes


def save_csv(quotes, path="quotes_selenium.csv"):
    """수집한 데이터를 CSV 파일로 저장"""
    # encoding="utf-8-sig": 엑셀에서 열어도 글자가 깨지지 않게 하는 인코딩
    # newline="": 윈도우에서 줄 사이에 빈 줄이 생기는 문제 방지
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["text", "author", "tags"])
        writer.writeheader()
        for q in quotes:
            # 리스트인 tags 를 "a, b, c" 문자열로 바꿔서 한 칸에 저장
            writer.writerow({**q, "tags": ", ".join(q["tags"])})


# 이 파일을 직접 실행했을 때만 아래 코드가 동작
if __name__ == "__main__":
    # headless=True 로 바꾸면 브라우저 창 없이 실행된다.
    data = crawl(headless=False)
    print(f"\n총 {len(data)}개의 명언을 수집했습니다.")

    save_csv(data)
    print("quotes_selenium.csv 파일로 저장 완료")

    # 미리보기: 앞에서 3개만 출력
    for q in data[:3]:
        print(f"\n{q['text']}\n  - {q['author']} | tags: {', '.join(q['tags'])}")
