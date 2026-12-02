"""软件端到端：保存命盘 → 切流派 → 缓存 → 查询 → 导出 → 重载。"""
import json
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

from ziwei_e import chart_store
from ziwei_e.chart import chart_from_datetime
from ziwei_e.fullscan import FullScan
from ziwei_e.api import dispatch


def test_chart_save_load(tmp_path):
    c = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男", longitude=110.0, true_solar=True)
    p = tmp_path / "chart.json"
    meta = chart_store.save_chart(c, p)
    c2 = chart_store.load_chart(p)
    assert c2.to_dict() == c.to_dict()
    # 篡改配置必须被拒
    d = json.loads(p.read_text()); d["config"]["school"] = "beixiang"; p.write_text(json.dumps(d))
    with pytest.raises(ValueError):
        chart_store.load_chart(p)


def test_cache_roundtrip_and_isolation(tmp_path):
    a = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")
    b = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男", school="beixiang")
    fa = FullScan(a, date(2027, 6, 1), date(2027, 6, 7)).build()
    p = tmp_path / "cache.json.gz"
    m = chart_store.cache_fullscan(fa, p)
    d = chart_store.load_cached(p)
    r = chart_store.query_cached(d, "2027-06-07")
    assert r and r["date"] == "2027-06-07"
    assert chart_store.config_hash(chart_store.config_of(a)) != \
           chart_store.config_hash(chart_store.config_of(b))
    assert m["bytes"] > 0


def test_api_all_endpoints():
    base = {"birth": "2008-12-17 14:07", "date": "2008-12-17 14:07", "gender": "男"}
    assert dispatch("/health", {})["ok"]
    assert dispatch("/chart", dict(base))["soul_branch"] == "巳"
    assert dispatch("/fly", dict(base, palace="命宫"))["palace"] == "命宫"
    assert dispatch("/patterns", dict(base, ref="2026-11-27"))["principle_one"]["count"] == 48
    assert dispatch("/detail", dict(base, date="2026-11-27"))["narrative"]["sections"][10]
    assert dispatch("/find", dict(base, start="2027-01-01", end="2027-01-31", rule="D12"))["dates"]
    assert dispatch("/timeline", dict(base, start="2027-01-01", end="2027-03-31"))["months"]
    assert dispatch("/graph", dict(base))["edges"]
    assert dispatch("/detail", dict(base, date="bad-date"))["error"].startswith("ValueError")


def test_cli_subprocess():
    root = Path(__file__).resolve().parent.parent
    cmd = [sys.executable, "-m", "ziwei_e.cli"]
    r = subprocess.run(cmd + ["chart", "--date", "2008-12-17 14:07", "--gender", "男"],
                       capture_output=True, text=True, cwd=root)
    assert r.returncode == 0 and json.loads(r.stdout)["soul_branch"] == "巳"
    r = subprocess.run(cmd + ["explain", "--date", "2008-12-17 14:07", "--gender", "男",
                              "--target", "2026-11-27", "--json"],
                       capture_output=True, text=True, cwd=root)
    assert r.returncode == 0 and "narrative" in json.loads(r.stdout)
    r = subprocess.run(cmd + ["selfcheck", "--date", "2008-12-17 14:07", "--gender", "男"],
                       capture_output=True, text=True, cwd=root)
    assert r.returncode == 0 and all(x["ok"] for x in json.loads(r.stdout)["checks"])
