"""
평균 분양가 최고·최저 공고 TOP 3 + 제주 vs 전국 평균 비교 (시각화)

budongsan DB 의 청약홈 데이터로 아래 내용을 계산해서 콘솔 표와 그래프(PNG)로 보여줍니다.
  1. 전국에서 평균 분양가가 가장 높은 공고 3개 / 가장 낮은 공고 3개
  2. 제주에서 평균 분양가가 가장 높은 공고 3개 / 가장 낮은 공고 3개
  3. 공고 평균 분양가·평당 분양가: 제주 vs 전국

[용어]
  - 공고 평균 분양가 = 그 공고에 속한 주택형들의 분양최고금액 평균 (예: 59㎡ 5억, 84㎡ 7억 → 6억)
  - 전국/제주 평균  = 위 "공고 평균 분양가" 를 다시 공고끼리 평균 낸 값 (공고 1건 = 1표)
  - 분양주택 + is_valid(이상값 아님) 주택형만 사용 (analyze_jeju.py 와 같은 기준)

결과 그래프: data_pipeline/output/price_top_bottom.png

──────────────────────────────────────────────
[설치한 라이브러리]
    pip install matplotlib "psycopg[binary]" python-dotenv

  - matplotlib (3.11.2)
      파이썬의 대표적인 그래프 그리기 라이브러리. 막대·선 그래프를 그려서 이미지로 저장한다.
      (설치하면 numpy 등 matplotlib 이 필요로 하는 라이브러리도 함께 설치됨)
  - psycopg (3.3.9) + psycopg-binary (3.3.9) : PostgreSQL 접속, SQL 실행
  - python-dotenv (1.2.4)                    : .env 의 DB 접속 정보 읽기 (applyhome_to_db.py 에서 처리)

  ※ argparse, pathlib 은 파이썬 기본 내장 모듈
──────────────────────────────────────────────

실행 방법 (20261203 폴더에서, applyhome_to_db.py 로 데이터를 먼저 적재해 둘 것):
    python data_pipeline/visualize_price.py
    python data_pipeline/visualize_price.py --region 서울    # 제주 대신 다른 지역
"""

# ── 파이썬 기본 내장 모듈 (설치 불필요) ──
import argparse            # 명령줄 옵션 처리
from pathlib import Path   # 파일 경로 다루기

# ── 외부 라이브러리 (pip install 필요) ──
import matplotlib
matplotlib.use("Agg")      # Agg: 화면 창을 띄우지 않고 이미지 파일로만 그리는 모드 (서버/터미널에서도 동작)
import matplotlib.pyplot as plt   # pyplot: 그래프를 그리는 함수 모음. 관례적으로 plt 로 줄여 씀
from matplotlib.lines import Line2D    # 범례에 "선" 모양 표시용
from matplotlib.patches import Patch   # 범례에 "색 칸" 모양 표시용
import psycopg

# ── 같은 폴더의 우리 코드 ── (DB 접속 정보 재사용)
from applyhome_to_db import DB_CONFIG, DEFAULT_DB

OUTPUT_DIR = Path(__file__).resolve().parent / "output"

# ──────────────────────────────────────────────
# 그래프 색상 (데이터 시각화 기본 팔레트, 색약 구분 검증 통과)
#   색은 "누구의 데이터인가" 를 나타낸다 → 전국은 항상 파랑, 지역(제주)은 항상 주황
#   글자는 데이터 색을 쓰지 않고 검정/회색 글자색만 쓴다 (밝은 주황 글자는 읽기 어려움)
# ──────────────────────────────────────────────
COLOR_NATION = "#257de0"     # 전국 (파랑)
COLOR_REGION = "#f47230"     # 비교 지역 (주황)
TEXT_PRIMARY = "#191919"     # 본문 글자
TEXT_SECONDARY = "#666666"   # 보조 글자 (축 눈금, 부제목)
GRID = "#e7e7e7"             # 눈금선 (연한 회색, 실선)
BASELINE = "#c2c2c2"         # 0 기준선

# 한글 글꼴 설정: matplotlib 기본 글꼴은 한글이 없어서 □□□ 로 깨진다.
# Malgun Gothic(맑은 고딕)은 윈도우 기본 한글 글꼴
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False   # 한글 글꼴에서 마이너스(-) 기호가 깨지는 문제 방지


