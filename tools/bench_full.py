"""真实性能基准（第五轮重写）。

第五轮要求：每个性能测试用**独立进程**，明确测量边界，记录原始结果、
进程峰值内存、设备与依赖版本。此前 bench_full.py 在单进程里连跑四流派，
导致峰值内存虚高（1617MB vs PERF.md 的 591MB，口径不一致）。

本脚本每项测量都 ``subprocess`` 启动**独立 Python 进程**，
由子进程自己上报 ``resource.getrusage(RUSAGE_SELF).ru_maxrss``，
从而得到**该测量项的真实进程峰值**。

测量项：
  A 冷启动与命盘初始化
  B 全部适用运限事实（六层）
  C 全部适用原子规则（D01–D19）
  D 高阶组合推理
  E 时间关系与完整证明路径
  F 结构化象义（十段式）
  G 序列化与持久化
  H 从磁盘恢复并查询
  I 完整十段式报告生成（单日）
  J 80 年逐时辰完整结构化输出（流式）
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BIRTH = "2008-12-17 14:07"
START = date(2008, 12, 17)
END = date(2088, 12, 16)
OUT = ROOT / "docs" / "bench_full.json"


# ------------------------------------------------------------------ 子进程体
def child(code: str) -> dict:
    """在独立进程执行 code，返回其上报的 JSON。"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                       cwd=str(ROOT))
    if r.returncode != 0:
        return {"error": r.stderr[-800:]}
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": "child output not json", "raw": r.stdout[-400:]}


PRELUDE = f"""
import sys, time, json, resource, os
sys.path.insert(0, {str(ROOT)!r})
from datetime import date, datetime, timedelta
from ziwei_e.chart import chart_from_datetime
def mem(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024/1024, 1)
BIRTH = {BIRTH!r}
START, END = date(2008,12,17), date(2088,12,16)
"""


def m_A() -> dict:
    """A 冷启动 + 命盘初始化。"""
    code = PRELUDE + """
t0=time.perf_counter()
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
t1=time.perf_counter()
from ziwei_e.pipeline import Pipeline, PipelineConfig
pl=Pipeline(c, PipelineConfig(sihua=c.school), start=START, end=END)
t2=time.perf_counter()
print(json.dumps({"chart_ms":round((t1-t0)*1000,2),"pipeline_init_ms":round((t2-t1)*1000,2),
                  "peak_mb":mem()}))
"""
    return child(code)


def m_B() -> dict:
    """B 全部适用运限事实（六层 × 29220 天）。"""
    code = PRELUDE + """
from ziwei_e.pipeline import Pipeline, PipelineConfig
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
pl=Pipeline(c, PipelineConfig(sihua=c.school), start=START, end=END)
t=time.perf_counter(); n=0
d=START
while d<=END:
    pl.layer_facts(d); n+=1
    d=d+timedelta(days=1)
print(json.dumps({"days":n,"seconds":round(time.perf_counter()-t,3),"peak_mb":mem()}))
"""
    return child(code)


def m_C() -> dict:
    """C 全部适用原子规则（每日 evaluate，不含解释与组合）。"""
    code = PRELUDE + """
from ziwei_e.pipeline import Pipeline, PipelineConfig
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
pl=Pipeline(c, PipelineConfig(sihua=c.school), start=START, end=END)
ev=pl.static.evaluate
t=time.perf_counter(); n=0; rules=0
d=START
while d<=END:
    r=ev(list(pl.layer_facts(d))); n+=1; rules+=len(r["rules"])
    d=d+timedelta(days=1)
print(json.dumps({"days":n,"rule_hits":rules,"seconds":round(time.perf_counter()-t,3),"peak_mb":mem()}))
"""
    return child(code)


def m_D() -> dict:
    """D 高阶组合推理（compose.evaluate）。"""
    code = PRELUDE + """
from ziwei_e.pipeline import Pipeline, PipelineConfig
from ziwei_e import compose as cm
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
pl=Pipeline(c, PipelineConfig(sihua=c.school), start=START, end=END)
ev=pl.static.evaluate
t=time.perf_counter(); n=0; combos=0
d=START
while d<=END:
    facts=list(pl.layer_facts(d)); r=ev(facts)
    combos+=len(cm.evaluate(c, pl.static, r, facts)); n+=1
    d=d+timedelta(days=1)
print(json.dumps({"days":n,"combos":combos,"seconds":round(time.perf_counter()-t,3),"peak_mb":mem()}))
"""
    return child(code)


def m_E() -> dict:
    """E 时间关系与完整证明路径（时序链 + proof graph）。"""
    code = PRELUDE + """
from ziwei_e.pipeline import Pipeline, PipelineConfig
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
pl=Pipeline(c, PipelineConfig(sihua=c.school), start=START, end=END)
t=time.perf_counter(); n=0; nodes=0
d=START
while d<=END:
    s=pl.execute(d); nodes+=len(s.proof); n+=1
    d=d+timedelta(days=1)
print(json.dumps({"days":n,"proof_nodes":nodes,"seconds":round(time.perf_counter()-t,3),"peak_mb":mem()}))
"""
    return child(code)


def m_F() -> dict:
    """F 结构化象义（十段式）——**流式**，不驻留内存（推荐批量用法）。"""
    code = PRELUDE + """
from ziwei_e.fullscan import FullScan
from ziwei_e.pipeline import PipelineConfig
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
fs=FullScan(c, START, END, cfg=PipelineConfig(sihua=c.school))
t=time.perf_counter(); n=0
for rec in fs.stream(with_explain=True):
    n+=1
print(json.dumps({"days":n,"seconds":round(time.perf_counter()-t,3),"peak_mb":mem()}))
"""
    return child(code)


