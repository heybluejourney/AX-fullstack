"""
제주도 vs 전국 아파트 분양 비교 분석

applyhome_to_db.py 로 budongsan DB 에 적재한 청약홈 데이터를 SQL 로 집계해서
아래 3가지를 "전국 / 제주 / 제주 제외 전국" 으로 나눠 비교 출력합니다.

  1. 공고 수        : 분양 공고가 몇 건 나왔는지 (연도별 포함)
  2. 공급 평형      : 공급되는 집의 평균 크기 (평)
  3. 분양가         : 주택형 평균 분양가, 평당 분양가 (연도별·평형대별 포함)

[분석 기준] ─ 숫자를 해석할 때 꼭 알아야 하는 전제
  - 공고 수는 모든 공고(임대 포함) 기준.
  - 평형·분양가는 "분양주택" 만 사용 (임대주택의 금액은 보증금이라 분양가와 성격이 다름).
  - 주택형 중 is_valid = TRUE 인 행만 사용 (금액 미입력·오타 같은 이상값 제외, 기준은 applyhome_to_db.py 참고)
  - 분양가 = 분양최고금액 (같은 주택형 안에서 층/동에 따라 가격이 다르며, 그중 최고가)
  - 단순 평균   : 주택형 1개를 1표로 계산
    세대 가중 평균: 세대수가 많은 주택형에 더 큰 비중 (실제로 공급된 집 전체의 평균에 가까움)
  - 전국 평균에는 제주도 포함. "제주 제외" 는 제주를 뺀 나머지 지역 평균.

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install "psycopg[binary]" python-dotenv

  - psycopg (3.3.9) + psycopg-binary (3.3.9) : PostgreSQL 접속, SQL 실행
  - python-dotenv (1.2.4)                    : .env 의 DB 접속 정보 읽기 (applyhome_to_db.py 에서 처리)

  ※ argparse 는 파이썬 기본 내장 모듈
──────────────────────────────────────────────

실행 방법 (20261203 폴더에서, applyhome_to_db.py 로 데이터를 먼저 적재해 둘 것):
    python data_pipeline/analyze_jeju.py
    python data_pipeline/analyze_jeju.py --region 서울     # 제주 대신 다른 지역과 비교
"""

# ── 파이썬 기본 내장 모듈 (설치 불필요) ──
import argparse   # 명령줄 옵션(--region 등) 처리

# ── 외부 라이브러리 (pip install 필요) ──
import psycopg    # PostgreSQL 접속

# ── 같은 폴더의 우리 코드 ──
# DB 접속 정보(.env 읽기)를 한 곳에서 관리하기 위해 적재 스크립트의 설정을 재사용한다.
# (import 해도 applyhome_to_db.py 의 main() 은 실행되지 않음 → if __name__ == "__main__" 덕분)
from applyhome_to_db import DB_CONFIG, DEFAULT_DB

# ──────────────────────────────────────────────
# 분석용 공통 SQL
# ──────────────────────────────────────────────
# CTE(WITH 절): 긴 SQL 을 "임시 테이블에 이름 붙이기" 로 나눠서 읽기 쉽게 하는 문법
# 공고(apt_subscription) + 주택형(apt_subscription_model) 을 JOIN 해서 분석에 쓸 행만 남긴다.
#   USING (a, b): 두 테이블에서 이름이 같은 a, b 컬럼으로 연결 (ON t1.a = t2.a AND t1.b = t2.b 와 같음)
#   %(region)s  : 비교할 지역 이름이 들어갈 자리 (값을 따로 넘겨서 SQL 인젝션 방지)
MODEL_BASE = """
WITH base AS (
    SELECT
        a.subscrpt_area_nm = %(region)s           AS is_target,  -- 비교 지역(제주)이면 TRUE
        EXTRACT(YEAR FROM a.rcrit_pblanc_de)::int  AS yr,         -- 모집공고 연도. ::int 는 정수로 형변환
        m.suply_pyeong,
        m.lttot_top_amount,
        m.price_per_pyeong,
        m.tot_hshldco
    FROM apt_subscription a
    JOIN apt_subscription_model m USING (house_manage_no, pblanc_no)
    WHERE a.rent_secd_nm = '분양주택'
      AND m.is_valid
)
"""

# 평균을 "전국 / 지역 / 지역 제외" 세 칸으로 동시에 계산하는 SQL 조각을 만들어 주는 함수.
#   avg(x) FILTER (WHERE 조건): 조건에 맞는 행만으로 평균 → GROUP BY 없이 한 줄에 여러 그룹 계산 가능
#   세대 가중 평균 = sum(값 × 세대수) / sum(세대수)
#   NULLIF(a, 0): a 가 0 이면 NULL → 0 으로 나누기 에러 방지
def three_way(expr, weighted=False):
    groups = ["TRUE", "is_target", "NOT is_target"]  # 전국, 지역, 지역 제외
    if weighted:
        return ", ".join(
            f"sum({expr} * tot_hshldco) FILTER (WHERE {g}) / NULLIF(sum(tot_hshldco) FILTER (WHERE {g}), 0)"
            for g in groups
        )
    return ", ".join(f"avg({expr}) FILTER (WHERE {g})" for g in groups)


