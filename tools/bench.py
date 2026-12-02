"""性能基准：1/10/80 年逐日、逐时辰、查询、内存、输出规模。"""
import json, os, random, resource, sys, time
from datetime import date, datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ziwei_e.chart import chart_from_datetime
from ziwei_e.fastscan import FastScan
from ziwei_e.scan import scan

def mem(): return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 / 1024

t0 = time.time(); c = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男"); cold = time.time() - t0
res = {}
for years, end in [(1, date(2009, 12, 16)), (10, date(2018, 12, 16)), (80, date(2088, 12, 16))]:
    t = time.time(); fs = FastScan(c, date(2008, 12, 17), end).build(); dt = time.time() - t
    res[f"{years}y"] = {"days": len(fs.records), "build_s": round(dt, 3),
                        "per_day_ms": round(dt / len(fs.records) * 1000, 3)}
fs = FastScan(c, date(2008, 12, 17), date(2088, 12, 16)).build()
rng = random.Random(7)
dates = [(date(2008, 12, 17) + timedelta(days=rng.randint(0, 29000))).isoformat() for _ in range(10000)]
t = time.time()
for d in dates: fs.query(d)
q_us = (time.time() - t) / len(dates) * 1e6
t = time.time(); n = 0
for r in fs.records:
    n += len(fs.hourly(date.fromisoformat(r.date)))
hourly = time.time() - t
t = time.time(); one = scan(c, date(2026, 1, 1), date(2026, 12, 31)); scan_s = time.time() - t
out = Path("/tmp/_bench80.json"); fs.save(out); size = out.stat().st_size / 1024 / 1024
os.remove(out)
print(json.dumps({"cold_ms": round(cold * 1000, 1), "fast": res, "query_us": round(q_us, 3),
                  "hourly_80y_s": round(hourly, 2), "hourly_records": n,
                  "full_scan_1y_s": round(scan_s, 2), "timeline80_mb": round(size, 2),
                  "peak_mem_mb": round(mem(), 1)}, ensure_ascii=False, indent=1))
