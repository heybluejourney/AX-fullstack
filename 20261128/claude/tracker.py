"""작업 시간·비용 트래커.

사용법:
    python tracker.py add "작업명" --minutes 15 --cost 0.42
    python tracker.py summary [--est-minutes 20 --est-cost 0.33]
"""
import argparse
import csv
import os
from datetime import datetime

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "log.csv")
FIELDS = ["date", "task", "minutes", "cost"]


def add(task, minutes, cost):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({"date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "task": task, "minutes": minutes, "cost": cost})
    print(f"기록됨: {task} ({minutes}분, ${cost:.2f})")


def read():
    if not os.path.exists(LOG):
        return []
    with open(LOG, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def summary(est_minutes=None, est_cost=None):
    rows = read()
    if not rows:
        print("기록이 없습니다.")
        return
    total_m = sum(float(r["minutes"]) for r in rows)
    total_c = sum(float(r["cost"]) for r in rows)
    for r in rows:
        print(f"{r['date']}  {r['task']:<20} {float(r['minutes']):>6.1f}분  ${float(r['cost']):.2f}")
    print("-" * 48)
    print(f"합계: {total_m:.1f}분, ${total_c:.2f}")
    if est_minutes is not None:
        print(f"시간 예측 대비: {total_m - est_minutes:+.1f}분 (예측 {est_minutes}분)")
    if est_cost is not None:
        print(f"비용 예측 대비: {total_c - est_cost:+.2f}$ (예측 ${est_cost:.2f})")


def main():
    p = argparse.ArgumentParser(description="작업 시간·비용 트래커")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="작업 기록 추가")
    a.add_argument("task")
    a.add_argument("--minutes", type=float, required=True)
    a.add_argument("--cost", type=float, required=True)

    s = sub.add_parser("summary", help="요약 보기")
    s.add_argument("--est-minutes", type=float)
    s.add_argument("--est-cost", type=float)

    args = p.parse_args()
    if args.cmd == "add":
        add(args.task, args.minutes, args.cost)
    else:
        summary(args.est_minutes, args.est_cost)


if __name__ == "__main__":
    main()
