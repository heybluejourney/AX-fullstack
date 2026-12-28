"""
테크마켓 DB 정제 · 정규화 실행 스크립트 (refine.py)

원본(techmarket 스키마)은 읽기만 하고, 아래 순서를 "한 트랜잭션"으로 실행한다.
중간에 하나라도 실패하면 전부 취소(ROLLBACK)되어 반쯤 만들어진 결과가 남지 않는다.

    ① 조사      원본 테이블 목록·행 수·제약 출력 + 원본 스냅샷 저장(output/source_snapshot.json)
    ② ③ 정제    sql/2_3_clean_schema.sql  → clean 스키마 (원본 1:1, 문제 코드·처리 방향 표시)
       문제점    sql/problems.sql          → audit.problem (보고서 표)
    ④ 정규화    sql/4_core_schema.sql     → core 스키마 (새 ERD, 규칙을 제약조건으로)
                sql/4_normalize.sql       → clean 의 유효 행을 core 로 이관
    (선택) 리포트 sql/reports.sql          → output/reports/R1.csv … R7.csv

실행 (mission 폴더에서):
    python refine.py              # 전체 실행
    python refine.py --dry-run    # 조사 + 문제점 표만 보고 아무것도 남기지 않음 (ROLLBACK)
    python refine.py --reports    # 전체 실행 후 R1~R7 결과를 CSV 로 저장

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install "psycopg[binary]" python-dotenv

  - psycopg (3.3.9) + psycopg-binary (3.3.9)
      파이썬에서 PostgreSQL 에 접속해 SQL 을 실행하는 드라이버
  - python-dotenv (1.2.4)  → 코드에서는 `dotenv` 라는 이름으로 import
      저장소 루트의 .env 파일(PGHOST, PGPORT, PGUSER, PGPASSWORD)을 환경변수로 읽는다
      (비밀번호는 코드·출력에 절대 남기지 않는다)
──────────────────────────────────────────────
"""

# ── 파이썬 기본 내장 모듈 ──
import argparse                 # 명령줄 옵션(--dry-run 등) 처리
import csv                      # 리포트 결과를 CSV 로 저장
import json                     # 원본 스냅샷을 JSON 으로 저장
import os                       # 환경변수 읽기
import re                       # reports.sql 을 '--- R1' 표시로 나누기
import sys                      # 오류 시 종료 코드
import time                     # 실행 시간 측정
from pathlib import Path        # 파일 경로 다루기

# ── 외부 라이브러리 ──
import psycopg
from dotenv import load_dotenv
from psycopg import sql         # 스키마·테이블 이름 같은 "식별자"를 안전하게 SQL 에 넣는 도구

# ------------------------------------------------------------
# 설정
# ------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent          # mission 폴더
SQL_DIR = BASE_DIR / "sql"
OUTPUT_DIR = BASE_DIR / "output"
SNAPSHOT_FILE = OUTPUT_DIR / "source_snapshot.json"
REPORT_DIR = OUTPUT_DIR / "reports"

# 실행할 SQL 파일 (순서가 중요). 파일 이름을 바꾸면 여기만 고치면 된다.
CLEAN_SQL = SQL_DIR / "2_3_clean_schema.sql"
PROBLEMS_SQL = SQL_DIR / "problems.sql"
CORE_SQL = SQL_DIR / "4_core_schema.sql"
NORMALIZE_SQL = SQL_DIR / "4_normalize.sql"
REPORTS_SQL = SQL_DIR / "reports.sql"

DEFAULT_DB = "techmarket"
DEFAULT_SOURCE_SCHEMA = "techmarket"

# 원본 테이블 10개와 정렬 기준(해시를 항상 같은 순서로 계산하기 위함)
#   원본에 PK 가 없는 테이블이 많아서 "행 전체를 문자열로 바꾼 값"으로 정렬한다
SOURCE_TABLES = ["category", "member", "product", "coupon", "orders",
                 "order_detail", "payment", "delivery", "review", "cart"]

# 저장소 루트(git-test)의 .env 를 읽는다. 값은 출력하지 않는다.
load_dotenv(BASE_DIR.parent.parent / ".env")
DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": int(os.getenv("PGPORT", "5432")),
    "user": os.getenv("PGUSER", "postgres"),
    "password": os.getenv("PGPASSWORD", ""),
}