# ──────────────────────────────────────────────
# 데이터 조회 (SQL)
# ──────────────────────────────────────────────
# 공고별 평균 분양가를 계산하는 공통 CTE
#   GROUP BY 공고 → 공고 1건당 1행: 평균 분양가, 평균 평당가, 주택형 수
NOTICE_PRICE = """
WITH notice_price AS (
    SELECT
        a.house_nm,
        a.subscrpt_area_nm                  AS area,
        a.rcrit_pblanc_de                   AS pblanc_de,
        count(*)                            AS n_types,      -- 이 공고의 주택형 수
        avg(m.lttot_top_amount)             AS avg_price,    -- 공고 평균 분양가 (만원)
        avg(m.price_per_pyeong)             AS avg_ppp       -- 공고 평균 평당가 (만원)
    FROM apt_subscription a
    JOIN apt_subscription_model m USING (house_manage_no, pblanc_no)
    WHERE a.rent_secd_nm = '분양주택' AND m.is_valid
    GROUP BY a.house_manage_no, a.pblanc_no, a.house_nm, a.subscrpt_area_nm, a.rcrit_pblanc_de
)
"""


def top_bottom(conn, region=None, n=3):
    """평균 분양가 상위 n개, 하위 n개 공고. region 이 None 이면 전국."""
    # region 이 있으면 WHERE 조건을 붙이고, 없으면 빈 문자열
    where = "WHERE area = %(region)s" if region else ""
    query = NOTICE_PRICE + f"""
        SELECT house_nm, area, pblanc_de, n_types, avg_price
        FROM notice_price {where}
        ORDER BY avg_price {{order}}
        LIMIT %(n)s
    """
    # {{order}}: f-string 안에서 중괄호를 글자 그대로 쓰려면 두 번 쓴다 → 아래 .format 으로 채움
    params = {"region": region, "n": n}
    top = conn.execute(query.format(order="DESC"), params).fetchall()   # DESC: 큰 값부터 (내림차순)
    bottom = conn.execute(query.format(order="ASC"), params).fetchall() # ASC: 작은 값부터 (오름차순)
    return top, bottom


def averages(conn, region):
    """공고 기준 평균: (전국 평균분양가, 지역 평균분양가, 전국 평당가, 지역 평당가, 전국 공고수, 지역 공고수)"""
    return conn.execute(
        NOTICE_PRICE
        + """
        SELECT avg(avg_price),
               avg(avg_price) FILTER (WHERE area = %(region)s),
               avg(avg_ppp),
               avg(avg_ppp)   FILTER (WHERE area = %(region)s),
               count(*),
               count(*)       FILTER (WHERE area = %(region)s)
        FROM notice_price
        """,
        {"region": region},
    ).fetchone()


# ──────────────────────────────────────────────
# 콘솔 출력
# ──────────────────────────────────────────────
def eok(manwon):
    """만원 → 억원 글자. 예) 105000 → '10.5억'"""
    return f"{float(manwon) / 10000:,.1f}억"


def print_rank(title, rows):
    print(f"\n■ {title}")
    for i, (name, area, de, n_types, price) in enumerate(rows, start=1):  # enumerate: 순번과 값을 같이 꺼냄
        print(f"  {i}. {eok(price):>8}  {name}  ({area}, {de}, 주택형 {n_types}개)")


# ──────────────────────────────────────────────
# 그래프 그리기
# ──────────────────────────────────────────────
def short_label(name, area, de, limit=16):
    """막대 옆에 붙일 이름: 너무 긴 주택명은 줄이고, 둘째 줄에 지역·연도"""
    if len(name) > limit:
        name = name[: limit - 1] + "…"   # [:n] 앞에서 n글자만 자르기
    return f"{name}\n{area} · {de.year}"


def style_axes(ax):
    """눈금선·테두리를 연하게 정리해서 데이터(막대)가 돋보이게 한다."""
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)        # spines: 그래프 테두리 선
    ax.spines["bottom"].set_color(BASELINE)
    ax.grid(axis="x", color=GRID, linewidth=1)    # 세로 눈금선만 (막대 길이 읽기용)
    ax.set_axisbelow(True)                        # 눈금선을 막대 뒤로 보냄
    ax.tick_params(colors=TEXT_SECONDARY, length=0, labelsize=9)
    ax.tick_params(axis="y", labelcolor=TEXT_PRIMARY)


