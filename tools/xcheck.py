"""交叉核验：本引擎 vs iztro（独立实现）。

比对字段：命宫干支（由宫职反查）、十二宫名/宫干/主星(含生年四化)/辅星(含四化)/大限区间、
五行局、命主、身主。任一项不一致即视为失败（不隐藏）。
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ziwei_e.constants import ENGINE_VERSION
from ziwei_e.chart import chart_from_datetime  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "xcheck_iztro_report.json"


def run_node() -> list[dict]:
    cases = HERE / "cases.json"
    if not cases.exists():
        subprocess.run([sys.executable, str(HERE / "gen_cases.py")], check=True)
    r = subprocess.run(["node", str(HERE / "xcheck_iztro.js"), str(cases)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def main() -> int:
    cases = run_node()
    mismatches = []
    checked = 0
    for c in cases:
        if "error" in c:
            mismatches.append({"case": c, "error": "iztro 排盘失败"})
            continue
        y, m, d = (int(x) for x in c["solar"].split("-"))
        t = c["timeIndex"]
        hour = 23 if t == 12 else t * 2
        boundary = "zi23" if t == 12 else "zi00"
        ours = chart_from_datetime(datetime(y, m, d, hour, 30 if t == 12 else 0),
                                   c["gender"], day_boundary=boundary)
        checked += 1
        if ours.ju_name != c["ju"]:
            mismatches.append({"case": c["solar"], "field": "五行局", "ours": ours.ju_name, "iztro": c["ju"]})
        if ours.soul_star != c["soulStar"]:
            mismatches.append({"case": c["solar"], "field": "命主", "ours": ours.soul_star, "iztro": c["soulStar"]})
        if ours.body_star != c["bodyStar"]:
            mismatches.append({"case": c["solar"], "field": "身主", "ours": ours.body_star, "iztro": c["bodyStar"]})
        by_name = {p.name: p for p in ours.palaces.values()}
        for iz in c["palaces"]:
            op = by_name.get(iz["name"])
            if op is None:
                mismatches.append({"case": c["solar"], "field": "宫职缺失", "name": iz["name"]})
                continue
            if op.stem + op.branch != iz["ganzhi"]:
                mismatches.append({"case": c["solar"], "field": f"{iz['name']}.干支",
                                   "ours": op.stem + op.branch, "iztro": iz["ganzhi"]})
            our_major = sorted(s.name + (s.mutagen or "") for s in op.stars if s.kind == "major")
            if our_major != sorted(iz["major"]):
                mismatches.append({"case": c["solar"], "field": f"{iz['name']}.主星",
                                   "ours": our_major, "iztro": sorted(iz["major"])})
            our_minor = sorted(s.name + (s.mutagen or "") for s in op.stars if s.kind == "minor")
            iz_minor = sorted(iz["minor"])
            if our_minor != iz_minor:
                mismatches.append({"case": c["solar"], "field": f"{iz['name']}.辅星",
                                   "ours": our_minor, "iztro": iz_minor})
            if op.decadal != iz["decadal"]:
                mismatches.append({"case": c["solar"], "field": f"{iz['name']}.大限",
                                   "ours": op.decadal, "iztro": iz["decadal"]})
    report = {"engine": f"ziwei-engine {ENGINE_VERSION}", "reference": "iztro (MIT) bySolar",
              "cases": len(cases), "checked": checked,
              "tags": {} ,
              "mismatch_count": len(mismatches), "mismatches": mismatches[:40]}
    from collections import Counter
    report["tags"] = dict(Counter(c.get("tag", "") for c in cases))
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "mismatches"}, ensure_ascii=False, indent=2))
    if mismatches:
        for m in mismatches[:10]:
            print("MISMATCH", m)
        return 1
    print("全部一致 ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
