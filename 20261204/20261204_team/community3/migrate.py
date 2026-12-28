"""이미 시드된 DB에 마이그레이션만 적용한다 (데이터는 지우지 않음).

seed.py 는 테이블을 DROP 후 재생성하지만, 이 스크립트는 아직 적용하지 않은
migrations/*.sql 만 골라 한 트랜잭션으로 실행한다.

실행:  python migrate.py
"""
import sys

from db import DB_NAME, apply_migrations, connect, migration_files

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main() -> None:
    with connect() as conn:  # with 블록 = 하나의 트랜잭션 (실패 시 전부 롤백)
        applied = apply_migrations(conn)

    print(f"DB '{DB_NAME}' 마이그레이션 ({len(migration_files())}개 중)")
    if applied:
        for version in applied:
            print(f"  적용  {version}")
    else:
        print("  적용할 마이그레이션 없음 (이미 최신)")


if __name__ == "__main__":
    main()
