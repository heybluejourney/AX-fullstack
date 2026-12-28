"""DB 연결 공통 모듈.

접속 정보는 같은 폴더의 .env 파일(PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE)에서 읽는다.
이미 환경변수로 지정된 값이 있으면 그 값을 우선한다.
"""
import os
from pathlib import Path

import psycopg

BASE_DIR = Path(__file__).resolve().parent


# .env 에 짧은 키 이름을 써도 인식하도록 하는 별칭
KEY_ALIASES = {"PW": "PGPASSWORD", "PASSWORD": "PGPASSWORD",
               "USER": "PGUSER", "HOST": "PGHOST", "PORT": "PGPORT"}


def load_env() -> None:
    """community3/.env → 상위 폴더 .env 순서로 읽는다 (먼저 읽은 값 우선)."""
    for env_file in (BASE_DIR / ".env", BASE_DIR.parent / ".env"):
        if not env_file.exists():
            continue
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            key = KEY_ALIASES.get(key.upper(), key)
            os.environ.setdefault(key, value.strip().strip('"').strip("'"))
    os.environ.setdefault("PGHOST", "localhost")
    os.environ.setdefault("PGUSER", "postgres")


load_env()
DB_NAME = os.environ.get("PGDATABASE", "community3")


def connect(dbname: str = DB_NAME, autocommit: bool = False) -> psycopg.Connection:
    """PG* 환경변수(호스트/포트/계정/비밀번호)를 사용해 접속한다."""
    return psycopg.connect(dbname=dbname, autocommit=autocommit, client_encoding="UTF8")


def ensure_database() -> bool:
    """community3 DB가 없으면 생성한다. 새로 만들었으면 True."""
    with connect("postgres", autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,)
        ).fetchone()
        if exists:
            return False
        conn.execute(
            f'CREATE DATABASE "{DB_NAME}" ENCODING \'UTF8\' TEMPLATE template0'
        )
        return True


MIGRATIONS_DIR = BASE_DIR / "migrations"


def migration_files() -> list[Path]:
    """migrations/*.sql 을 파일명 순서(001, 002, ...)로 돌려준다."""
    return sorted(MIGRATIONS_DIR.glob("*.sql"))


def apply_migrations(conn: psycopg.Connection) -> list[str]:
    """아직 적용하지 않은 마이그레이션을 순서대로 실행하고, 적용한 버전 목록을 돌려준다.

    적용 이력은 schema_migrations 테이블에 남긴다. 호출한 쪽의 트랜잭션 안에서 실행되므로
    중간에 하나라도 실패하면 전부 롤백된다.
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version     VARCHAR(100) PRIMARY KEY,
            applied_at  TIMESTAMP    NOT NULL DEFAULT LOCALTIMESTAMP(0)
        )
    """)
    # 두 사람이 동시에 migrate 를 돌려도 한 번만 적용되도록 트랜잭션 단위 잠금
    conn.execute("SELECT pg_advisory_xact_lock(20261204)")
    done = {row[0] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()}

    applied = []
    for path in migration_files():
        if path.stem in done:
            continue
        conn.execute(path.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (path.stem,))
        applied.append(path.stem)
    return applied


def apply_schema(conn: psycopg.Connection) -> list[str]:
    """기본 스키마(schema.sql)를 새로 만든 뒤 마이그레이션을 모두 적용한다."""
    sql = (BASE_DIR / "schema.sql").read_text(encoding="utf-8")
    conn.execute(sql)
    return apply_migrations(conn)
