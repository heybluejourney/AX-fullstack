"""
CSV → PostgreSQL 적재 스크립트

검사를 통과한 quotes.csv 를 로컬 PostgreSQL 의 crawling 데이터베이스에 저장합니다.

[진행 순서]
  1. CSV 읽기 + 정리 (앞뒤 공백 제거, 태그 나누기)
  2. crawling 데이터베이스가 없으면 생성
  3. schema.sql 실행 → 테이블 생성 (이미 있으면 건너뜀)
  4. authors → quotes → tags → quote_tags 순서로 INSERT
     (외래키 때문에 "참조되는 쪽"을 먼저 넣어야 한다)
  5. 모두 성공하면 COMMIT, 하나라도 실패하면 전부 ROLLBACK (트랜잭션)

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install "psycopg[binary]" python-dotenv

  - psycopg (3.3.9) + psycopg-binary (3.3.9)
      파이썬에서 PostgreSQL 에 접속해 SQL 을 실행하는 라이브러리 (psycopg2 의 최신 버전).
      [binary] 를 붙이면 컴파일 없이 바로 쓸 수 있는 버전이 같이 설치된다.

  - python-dotenv (1.2.4)  → 코드에서는 `dotenv` 라는 이름으로 import
      .env 파일에 적어둔 값(비밀번호 등)을 환경변수로 불러오는 라이브러리.
      비밀번호를 코드에 직접 쓰면 git 에 올라가 유출될 수 있으므로 .env 에 따로 보관한다.
      (.env 는 .gitignore 에 등록되어 있어 git 에 올라가지 않음)

  ※ csv, os, sys, argparse, pathlib 은 파이썬 기본 내장 모듈
──────────────────────────────────────────────

실행 방법 (저장소 루트의 .env 에 DB 접속 정보를 먼저 적어둘 것 → .env.example 참고):
    python db/load_to_db.py --dry-run   # DB 에 접속하지 않고 넣을 데이터만 미리 확인
    python db/load_to_db.py             # 실제로 DB 에 저장
"""

# ── 파이썬 기본 내장 모듈 (설치 불필요) ──
import argparse            # 명령줄 옵션(--dry-run 등)을 처리
import csv                 # CSV 파일 읽기
import os                  # 환경변수 읽기 (os.getenv)
import sys                 # 프로그램 종료 (sys.exit)
from pathlib import Path   # 파일 경로 다루기

# ── 외부 라이브러리 (pip install 필요) ──
import psycopg                   # PostgreSQL 접속
from psycopg import sql          # DB 이름 같은 "식별자"를 안전하게 SQL 에 넣는 도구
from dotenv import load_dotenv   # .env 파일 읽기

DB_DIR = Path(__file__).resolve().parent           # 이 파일이 있는 db/ 폴더
CSV_PATH = DB_DIR.parent / "quotes.csv"            # 적재할 CSV (author_url 이 있는 버전)
SCHEMA_PATH = DB_DIR / "schema.sql"                # 테이블 생성 SQL

# 저장소 루트(git-test)의 .env 파일을 읽어서 환경변수로 등록
load_dotenv(DB_DIR.parents[1] / ".env")

# os.getenv("이름", 기본값): 환경변수가 없으면 기본값 사용
DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": int(os.getenv("PGPORT", "5432")),
    "user": os.getenv("PGUSER", "postgres"),
    "password": os.getenv("PGPASSWORD"),          # 비밀번호는 기본값 없음 → 반드시 .env 에 적기
}
DB_NAME = os.getenv("PGDATABASE", "crawling")


def load_records(path: Path):
    """CSV 를 읽어서 DB 에 넣기 좋은 형태로 정리"""
    # utf-8-sig: 파일 앞의 BOM 을 자동으로 제거하며 읽음
    with open(path, newline="", encoding="utf-8-sig") as f:
        # DictReader: 각 줄을 {"text": ..., "author": ...} 딕셔너리로 읽어줌
        rows = list(csv.DictReader(f))

    records = []
    for r in rows:
        records.append({
            "text": r["text"].strip(),          # strip(): 앞뒤 공백 제거
            "author": r["author"].strip(),
            # 값이 비어 있으면 None → DB 에는 NULL 로 저장됨
            "author_url": (r.get("author_url") or "").strip() or None,
            # "a, b, c" → ["a", "b", "c"]  /  빈 태그("")는 제외
            "tags": [t.strip() for t in r["tags"].split(",") if t.strip()],
        })
    return records


def ensure_database():
    """crawling 데이터베이스가 없으면 생성"""
    # DB 를 만들려면 이미 존재하는 기본 DB(postgres)에 먼저 접속해야 한다.
    # autocommit=True: CREATE DATABASE 는 트랜잭션 안에서 실행할 수 없기 때문에 필요
    with psycopg.connect(**DB_CONFIG, dbname="postgres", autocommit=True) as conn:
        # pg_database: PostgreSQL 이 가진 데이터베이스 목록 테이블
        # %s 자리에 값을 따로 넘기는 방식 → SQL 인젝션(악의적인 SQL 삽입) 방지
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,)
        ).fetchone()  # fetchone(): 결과 한 줄 가져오기 (없으면 None)

        if exists:
            print(f"데이터베이스 '{DB_NAME}' 이미 존재")
        else:
            # DB 이름은 %s 로 넣을 수 없어서 sql.Identifier 로 안전하게 감싼다.
            # ENCODING 'UTF8': 한글, 특수 따옴표(“ ”) 등을 저장하기 위해 UTF-8 로 생성
            conn.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(sql.Identifier(DB_NAME)))
            print(f"데이터베이스 '{DB_NAME}' 생성 완료")