# ------------------------------------------------------------
# ① 조사
# ------------------------------------------------------------
def survey(conn, schema):
    """원본 테이블마다 행 수, 컬럼 수, PK/FK/UNIQUE 유무를 표로 출력한다."""
    rows = conn.execute(
        """
        SELECT t.table_name,
               (SELECT count(*) FROM information_schema.columns c
                 WHERE c.table_schema = t.table_schema AND c.table_name = t.table_name) AS cols,
               bool_or(tc.constraint_type = 'PRIMARY KEY') AS has_pk,
               bool_or(tc.constraint_type = 'FOREIGN KEY') AS has_fk,
               bool_or(tc.constraint_type = 'UNIQUE')      AS has_uq
          FROM information_schema.tables t
          LEFT JOIN information_schema.table_constraints tc
                 ON tc.table_schema = t.table_schema AND tc.table_name = t.table_name
         WHERE t.table_schema = %s AND t.table_type = 'BASE TABLE'
         GROUP BY t.table_schema, t.table_name
         ORDER BY t.table_name
        """,
        (schema,),
    ).fetchall()

    print(f"\n① 원본 조사 ({schema} 스키마, 읽기 전용)")
    print(f"{'테이블':<14}{'행 수':>8}{'컬럼':>6}  PK  FK  UNIQUE")
    for name, cols, has_pk, has_fk, has_uq in rows:
        # sql.Identifier : 테이블 이름을 따옴표로 안전하게 감싸 SQL 에 넣는다 (SQL 인젝션 방지)
        cnt = conn.execute(
            sql.SQL("SELECT count(*) FROM {}.{}").format(sql.Identifier(schema), sql.Identifier(name))
        ).fetchone()[0]
        mark = lambda b: " O " if b else " - "     # noqa: E731  (짧은 표시용 함수)
        print(f"{name:<14}{cnt:>8,}{cols:>6} {mark(has_pk)} {mark(has_fk)} {mark(has_uq)}")


def take_snapshot(conn, schema):
    """원본 테이블별 행 수와 내용 해시를 계산한다. (원본이 바뀌지 않았는지 테스트에서 비교)"""
    snap = {}
    for name in SOURCE_TABLES:
        # md5(string_agg(행::text, '' ORDER BY 행::text)) : 모든 행을 정렬해 이어 붙인 문자열의 해시
        #   → 값이 하나라도 바뀌면 해시가 달라진다
        q = sql.SQL(
            "SELECT count(*), md5(string_agg(t::text, '' ORDER BY t::text)) FROM {}.{} AS t"
        ).format(sql.Identifier(schema), sql.Identifier(name))
        cnt, digest = conn.execute(q).fetchone()
        snap[name] = {"rows": cnt, "md5": digest}
    return snap


# ------------------------------------------------------------
# ②~④ 실행
# ------------------------------------------------------------
def run_sql_file(conn, path):
    """SQL 파일 전체를 실행한다. (파라미터가 없으면 psycopg 는 여러 문장을 한 번에 실행할 수 있다)"""
    started = time.perf_counter()
    conn.execute(path.read_text(encoding="utf-8"))
    print(f"   - {path.name:<24} {time.perf_counter() - started:5.1f}초")


def print_problems(conn):
    rows = conn.execute("SELECT code, tbl, cnt, problem FROM audit.problem "
                        "ORDER BY array_position(ARRAY['G','M','C','P','CP','O','D','Y','S','R','K'], "
                        "substring(code from '^[A-Z]+')), substring(code from '\\d+')::int, code").fetchall()
    print(f"\n   문제점 {len(rows)}건 (상위 10건, 전체는 audit.problem)")
    for code, tbl, cnt, problem in sorted(rows, key=lambda r: -r[2])[:10]:
        print(f"   {code:<5}{tbl:<13}{cnt:>6,}  {problem[:50]}")


def print_results(conn):
    """clean 처리 결과와 core 테이블별 행 수를 출력한다."""
    print("\n③ 정제 결과 (테이블별 처리 방향 : 행 수)")
    rows = conn.execute(
        "SELECT src_table, string_agg(action || '=' || rows, ', ' ORDER BY action) "
        "FROM clean.v_summary GROUP BY 1 ORDER BY 1"
    ).fetchall()
    for table, summary in rows:
        print(f"   {table:<14}{summary}")

    print("\n④ core 테이블 행 수 (뷰 제외)")
    tables = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'core' AND table_type = 'BASE TABLE' ORDER BY 1"
    ).fetchall()
    for (name,) in tables:
        cnt = conn.execute(sql.SQL("SELECT count(*) FROM core.{}").format(sql.Identifier(name))).fetchone()[0]
        print(f"   {name:<24}{cnt:>7,}")