def draw_rank(ax, rows, color, title, ref_lines, xmax):
    """공고 3개를 가로 막대로 그리고, 전국/지역 평균을 세로 기준선으로 표시"""
    labels = [short_label(r[0], r[1], r[2]) for r in rows]
    values = [float(r[4]) / 10000 for r in rows]  # 만원 → 억원
    y = list(range(len(rows)))

    # barh: 가로 막대. height=0.45 → 막대를 얇게 (칸을 꽉 채우지 않고 여백을 둠)
    ax.barh(y, values, height=0.45, color=color, zorder=3)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()   # 1위가 맨 위에 오도록 위아래 뒤집기

    # 막대 끝에 값 표시 (색이 아니라 숫자로도 읽을 수 있게)
    for yi, v in zip(y, values):
        ax.text(v + xmax * 0.01, yi, f"{v:,.1f}억", va="center", fontsize=9, color=TEXT_PRIMARY)

    # 평균 기준선: axvline = 세로선. 두 선이 가까워 글자가 겹치므로 이름은 그림 위쪽 범례에 적는다
    for value, line_color, _name in ref_lines:
        ax.axvline(float(value) / 10000, color=line_color, linewidth=2, zorder=4)

    ax.set_xlim(0, xmax)
    ax.set_title(title, loc="left", fontsize=11, color=TEXT_PRIMARY, pad=8)
    ax.xaxis.set_major_formatter(lambda x, _pos: f"{x:,.0f}억")  # 축 눈금에 '억' 단위
    style_axes(ax)


def draw_compare(ax, nation, target, region, title, unit_fmt, axis_fmt):
    """전국 vs 지역 평균을 막대 2개로 비교

    unit_fmt: 막대 끝 값 글자 모양,  axis_fmt: 축 눈금 글자 모양
    """
    names = ["전국", region]
    values = [float(nation), float(target)]
    ax.barh(names, values, height=0.35, color=[COLOR_NATION, COLOR_REGION], zorder=3)
    ax.invert_yaxis()
    xmax = max(values) * 1.3
    for yi, v in enumerate(values):
        ax.text(v + xmax * 0.01, yi, unit_fmt(v), va="center", fontsize=10, color=TEXT_PRIMARY)
    # 지역이 전국보다 몇 % 높은지/낮은지
    pct = (values[1] / values[0] - 1) * 100
    ax.set_title(f"{title}   {region} {pct:+.1f}%", loc="left", fontsize=11, color=TEXT_PRIMARY, pad=8)
    ax.set_xlim(0, xmax)
    ax.xaxis.set_major_formatter(axis_fmt)   # 축 눈금 글자 모양 (함수를 넘기면 눈금마다 호출됨)
    style_axes(ax)


