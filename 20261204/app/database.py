"""
database.py : SQLAlchemy ORM 으로 PostgreSQL 에 연결하는 "연결 준비" 파일

이 파일이 하는 일 (ORM 연결의 4대 구성요소)
  1. URL     : 어느 DB 에 어떤 드라이버로 접속할지 적은 주소 문자열
  2. Engine  : 실제 DB 연결(커넥션 풀)을 관리하는 객체. 앱 전체에서 1개만 만든다.
  3. Session : "작업 단위". 객체를 추가/수정/삭제하고 commit 하면 SQL 로 바뀌어 실행된다.
  4. Base    : 모든 ORM 모델(테이블 클래스)이 상속받는 부모 클래스.
  + get_db() : FastAPI 의존성 주입(Depends)용 함수. 요청 1개마다 세션 1개를 열고 닫는다.

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install "fastapi[standard]" sqlalchemy "psycopg[binary]" python-dotenv

  - SQLAlchemy (2.1.9)
      파이썬 대표 ORM 라이브러리. 파이썬 클래스 ↔ DB 테이블을 연결해 준다.
  - psycopg (3.3.9) + psycopg-binary (3.3.9)
      PostgreSQL 드라이버. SQLAlchemy 가 내부에서 이 드라이버로 실제 통신을 한다.
      (SQLAlchemy 는 "통역사", psycopg 는 "전화선" 이라고 생각하면 된다)
  - python-dotenv (1.2.4)  → import 이름은 dotenv
      .env 파일의 값(DB 비밀번호 등)을 환경변수로 불러온다.

  ※ os, pathlib, collections.abc 는 파이썬 기본 내장 모듈
──────────────────────────────────────────────
"""

# ── 기본 내장 모듈 ──────────────────────────────
import os
from collections.abc import Generator  # 제너레이터 함수의 타입 표시용
from pathlib import Path

# ── 외부 라이브러리 ─────────────────────────────
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# ─────────────────────────────────────────────
# 0) .env 불러오기
# ─────────────────────────────────────────────
# 이 파일 위치: git-test/20261204/app/database.py
# parents[0]=app, parents[1]=20261204, parents[2]=git-test(저장소 루트)
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ENV_PATH)  # .env 의 PGHOST, PGUSER ... 를 os.environ 에 넣어 준다

# ─────────────────────────────────────────────
# 1) 접속 URL 만들기
# ─────────────────────────────────────────────
# URL 형식:  postgresql+psycopg://사용자:비밀번호@호스트:포트/DB이름
#            ~~~~~~~~~~ ~~~~~~~
#            DB 종류     드라이버(psycopg 3)
# 문자열로 직접 이어 붙이면 비밀번호에 @, : 같은 특수문자가 있을 때 깨진다.
# URL.create() 는 특수문자를 알아서 처리(이스케이프)해 주므로 더 안전하다.
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("PGUSER", "postgres"),
    password=os.getenv("PGPASSWORD"),
    host=os.getenv("PGHOST", "localhost"),
    port=int(os.getenv("PGPORT", "5432")),
    # 오늘 실습(20261204)은 전용 DB `community` 를 쓴다.
    #   .env 의 PGDATABASE(crawling)는 전날 크롤링 실습용이라 여기서는 쓰지 않는다 → 데이터가 섞이지 않게
    #   다른 DB 로 바꿔 보고 싶으면 .env 에 ORM_DATABASE=DB이름 을 추가하면 그 값이 우선한다.
    #   (community DB 는 미리 CREATE DATABASE community 로 만들어 두었다 — README 5-0 참고)
    database=os.getenv("ORM_DATABASE", "community"),
)

# ─────────────────────────────────────────────
# 2) Engine 만들기 (앱 전체에서 1개)
# ─────────────────────────────────────────────
engine = create_engine(
    DATABASE_URL,
    echo=True,           # 실행되는 SQL 을 터미널에 출력 → ORM 이 어떤 SQL 을 만드는지 눈으로 확인 (학습용)
    pool_pre_ping=True,  # 커넥션을 쓰기 전에 살아있는지 확인 → 끊긴 연결로 인한 에러 방지
    pool_size=5,         # 커넥션 풀에 평소 유지할 연결 개수
    max_overflow=10,     # 바쁠 때 pool_size 를 넘어 임시로 더 만들 수 있는 연결 개수
)

# ─────────────────────────────────────────────
# 3) Session 공장 만들기
# ─────────────────────────────────────────────
# sessionmaker 는 "세션을 찍어내는 틀". SessionLocal() 을 호출할 때마다 새 세션이 나온다.
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,         # 쿼리 전에 변경사항을 자동으로 DB 에 보내지 않음 → 흐름을 직접 제어
    expire_on_commit=False,  # commit 후에도 객체 값을 그대로 읽을 수 있게 함 (응답 반환 시 편함)
)


# ─────────────────────────────────────────────
# 4) Base 클래스 (모든 모델의 부모)
# ─────────────────────────────────────────────
class Base(DeclarativeBase):
    """이 클래스를 상속한 클래스는 'DB 테이블' 로 등록된다. (models.py 참고)"""
    pass


# ─────────────────────────────────────────────
# 5) FastAPI 의존성: 요청마다 세션 1개
# ─────────────────────────────────────────────
def get_db() -> Generator[Session, None, None]:
    """
    FastAPI 라우터에서 `db: Session = Depends(get_db)` 로 받아 쓴다.

    yield 를 쓰는 이유:
      - yield 앞부분  : 요청이 들어오면 세션을 연다
      - yield         : 세션을 라우터 함수에 빌려준다
      - finally 부분  : 응답이 끝나면 (에러가 나도) 반드시 세션을 닫는다 → 연결 누수 방지
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