def export_reports(conn):
    """reports.sql 을 '--- R1' 같은 표시로 나눠 하나씩 실행하고 CSV 로 저장한다."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    text = REPORTS_SQL.read_text(encoding="utf-8")
    # re.split 에 괄호 그룹을 쓰면 나눈 기준(R1, R2 …)도 결과 리스트에 함께 들어온다
    parts = re.split(r"^--- (R\w+)\s*$", text, flags=re.MULTILINE)
    conn.execute("SET search_path TO core")
    print("\n리포트 저장")
    # parts = [머리말, 'R1', R1 SQL, 'R2', R2 SQL, ...]
    for name, body in zip(parts[1::2], parts[2::2]):
        # 다음 리포트 설명 주석까지 붙어 있으므로 첫 번째 ';' 까지만 실행
        statement = body.split(";")[0]
        cur = conn.execute(statement)
        header = [d.name for d in cur.description]
        data = cur.fetchall()
        out = REPORT_DIR / f"{name}.csv"
        # encoding="utf-8-sig" : 엑셀에서 열어도 한글이 깨지지 않도록 파일 앞에 BOM 표시를 붙임
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(data)
        print(f"   - {out.relative_to(BASE_DIR)} ({len(data)}행)")


# ------------------------------------------------------------
# main
# ------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="테크마켓 DB 정제·정규화")
    parser.add_argument("--db", default=DEFAULT_DB, help="DB 이름 (기본 techmarket)")
    parser.add_argument("--source-schema", default=DEFAULT_SOURCE_SCHEMA, help="원본 스키마 (기본 techmarket)")
    parser.add_argument("--dry-run", action="store_true", help="조사와 문제점 표만 출력하고 ROLLBACK")
    parser.add_argument("--reports", action="store_true", help="실행 후 R1~R7 결과를 CSV 로 저장")
    args = parser.parse_args()

    if args.source_schema != DEFAULT_SOURCE_SCHEMA:
        # SQL 파일들이 techmarket.테이블 로 원본을 읽으므로 다른 스키마는 아직 지원하지 않는다
        sys.exit(f"원본 스키마는 '{DEFAULT_SOURCE_SCHEMA}' 만 지원합니다 (SQL 파일이 이 이름으로 원본을 읽음)")

    try:
        conn = psycopg.connect(**DB_CONFIG, dbname=args.db)
    except psycopg.OperationalError as e:
        sys.exit(f"DB({args.db}) 에 접속할 수 없습니다: {e}")

    with conn:
        survey(conn, args.source_schema)
        conn.commit()

        # 스냅샷은 실제 실행 때만 저장 (dry-run 은 아무것도 남기지 않음)
        if not args.dry_run:
            OUTPUT_DIR.mkdir(exist_ok=True)
            snap = take_snapshot(conn, args.source_schema)
            SNAPSHOT_FILE.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"\n   원본 스냅샷 저장: {SNAPSHOT_FILE.relative_to(BASE_DIR)}")

        print("\n②~④ 실행 (한 트랜잭션)")
        try:
            # psycopg 는 기본적으로 첫 SQL 실행 때 트랜잭션을 시작하고 commit() 전까지 유지한다
            run_sql_file(conn, CLEAN_SQL)
            run_sql_file(conn, PROBLEMS_SQL)
            print_problems(conn)
            if args.dry_run:
                conn.rollback()
                print("\n--dry-run : 모든 변경을 취소했습니다 (ROLLBACK)")
                return
            run_sql_file(conn, CORE_SQL)
            run_sql_file(conn, NORMALIZE_SQL)
            conn.commit()      # 주문 총액 검증(지연 트리거)이 이 시점에 실행된다
        except psycopg.Error as e:
            conn.rollback()
            sys.exit(f"\n실행 실패 → 전부 취소(ROLLBACK)했습니다.\n{e}")

        print_results(conn)
        if args.reports:
            export_reports(conn)
            conn.rollback()    # 리포트는 읽기만 하므로 저장할 변경 없음


if __name__ == "__main__":
    main()
