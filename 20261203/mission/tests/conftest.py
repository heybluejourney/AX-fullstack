"""
pytest 공통 설정 파일 (conftest.py)

pytest 는 테스트를 실행하기 전에 conftest.py 를 자동으로 읽는다.
여기에 정의한 fixture(테스트 준비물)는 같은 폴더의 모든 테스트 파일에서 import 없이 쓸 수 있다.

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install pytest "psycopg[binary]" python-dotenv

  - pytest (9.2.0)   : 테스트 도구. test_ 로 시작하는 파일/함수를 찾아 실행하고 assert 가 거짓이면 실패
  - psycopg (3.3.9)  : PostgreSQL 접속
  - python-dotenv (1.2.4) : .env 의 접속 정보 읽기 (refine.py 에서 사용)
──────────────────────────────────────────────

실행 (mission 폴더에서):
    python -m pytest tests -v -rw        # -rw : 경고(warning) 요약을 끝에 보여 줌
"""

# ── 파이썬 기본 내장 모듈 ──
import sys
import warnings   # 실패는 아니지만 알려줄 문제를 "경고"로 출력
from pathlib import Path

# ── 외부 라이브러리 ──
import psycopg
import pytest

# tests/ 의 한 단계 위(mission/)를 import 경로에 추가 → refine.py 의 설정을 그대로 쓴다
#   sys.path : 파이썬이 import 할 모듈을 찾는 폴더 목록
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from refine import DB_CONFIG, DEFAULT_DB, SNAPSHOT_FILE, SOURCE_TABLES  # noqa: E402,F401


# scope="session" : 테스트 전체에서 접속을 한 번만 만들고 재사용
@pytest.fixture(scope="session")
def conn():
    try:
        # autocommit=True : 쿼리마다 바로 확정. 테스트 하나의 SQL 오류가 트랜잭션을 망가뜨려
        #   뒤의 테스트까지 줄줄이 실패하는 것을 막는다
        connection = psycopg.connect(**DB_CONFIG, dbname=DEFAULT_DB, autocommit=True)
    except psycopg.OperationalError as e:
        pytest.skip(f"DB({DEFAULT_DB}) 에 접속할 수 없어 DB 테스트를 건너뜁니다: {e}")
    # 정제 결과가 아직 없으면(refine.py 실행 전) 실패 대신 건너뜀
    if not connection.execute("SELECT 1 FROM pg_namespace WHERE nspname = 'core'").fetchone():
        pytest.skip("core 스키마가 없습니다. 먼저 python refine.py 를 실행하세요")
    yield connection        # yield : 여기서 테스트에 넘겨주고, 모든 테스트가 끝나면 아래 줄 실행
    connection.close()


@pytest.fixture(scope="session")
def q(conn):
    """SQL 을 실행해서 결과 전체를 돌려주는 짧은 도우미. 예) q("SELECT 1") → [(1,)]"""
    def run(sql, params=None):
        return conn.execute(sql, params).fetchall()
    return run


@pytest.fixture(scope="session")
def one(q):
    """결과가 값 하나인 SQL 용 도우미. 예) one("SELECT count(*) FROM core.orders") → 370"""
    def run(sql, params=None):
        return q(sql, params)[0][0]
    return run


# 원본 품질 규칙의 허용 비율 : 전체의 1% 이하면 "원본의 개별 오류"로 보고 경고만 한다
TOLERANCE = 0.01


@pytest.fixture(scope="session")
def soft_check(q):
    """약한 규칙 검사 도우미 : 위반 건수를 경고로 알리고, 허용 비율을 넘으면 실패시킨다.

    사용법) soft_check("규칙 이름", 위반_건수_SQL, 위반_예시_SQL, 전체_건수_SQL, tolerance=0.01)
      tolerance=1.0 을 주면 "이관 정책상 알고 받아들인 문제" → 경고만 하고 실패시키지 않는다
    """
    def check(title, count_sql, sample_sql, total_sql, tolerance=TOLERANCE):
        bad = q(count_sql)[0][0]
        total = q(total_sql)[0][0] or 1
        if bad:
            # warnings.warn : 테스트는 통과시키되 실행 결과 끝에 경고 목록으로 보여 줌
            warnings.warn(f"[{title}] {bad}건 / 전체 {total}건 ({bad / total:.2%}). 예시: {q(sample_sql)}")
        assert bad / total <= tolerance, f"[{title}] 위반 비율 {bad / total:.2%} 가 허용치 {tolerance:.0%} 초과"
    return check


@pytest.fixture
def rollback_tx(conn):
    """테스트 안에서 데이터를 넣어 보고 끝나면 무조건 되돌리는 트랜잭션.

    force_rollback=True : 블록이 끝나면 성공·실패와 관계없이 ROLLBACK → DB 는 그대로
    """
    with conn.transaction(force_rollback=True):
        yield conn
