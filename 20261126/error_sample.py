data = """김대훈, 85, 90, 78
김재철, 92, 88,
박지은, 
이우정, 70, 65, 80
한성주, 100, 98, 98, 98"""



def parse_line(line):
    parts = line.split(",")
    name = parts[0]
    scores = [int(s) for s in parts[1:] if s.strip()]
    return {"name": name, "scores": scores}

def average(scores):
    if not scores:
        return 0
    return sum(scores) / len(scores)

def get_grade(avg):
    if avg >= 90:
        grade = "A"
    elif avg >= 80:
        grade = "B"
    elif avg >= 70:
        grade = "C"
    else:
        grade = "F"
    return grade


def build_report(students):
    report = []
    for s in students:
        avg = average(s["scores"])
        report.append({"name": s["name"], "avg": avg,
                       "grade": get_grade(avg)})
    return report

def print_report(report):
    report.sort(key=lambda r: r["avg"], reverse=True)
    for rank, r in enumerate(report, start=1):
        print(f"{rank}등 {r['name']:4} 평균 {r['avg']:.1f} 등급" + r['grade'])
    best = report[0]
    print("최고점", best['name'])

students = [parse_line(line) for line in data.split("\n")]
report = build_report(students)
print_report(report)