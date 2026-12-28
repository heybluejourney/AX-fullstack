"""
pytest 공통 설정 파일 (conftest.py)

pytest 는 테스트를 실행하기 전에 conftest.py 를 자동으로 읽는다.
여기에 정의한 fixture(테스트 준비물)는 같은 폴더의 모든 테스트 파일에서 import 없이 쓸 수 있다.

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install pytest

  - pytest (9.2.0)
      파이썬 테스트 도구. test_ 로 시작하는 파일/함수를 찾아 실행하고,
      assert 문이 거짓이면 "실패"로 표시해 준다.
──────────────────────────────────────────────
"""

# ── 파이썬 기본 내장 모듈 ──
import sys
import warnings   # 실패는 아니지만 알려줄 문제를 "경고"로 출력
from pathlib import Path

# ── 외부 라이브러리 ──
import psycopg
import pytest

# tests/ 의 한 단계 위(data_pipeline/)를 import 경로에 추가 → applyhome_to_db 를 import 할 수 있게 함
# sys.path: 파이썬이 import 할 모듈을 찾는 폴더 목록
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from applyhome_to_db import DB_CONFIG, DEFAULT_DB  # noqa: E402  (경로 추가 후 import 해야 해서 아래에 둠)


# @pytest.fixture: 테스트 함수의 "인자 이름"으로 받아 쓸 수 있는 준비물을 만든다.
# scope="session": 테스트 전체에서 딱 한 번만 만들고 재사용 (DB 접속을 테스트마다 새로 하지 않음)
@pytest.fixture(scope="session")
def conn():
    try:
        # autocommit=True: 쿼리마다 바로 확정. 테스트 하나의 SQL 에러가 트랜잭션을 망가뜨려
        #   뒤의 테스트까지 줄줄이 실패하는 것을 막는다 (테스트는 읽기만 하므로 안전)
        connection = psycopg.connect(**DB_CONFIG, dbname=DEFAULT_DB, autocommit=True)
    except psycopg.OperationalError as e:
        # DB 가 꺼져 있거나 데이터가 아직 없으면 실패 대신 "건너뜀(skip)" 처리
        pytest.skip(f"DB({DEFAULT_DB}) 에 접속할 수 없어 DB 테스트를 건너뜁니다: {e}")
    # yield: 여기서 테스트에 connection 을 넘겨주고, 모든 테스트가 끝나면 아래 줄이 실행된다
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def q(conn):
    """SQL 을 실행해서 결과 전체를 돌려주는 짧은 도우미. 예) q("SELECT 1") → [(1,)]"""
    def run(sql, params=None):
        return conn.execute(sql, params).fetchall()
    return run


# 약한 규칙의 허용 비율: 전체의 1% 이하면 "원본 데이터의 개별 오류"로 보고 경고만 한다
TOLERANCE = 0.01


@pytest.fixture(scope="session")
def soft_check(q):
    """약한 규칙 검사 도우미: 위반 건수를 세서 경고로 알리고, 허용 비율을 넘으면 실패시킨다.

    사용법) soft_check("규칙 이름", 위반_건수_SQL, 위반_예시_SQL, 전체_건수_SQL)
    """
    def check(title, count_sql, sample_sql, total_sql):
        bad = q(count_sql)[0][0]
        total = q(total_sql)[0][0]
        if bad:
            # warnings.warn: 테스트는 통과시키되, 실행 결과 끝에 경고 목록으로 보여준다
            warnings.warn(f"[{title}] {bad}건 / 전체 {total}건 ({bad / total:.2%}). 예시: {q(sample_sql)}")
        assert bad / total <= TOLERANCE, f"[{title}] 위반 비율 {bad / total:.2%} 가 허용치 {TOLERANCE:.0%} 초과"
    return check
