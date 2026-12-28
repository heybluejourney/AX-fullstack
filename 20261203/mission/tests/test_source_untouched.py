"""
원본 스키마(techmarket)가 바뀌지 않았는지 확인

refine.py 가 실행 전에 저장한 스냅샷(output/source_snapshot.json)과
지금의 원본 테이블별 행 수·해시를 비교한다. 하나라도 다르면 원본을 건드린 것이다.

실행 (mission 폴더에서):
    python -m pytest tests/test_source_untouched.py -v
"""

# ── 파이썬 기본 내장 모듈 ──
import json

# ── 외부 라이브러리 ──
import pytest

from refine import SNAPSHOT_FILE, SOURCE_TABLES, take_snapshot


@pytest.fixture(scope="module")
def snapshots(conn):
    if not SNAPSHOT_FILE.exists():
        pytest.skip("스냅샷이 없습니다. 먼저 python refine.py 를 실행하세요")
    before = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
    now = take_snapshot(conn, "techmarket")
    return before, now


@pytest.mark.parametrize("table", SOURCE_TABLES)
def test_source_row_count_unchanged(snapshots, table):
    before, now = snapshots
    assert now[table]["rows"] == before[table]["rows"]


@pytest.mark.parametrize("table", SOURCE_TABLES)
def test_source_content_unchanged(snapshots, table):
    before, now = snapshots
    assert now[table]["md5"] == before[table]["md5"]


def test_source_has_no_new_constraints(one):
    # 원본에 PK·FK 를 추가하지 않는다는 원칙 : 원래 있던 PK 3개(member, product, order_detail)만 있어야 함
    cnt = one("""SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
                 WHERE n.nspname = 'techmarket' AND c.contype IN ('p','f','u','c')""")
    # (PostgreSQL 18+ 는 NOT NULL 도 pg_constraint 에 기록하므로 PK·FK·UNIQUE·CHECK 만 센다)
    assert cnt == 3
