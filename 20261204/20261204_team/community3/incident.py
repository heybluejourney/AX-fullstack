"""의도적 DB 사고 재현 스크립트 (복구 훈련용).

원본 DB(community3)는 건드리지 않는다. community3 를 통째로 복제한 연습용 DB
(community3_incident)를 만든 뒤, 그 안에서만 사고를 일으킨다.
안전장치: 대상 DB 이름이 '_incident' 로 끝나지 않으면 실행을 거부한다.

사용법:
    python incident.py                 # 모든 사고를 순서대로 발생
    python incident.py delete_all      # 특정 사고만
    python incident.py --list          # 사고 목록
    python incident.py --reset         # 연습 DB 를 원본에서 다시 복제 (사고 전 상태로 되돌림)
    python incident.py --drop          # 연습 DB 삭제

복구 연습: 사고 후 연습 DB 에 backups/*.dump 를 pg_restore 하거나, --reset 으로 되돌린다.
"""
import sys

import psycopg

from db import DB_NAME, connect

INCIDENT_DB = f"{DB_NAME}_incident"


def clone_database() -> None:
    """원본을 템플릿으로 연습 DB 를 새로 만든다 (이미 있으면 지우고 다시 만든다)."""
    assert INCIDENT_DB.endswith("_incident")
    with connect("postgres", autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{INCIDENT_DB}" WITH (FORCE)')
        # 템플릿 DB 에는 다른 접속이 없어야 복제할 수 있다
        conn.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                                                            "WHERE datname = %s AND pid <> pg_backend_pid()", (DB_NAME,))
        conn.execute(f'CREATE DATABASE "{INCIDENT_DB}" TEMPLATE "{DB_NAME}"')


def counts(conn: psycopg.Connection) -> dict:
    out = {}
    for t in ("users", "posts_category", "posts", "comments", "likes", "post_reports"):
        try:
            out[t] = conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        except psycopg.Error:
            conn.rollback()
            out[t] = "없음(!)"
    return out


# ---- 사고 시나리오 -------------------------------------------------------
# 각 함수는 (설명, 실행할 SQL) 을 돌려주는 대신 직접 실행하고 결과 메시지를 돌려준다.

def delete_all(conn):
    """WHERE 없는 DELETE — 댓글 전부 삭제."""
    n = conn.execute("DELETE FROM comments").rowcount
    return f"WHERE 를 빼먹은 DELETE: comments {n}행 삭제"


def update_all(conn):
    """WHERE 없는 UPDATE — 모든 게시글 제목 덮어쓰기."""
    n = conn.execute("UPDATE posts SET title = '제목이 사라졌습니다'").rowcount
    return f"WHERE 를 빼먹은 UPDATE: posts {n}행의 title 이 같은 값으로 덮어써짐"


def cascade_delete(conn):
    """부모 삭제 → ON DELETE CASCADE 로 자식까지 연쇄 삭제."""
    n = conn.execute("DELETE FROM users WHERE id <= 10").rowcount
    return f"users {n}명 삭제 → 해당 유저의 posts/comments/likes 가 CASCADE 로 함께 삭제됨"


def drop_table(conn):
    """실수로 테이블 DROP."""
    conn.execute("DROP TABLE posts CASCADE")
    return "DROP TABLE posts CASCADE: 게시글 테이블과 이를 참조하던 FK/자식 제약이 사라짐"


def truncate(conn):
    """TRUNCATE CASCADE — 한 번에 여러 테이블 비움."""
    conn.execute("TRUNCATE TABLE users RESTART IDENTITY CASCADE")
    return "TRUNCATE users CASCADE: users 와 FK 로 묶인 모든 테이블이 비워지고 ID 시퀀스도 초기화됨"


def corrupt_data(conn):
    """조용한 데이터 오염 — 에러 없이 값이 어긋남."""
    n = conn.execute("UPDATE posts SET view_count = view_count * 1000").rowcount
    conn.execute("UPDATE users SET email = lower(username) || '@dup.example' WHERE id % 2 = 0")
    return f"posts {n}행 조회수 1000배 + 짝수 id 유저 이메일 덮어쓰기 (에러 없이 데이터만 오염)"


def lock_block(conn):
    """긴 트랜잭션이 락을 쥔 채 다른 세션을 막는 상황 (3초 후 타임아웃)."""
    conn.execute("LOCK TABLE users IN ACCESS EXCLUSIVE MODE")
    try:
        with connect(INCIDENT_DB, autocommit=True) as other:
            other.execute("SET lock_timeout = '3s'")
            other.execute("SELECT count(*) FROM users")
    except psycopg.errors.LockNotAvailable:
        return "ACCESS EXCLUSIVE 락을 쥔 세션 때문에 다른 세션의 SELECT 가 3초간 대기 후 실패 (lock_timeout)"
    return "락 충돌이 재현되지 않음"


SCENARIOS = {
    "delete_all": delete_all,
    "update_all": update_all,
    "cascade_delete": cascade_delete,
    "drop_table": drop_table,
    "truncate": truncate,
    "corrupt_data": corrupt_data,
    "lock_block": lock_block,
}


def main() -> None:
    args = sys.argv[1:]
    if "--list" in args:
        for name, fn in SCENARIOS.items():
            print(f"  {name:15} {fn.__doc__}")
        return
    if "--drop" in args:
        with connect("postgres", autocommit=True) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{INCIDENT_DB}" WITH (FORCE)')
        print(f"연습 DB {INCIDENT_DB} 삭제 완료")
        return

    names = [a for a in args if not a.startswith("--")] or list(SCENARIOS)
    unknown = [n for n in names if n not in SCENARIOS]
    if unknown:
        sys.exit(f"알 수 없는 시나리오: {unknown}  (--list 로 확인)")

    print(f"원본 {DB_NAME} → 연습 DB {INCIDENT_DB} 복제 중...")
    clone_database()

    for name in names:
        # 시나리오마다 독립 실행: 사고 전 상태를 다시 복제해서 서로 영향이 없게 한다
        if len(names) > 1 and name != names[0]:
            clone_database()
        with connect(INCIDENT_DB) as conn:
            before = counts(conn)
            print(f"\n=== 사고: {name} ===")
            print("사고 전:", before)
            try:
                msg = SCENARIOS[name](conn)
                conn.commit()
                print("발생 :", msg)
            except psycopg.Error as e:
                conn.rollback()
                print("발생 : 사고 도중 오류 ->", e)
            after = counts(conn) if name != "lock_block" else {}
        if after or name != "lock_block":
            with connect(INCIDENT_DB) as conn:
                print("사고 후:", counts(conn))

    print(f"\n완료. 원본 {DB_NAME} 은 변경되지 않았습니다.")
    print("되돌리기: python incident.py --reset  /  정리: python incident.py --drop")


if __name__ == "__main__":
    if "--reset" in sys.argv:
        clone_database()
        print(f"{INCIDENT_DB} 를 원본에서 다시 복제했습니다 (사고 전 상태).")
    else:
        main()