def make_chart(region, nat_top, nat_bottom, reg_top, reg_bottom, avg, out_path):
    avg_nat, avg_reg, ppp_nat, ppp_reg, n_nat, n_reg = avg
    refs = [(avg_nat, COLOR_NATION, "전국 평균"), (avg_reg, COLOR_REGION, f"{region} 평균")]

    # subplots(행, 열): 여러 그래프를 격자로 배치. figsize=(가로, 세로) 인치
    # height_ratios: 행마다 높이 비율 (마지막 비교 행은 막대가 2개라 낮게)
    fig, axes = plt.subplots(
        3, 2, figsize=(13, 11), gridspec_kw={"height_ratios": [3, 3, 1.6]}, facecolor="white"
    )

    # 같은 행의 두 그래프는 x축 범위를 같게 맞춘다 → 전국과 제주 막대 길이를 바로 비교 가능
    top_max = max(float(r[4]) for r in nat_top + reg_top) / 10000 * 1.18
    bottom_max = max(float(avg_nat), float(avg_reg)) / 10000 * 1.18  # 최저 공고는 평균선까지 보이게

    draw_rank(axes[0][0], nat_top, COLOR_NATION, "전국 · 평균 분양가 최고 3", refs, top_max)
    draw_rank(axes[0][1], reg_top, COLOR_REGION, f"{region} · 평균 분양가 최고 3", refs, top_max)
    draw_rank(axes[1][0], nat_bottom, COLOR_NATION, "전국 · 평균 분양가 최저 3", refs, bottom_max)
    draw_rank(axes[1][1], reg_bottom, COLOR_REGION, f"{region} · 평균 분양가 최저 3", refs, bottom_max)

    # lambda 인자: 결과값: 이름 없는 짧은 함수. 숫자를 어떤 글자로 보여줄지 정해서 넘긴다
    draw_compare(axes[2][0], avg_nat, avg_reg, region, "공고 평균 분양가",
                 unit_fmt=lambda v: f"{v / 10000:,.2f}억",
                 axis_fmt=lambda x, _pos: f"{x / 10000:,.0f}억")
    draw_compare(axes[2][1], ppp_nat, ppp_reg, region, "공고 평균 평당 분양가",
                 unit_fmt=lambda v: f"{v:,.0f}만원",
                 axis_fmt=lambda x, _pos: f"{x:,.0f}만")

    fig.suptitle(f"아파트 평균 분양가: 최고·최저 공고와 {region} vs 전국",
                 x=0.01, ha="left", fontsize=15, color=TEXT_PRIMARY, fontweight="bold")
    fig.text(0.01, 0.945,
             f"청약홈 분양주택 공고 기준 · 공고 평균 분양가 = 주택형별 분양최고금액의 평균 · "
             f"공고 수 전국 {n_nat:,}건 / {region} {n_reg:,}건",
             fontsize=9.5, color=TEXT_SECONDARY)

    # 범례: 막대 색(누구의 공고인지)과 기준선(평균)의 뜻을 한 곳에 정리
    #   Patch = 색 칸(막대용), Line2D = 선 모양(기준선용) 범례 표시
    handles = [
        Patch(color=COLOR_NATION, label="전국 공고"),
        Patch(color=COLOR_REGION, label=f"{region} 공고"),
        Line2D([], [], color=COLOR_NATION, linewidth=2, label=f"전국 평균 {eok(avg_nat)} (세로선)"),
        Line2D([], [], color=COLOR_REGION, linewidth=2, label=f"{region} 평균 {eok(avg_reg)} (세로선)"),
    ]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, 0.935), ncol=4,
               frameon=False, fontsize=10, labelcolor=TEXT_PRIMARY, handlelength=1.6)

    # tight_layout: 그래프끼리 글자가 겹치지 않게 간격 자동 조정. rect 로 위쪽 제목 자리 남김
    fig.tight_layout(rect=(0, 0, 1, 0.90), h_pad=2.5, w_pad=3)
    out_path.parent.mkdir(exist_ok=True)   # output 폴더가 없으면 생성
    fig.savefig(out_path, dpi=150)         # dpi: 해상도 (클수록 선명, 파일도 커짐)
    plt.close(fig)                          # 메모리 정리


# ──────────────────────────────────────────────
# 실행
# ──────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="평균 분양가 최고·최저 공고 + 지역 vs 전국 시각화")
    parser.add_argument("--region", default="제주", help="비교할 지역 (기본: 제주)")
    parser.add_argument("--db", default=DEFAULT_DB, help=f"데이터베이스 이름 (기본: {DEFAULT_DB})")
    args = parser.parse_args()

    with psycopg.connect(**DB_CONFIG, dbname=args.db) as conn:
        nat_top, nat_bottom = top_bottom(conn)
        reg_top, reg_bottom = top_bottom(conn, args.region)
        avg = averages(conn, args.region)

    print_rank("전국 평균 분양가 최고 3", nat_top)
    print_rank("전국 평균 분양가 최저 3", nat_bottom)
    print_rank(f"{args.region} 평균 분양가 최고 3", reg_top)
    print_rank(f"{args.region} 평균 분양가 최저 3", reg_bottom)

    avg_nat, avg_reg, ppp_nat, ppp_reg, n_nat, n_reg = avg
    print(f"\n■ {args.region} vs 전국 (공고 기준 평균)")
    print(f"  공고 평균 분양가 : 전국 {eok(avg_nat)} / {args.region} {eok(avg_reg)}"
          f"  ({(float(avg_reg) / float(avg_nat) - 1) * 100:+.1f}%)")
    print(f"  공고 평균 평당가 : 전국 {float(ppp_nat):,.0f}만원 / {args.region} {float(ppp_reg):,.0f}만원"
          f"  ({(float(ppp_reg) / float(ppp_nat) - 1) * 100:+.1f}%)")

    out_path = OUTPUT_DIR / "price_top_bottom.png"
    make_chart(args.region, nat_top, nat_bottom, reg_top, reg_bottom, avg, out_path)
    print(f"\n그래프 저장: {out_path}")


if __name__ == "__main__":
    main()