# ──────────────────────────────────────────────
# 출력 도우미
# ──────────────────────────────────────────────
def fmt(value, digits=1):
    """숫자를 천 단위 쉼표 + 소수점 자릿수로 표시. None 은 '-'"""
    if value is None:
        return "-"
    return f"{float(value):,.{digits}f}"


def diff_pct(target, nation):
    """지역이 전국보다 몇 % 높은지/낮은지"""
    if target is None or not nation:
        return "-"
    pct = (float(target) / float(nation) - 1) * 100
    return f"{pct:+.1f}%"  # +: 양수에도 + 기호를 붙임


def print_table(title, headers, rows):
    """간단한 표 출력. 각 열 너비는 가장 긴 글자에 맞춘다."""
    print(f"\n■ {title}")
    # 한글은 화면에서 2칸을 차지하므로 너비 계산 시 2로 센다
    width = lambda s: sum(2 if ord(ch) > 0x1100 else 1 for ch in str(s))
    cols = [max(width(x) for x in col) for col in zip(headers, *rows)]  # zip(*rows): 행 → 열로 뒤집기
    pad = lambda s, w: " " * (w - width(s)) + str(s)                   # 오른쪽 정렬
    line = "  " + "-" * (sum(cols) + 3 * (len(cols) - 1))
    print("  " + " | ".join(pad(h, w) for h, w in zip(headers, cols)))
    print(line)
    for r in rows:
        print("  " + " | ".join(pad(v, w) for v, w in zip(r, cols)))


# ──────────────────────────────────────────────
# 분석 1. 공고 수
# ──────────────────────────────────────────────
def notice_counts(conn, region):
    # count(*) FILTER (WHERE ...): 조건에 맞는 행만 센다
    total = conn.execute(
        """
        SELECT count(*),
               count(*) FILTER (WHERE subscrpt_area_nm = %(region)s),
               count(*) FILTER (WHERE rent_secd_nm = '분양주택'),
               count(*) FILTER (WHERE rent_secd_nm = '분양주택' AND subscrpt_area_nm = %(region)s),
               count(DISTINCT subscrpt_area_nm)
        FROM apt_subscription
        """,
        {"region": region},
    ).fetchone()
    all_n, reg_n, sale_n, reg_sale_n, n_areas = total
    print_table(
        "공고 수 (전체 기간)",
        ["구분", "전국", region, f"{region} 비중", f"지역평균({n_areas}개 시도)"],
        [
            ["전체 공고", f"{all_n:,}", f"{reg_n:,}", f"{reg_n / all_n * 100:.1f}%", fmt(all_n / n_areas)],
            ["분양주택 공고", f"{sale_n:,}", f"{reg_sale_n:,}", f"{reg_sale_n / sale_n * 100:.1f}%", fmt(sale_n / n_areas)],
        ],
    )

    yearly = conn.execute(
        """
        SELECT EXTRACT(YEAR FROM rcrit_pblanc_de)::int AS yr,
               count(*),
               count(*) FILTER (WHERE subscrpt_area_nm = %(region)s),
               sum(tot_suply_hshldco),
               sum(tot_suply_hshldco) FILTER (WHERE subscrpt_area_nm = %(region)s)
        FROM apt_subscription
        GROUP BY yr ORDER BY yr
        """,
        {"region": region},
    ).fetchall()
    print_table(
        "연도별 공고 수 / 공급 세대수",
        ["연도", "전국 공고", f"{region} 공고", f"{region} 비중", "전국 세대", f"{region} 세대"],
        [
            [yr, f"{n:,}", f"{rn:,}", f"{rn / n * 100:.1f}%", f"{h or 0:,}", f"{rh or 0:,}"]
            for yr, n, rn, h, rh in yearly
        ],
    )


