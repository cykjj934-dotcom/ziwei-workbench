"""生成可复现的差分测试用例（固定种子 20261127）。"""
import json, random
from pathlib import Path
from lunar_python import LunarYear

rng = random.Random(20261127)
cases = []
def add(y, m, d, t, g, tag=""):
    cases.append({"solar": f"{y:04d}-{m:02d}-{d:02d}", "timeIndex": t, "gender": g, "tag": tag})

# 1) 200 随机
for _ in range(200):
    add(rng.randint(1950, 2015), rng.randint(1, 12), rng.randint(1, 28), rng.randint(0, 11),
        rng.choice(["男", "女"]), "random")
# 2) 十天干 × 十二时辰覆盖（用固定年月的连续 120 天）
import datetime as dt
base = dt.date(1995, 3, 1)
for i in range(120):
    d = base + dt.timedelta(days=i)
    add(d.year, d.month, d.day, i % 12, "男" if i % 2 == 0 else "女", "coverage")
# 3) 闰月（每个闰月取中段一天）
added = 0
for y in range(1950, 2016):
    for m in LunarYear.fromYear(y).getMonths():
        if m.isLeap() and added < 30:
            jd = m.getFirstJulianDay() + 10
            from lunar_python import Solar
            s = Solar.fromJulianDay(jd)
            add(s.getYear(), s.getMonth(), s.getDay(), rng.randint(0, 11), rng.choice(["男", "女"]), "leap")
            added += 1
# 4) 年边界（立春/春节前后）
for y in [1968, 1984, 2000, 2020, 2027, 2033]:
    for delta in (-2, -1, 1, 2):
        d = dt.date(y, 2, 4) + dt.timedelta(days=delta)
        add(d.year, d.month, d.day, 6, "男", "boundary")
# 5) 子时（早子 00:30 / 晚子 23:30 → timeIndex 0/12）
for i, y in enumerate(range(1960, 2010, 5)):
    add(y, 6, 15, 0, "男" if i % 2 == 0 else "女", "zi_early")
    add(y, 6, 15, 12, "男" if i % 2 == 0 else "女", "zi_late")

out = Path(__file__).resolve().parent / "cases.json"
out.write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
print("cases:", len(cases), "->", out)