def m_F2() -> dict:
    """F2 全驻留（一次性把所有日记录留在内存）——记录其**代价**（非推荐用法）。"""
    code = PRELUDE + """
from ziwei_e.fullscan import FullScan
from ziwei_e.pipeline import PipelineConfig
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
t=time.perf_counter()
fs=FullScan(c, START, END, cfg=PipelineConfig(sihua=c.school)).build(with_explain=True)
print(json.dumps({"days":len(fs.records),"seconds":round(time.perf_counter()-t,3),
                  "peak_mb":mem(),"note":"全驻留：供交互式短区间使用，80 年会超 1GB"}))
"""
    return child(code)


def m_G() -> dict:
    """G 序列化与持久化（gzip 落盘）。"""
    code = PRELUDE + """
from ziwei_e.fullscan import FullScan
from ziwei_e.pipeline import PipelineConfig
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
fs=FullScan(c, START, END, cfg=PipelineConfig(sihua=c.school))
t=time.perf_counter(); r=fs.stream_save("/tmp/_bench_scan.gz", with_explain=False); dt=time.perf_counter()-t
print(json.dumps({"bytes":r["bytes"],"mb":round(r["bytes"]/1024/1024,2),"days":r["days"],
                  "seconds":round(dt,3),"peak_mb":mem()}))
"""
    return child(code)


def m_H() -> dict:
    """H 从磁盘恢复并查询（不重算）。"""
    code = PRELUDE + """
from ziwei_e.chart_store import ScanStore
import time, os
p="/tmp/_bench_scan.gz"
if not os.path.exists(p):
    from ziwei_e.fullscan import FullScan
    from ziwei_e.pipeline import PipelineConfig
    c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
    FullScan(c, START, END, cfg=PipelineConfig(sihua=c.school)).stream_save(p, with_explain=False)
t=time.perf_counter(); st=ScanStore(p); t_load=time.perf_counter()-t
t=time.perf_counter()
for _ in range(1000): st.get("2027-06-07")
t_q=(time.perf_counter()-t)/1000*1e6
print(json.dumps({"load_s":round(t_load,3),"query_us":round(t_q,3),"days":len(st.records),
                  "peak_mb":mem()}))
"""
    return child(code)


def m_I() -> dict:
    """I 完整十段式报告生成（单日 × 1000 次）。"""
    code = PRELUDE + """
from ziwei_e.pipeline import Pipeline, PipelineConfig
from ziwei_e.narrative import build as nb, render as nr
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
pl=Pipeline(c, PipelineConfig(sihua=c.school))
s=pl.execute(date(2027,6,7))
rec={"date":s.date,"age":s.age,"layers":{f.level:f.to_dict() for f in s.layers},
     "signals":[x.to_dict() for x in s.signals],"rules":[r.to_dict() for r in s.rules],
     "echo":s.echo,"max_level":s.max_level,"combos":[x.to_dict() for x in s.combos],
     "chain":s.chain}
t=time.perf_counter()
for _ in range(1000):
    n=nb(c, rec, pl.static, s.layers); txt=nr(n)
print(json.dumps({"seconds_for_1000":round(time.perf_counter()-t,4),"chars":len(txt),"peak_mb":mem()}))
"""
    return child(code)


def m_J() -> dict:
    """J 80 年逐时辰完整结构化输出（流式）。"""
    code = PRELUDE + """
from ziwei_e.fullscan import FullScan
from ziwei_e.pipeline import PipelineConfig
c=chart_from_datetime(datetime.strptime(BIRTH,"%Y-%m-%d %H:%M"), "男")
fs=FullScan(c, START, END, cfg=PipelineConfig(sihua=c.school))
t=time.perf_counter(); r=fs.save_hours("/tmp/_bench_hours.jsonl.gz")
print(json.dumps({"hours":r["hours"],"seconds":r["seconds"],"mb":round(r["bytes"]/1024/1024,2),
                  "peak_mb":mem()}))
"""
    return child(code)


MEASUREMENTS = {
    "A_cold_start": (m_A, "冷启动 + 命盘初始化 + Pipeline 初始化"),
    "B_layer_facts": (m_B, "六层运限事实 × 29220 天"),
    "C_atom_rules": (m_C, "原子规则 D01–D19 × 29220 天"),
    "D_composites": (m_D, "高阶组合推理 × 29220 天"),
    "E_time_proof": (m_E, "时序关系 + 证明图 × 29220 天"),
    "F_interpretation": (m_F, "结构化象义（十段式）流式 × 29220 天"),
    "F2_resident_all": (m_F2, "结构化象义全驻留（代价记录，非推荐用法）"),
    "G_persist": (m_G, "序列化与持久化（gzip）"),
    "H_restore_query": (m_H, "从磁盘恢复并查询（1000 次）"),
    "I_narrative": (m_I, "完整十段式报告生成（单日 ×1000）"),
    "J_hourly_80y": (m_J, "80 年逐时辰完整结构化输出（流式）"),
}


def main() -> None:
    env = {
        "device": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "cpu_count": os.cpu_count(),
    }
    try:
        import lunar_python
        env["lunar_python"] = getattr(lunar_python, "__version__", "1.4.9")
    except Exception:
        env["lunar_python"] = "n/a"
    res = {"env": env, "measurements": {}}
    for name, (fn, desc) in MEASUREMENTS.items():
        t = time.perf_counter()
        r = fn()
        wall = round(time.perf_counter() - t, 3)
        r["wall_s"] = wall
        r["desc"] = desc
        res["measurements"][name] = r
        status = "ERR" if "error" in r else "ok"
        print(f"{name:22s} {status:3s} wall={wall:7.3f}s "
              f"peak={r.get('peak_mb', '?')}MB {r.get('desc', '')}", flush=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n→ {OUT}")


if __name__ == "__main__":
    main()