def insert_all(conn, records):
    """authors → quotes → tags → quote_tags 순서로 저장"""
    # cursor: SQL 을 실행하고 결과를 받아오는 도구
    with conn.cursor() as cur:
        # 1) 작가: 이름 → author_id 를 기억해 두는 딕셔너리
        author_ids = {}
        for r in records:
            if r["author"] in author_ids:
                continue
            # ON CONFLICT (name) DO UPDATE: 이미 같은 이름이 있으면 새로 넣지 않고 url 만 갱신
            #   → 스크립트를 여러 번 실행해도 중복으로 쌓이지 않음
            # COALESCE(a, b): a 가 NULL 이면 b 사용 → 새 url 이 없으면 기존 url 유지
            # RETURNING author_id: 저장된(또는 기존) 행의 id 를 바로 돌려받음
            cur.execute(
                """
                INSERT INTO authors (name, url) VALUES (%s, %s)
                ON CONFLICT (name) DO UPDATE SET url = COALESCE(EXCLUDED.url, authors.url)
                RETURNING author_id
                """,
                (r["author"], r["author_url"]),
            )
            author_ids[r["author"]] = cur.fetchone()[0]

        # 2) 태그: 모든 명언의 태그를 set 으로 모아 중복 제거 후 저장
        tag_ids = {}
        for tag in sorted({t for r in records for t in r["tags"]}):
            # EXCLUDED: "넣으려다 충돌한 값"을 가리키는 키워드
            # DO UPDATE 를 해야 RETURNING 이 기존 행의 id 도 돌려준다 (DO NOTHING 이면 안 돌려줌)
            cur.execute(
                """
                INSERT INTO tags (name) VALUES (%s)
                ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
                RETURNING tag_id
                """,
                (tag,),
            )
            tag_ids[tag] = cur.fetchone()[0]

        # 3) 명언 + 4) 명언-태그 연결
        new_quotes = 0
        for r in records:
            cur.execute(
                """
                INSERT INTO quotes (text, author_id) VALUES (%s, %s)
                ON CONFLICT (text) DO NOTHING
                RETURNING quote_id
                """,
                (r["text"], author_ids[r["author"]]),
            )
            row = cur.fetchone()
            if row is None:
                # DO NOTHING 으로 건너뛴 경우(이미 저장된 명언) → 기존 id 조회
                cur.execute("SELECT quote_id FROM quotes WHERE text = %s", (r["text"],))
                row = cur.fetchone()
            else:
                new_quotes += 1

            # executemany: 같은 SQL 을 여러 값으로 한 번에 실행
            cur.executemany(
                "INSERT INTO quote_tags (quote_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                [(row[0], tag_ids[t]) for t in r["tags"]],
            )

    return len(author_ids), len(tag_ids), new_quotes


def main():
    # 명령줄 옵션 정의: python load_to_db.py --dry-run
    parser = argparse.ArgumentParser(description="quotes.csv 를 PostgreSQL 에 적재")
    parser.add_argument("--dry-run", action="store_true", help="DB 에 접속하지 않고 미리보기만")
    args = parser.parse_args()

    records = load_records(CSV_PATH)
    authors = {r["author"] for r in records}
    tags = {t for r in records for t in r["tags"]}
    print(f"CSV 읽기 완료: 명언 {len(records)}개 / 작가 {len(authors)}명 / 태그 {len(tags)}종류")
    print(f"가장 긴 태그: {max(len(t) for t in tags)}자 (tags.name 은 VARCHAR(50))")

    if args.dry_run:
        print("\n[dry-run] 첫 번째 데이터 미리보기:")
        print(records[0])
        print(f"[dry-run] 접속 예정: {DB_CONFIG['user']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_NAME}")
        return

    if not DB_CONFIG["password"]:
        print("PGPASSWORD 가 없습니다. 저장소 루트의 .env 파일에 비밀번호를 적어주세요. (.env.example 참고)")
        sys.exit(1)

    ensure_database()

    # with 블록 안에서 에러 없이 끝나면 자동 COMMIT, 에러가 나면 자동 ROLLBACK
    # → 100개 중 50개만 들어가는 식의 "어중간한 상태"가 생기지 않는다.
    with psycopg.connect(**DB_CONFIG, dbname=DB_NAME) as conn:
        conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))  # 테이블 생성
        n_authors, n_tags, n_new = insert_all(conn, records)

        # 저장 결과 확인: 각 테이블의 행 개수 세기
        counts = {
            t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            for t in ("authors", "quotes", "tags", "quote_tags")
        }

    print(f"적재 완료: 새 명언 {n_new}개 추가")
    print(f"현재 테이블 행 수: {counts}")


if __name__ == "__main__":
    main()