# ──────────────────────────────────────────────
# 분석 2 + 3. 공급 평형 / 분양가 (전체 기간)
# ──────────────────────────────────────────────
def size_and_price(conn, region):
    row = conn.execute(
        MODEL_BASE
        + f"""
        SELECT
            count(*) FILTER (WHERE TRUE), count(*) FILTER (WHERE is_target), count(*) FILTER (WHERE NOT is_target),
            {three_way("suply_pyeong")},
            {three_way("suply_pyeong", weighted=True)},
            {three_way("lttot_top_amount")},
            {three_way("price_per_pyeong")},
            {three_way("price_per_pyeong", weighted=True)}
        FROM base
        """,
        {"region": region},
    ).fetchone()

    # 결과 한 줄을 3개씩 끊어서 (전국, 지역, 지역제외) 묶음으로 만든다
    # row[i:i+3]: 리스트 자르기(슬라이싱) → i 번째부터 3개
    groups = [row[i:i + 3] for i in range(0, len(row), 3)]
    counts, pyeong, pyeong_w, amount, ppp, ppp_w = groups

    def line(label, vals, digits=1, unit=""):
        nation, target, others = vals
        return [label, fmt(nation, digits) + unit, fmt(target, digits) + unit,
                fmt(others, digits) + unit, diff_pct(target, nation)]

    headers = ["항목", "전국", region, f"{region} 제외", f"{region} vs 전국"]
    print_table(
        "공급 평형 / 분양가 (분양주택, 전체 기간)",
        headers,
        [
            ["분석 주택형 수", *(f"{c:,}" for c in counts), "-"],   # *(...): 묶음을 풀어서 리스트에 넣음
            line("평균 공급평형 (단순)", pyeong, 1, "평"),
            line("평균 공급평형 (세대가중)", pyeong_w, 1, "평"),
            line("평균 분양가 (주택형)", amount, 0, "만원"),
            line("평당 분양가 (단순)", ppp, 0, "만원"),
            line("평당 분양가 (세대가중)", ppp_w, 0, "만원"),
        ],
    )


# ──────────────────────────────────────────────
# 분석 3-1. 연도별 평당 분양가
# ──────────────────────────────────────────────
def yearly_price(conn, region):
    rows = conn.execute(
        MODEL_BASE
        + f"""
        SELECT yr,
               count(*) FILTER (WHERE is_target),
               {three_way("price_per_pyeong")},
               {three_way("suply_pyeong")}
        FROM base
        GROUP BY yr ORDER BY yr
        """,
        {"region": region},
    ).fetchall()
    print_table(
        "연도별 평당 분양가 / 평균 공급평형 (분양주택, 단순평균)",
        ["연도", f"{region} 주택형", "전국 평당가", f"{region} 평당가", "차이", "전국 평형", f"{region} 평형"],
        [
            [yr, f"{rc:,}", fmt(pn, 0), fmt(pt, 0), diff_pct(pt, pn), fmt(sn), fmt(st)]
            for yr, rc, pn, pt, _po, sn, st, _so in rows   # _ 로 시작하는 이름: "안 쓰는 값" 이라는 관례
        ],
    )


# ──────────────────────────────────────────────
# 분석 3-2. 평형대별 평당 분양가 (같은 크기끼리 비교)
# ──────────────────────────────────────────────
def price_by_size(conn, region):
    # 큰 집이 많은 지역은 평균 분양가가 높게 나오므로, 크기대를 나눠서 같은 조건끼리 비교한다.
    # CASE WHEN ... THEN ... END: SQL 의 if 문
    rows = conn.execute(
        MODEL_BASE
        + f"""
        SELECT
            CASE WHEN suply_pyeong < 20 THEN '1) 20평 미만'
                 WHEN suply_pyeong < 30 THEN '2) 20평대'
                 WHEN suply_pyeong < 40 THEN '3) 30평대'
                 ELSE '4) 40평 이상' END AS size_band,
            count(*) FILTER (WHERE TRUE), count(*) FILTER (WHERE is_target),
            {three_way("price_per_pyeong")},
            {three_way("lttot_top_amount")}
        FROM base
        GROUP BY size_band ORDER BY size_band
        """,
        {"region": region},
    ).fetchall()
    print_table(
        "평형대별 분양가 (분양주택, 전체 기간)",
        ["평형대", "전국 수", f"{region} 수", "전국 평당가", f"{region} 평당가", "차이", "전국 분양가", f"{region} 분양가"],
        [
            [band[3:], f"{n:,}", f"{rn:,}", fmt(pn, 0), fmt(pt, 0), diff_pct(pt, pn), fmt(an, 0), fmt(at, 0)]
            for band, n, rn, pn, pt, _po, an, at, _ao in rows
        ],
    )


# ──────────────────────────────────────────────
# 실행
# ──────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="지역 vs 전국 아파트 분양 비교")
    parser.add_argument("--region", default="제주", help="비교할 지역 (공급지역명, 기본: 제주)")
    parser.add_argument("--db", default=DEFAULT_DB, help=f"데이터베이스 이름 (기본: {DEFAULT_DB})")
    args = parser.parse_args()

    with psycopg.connect(**DB_CONFIG, dbname=args.db) as conn:
        period = conn.execute(
            "SELECT min(rcrit_pblanc_de), max(rcrit_pblanc_de) FROM apt_subscription"
        ).fetchone()
        print(f"[{args.region} vs 전국 아파트 분양 비교]  데이터 기간: {period[0]} ~ {period[1]}")
        print("  ※ 분양가 = 주택형별 분양최고금액(만원), 평당가 = 분양가 ÷ 공급평형, 평형 = 공급면적 ÷ 3.3058")

        notice_counts(conn, args.region)
        size_and_price(conn, args.region)
        yearly_price(conn, args.region)
        price_by_size(conn, args.region)


if __name__ == "__main__":
    main()
