"""0.7.1 集成回归：D12 漏斗依赖经管线生成并进入持久化反向索引。

链路覆盖：管线执行 → D12 证明 → 依赖生成 → SQLite 索引 → 数据库重开 →
按记录反查。不单独以 helper 调用代替集成验证。
"""
from datetime import date, datetime

from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.horizon import Horizon

BIRTH = datetime(2008, 12, 17, 14, 7)
START = date(2027, 1, 1)
END = date(2027, 1, 31)


def test_d12_funnel_indexed_persisted_and_retrieved_after_reopen(tmp_path):
    chart = chart_from_datetime(BIRTH, "男")
    cfg = PipelineConfig.from_chart(chart)
    store = Horizon(tmp_path / "h071.db")
    profile = store.save_profile("合成", {"date": "2008-12-17 14:07", "gender": "男"})
    run = store.prepare(profile, chart, cfg, START, END, False)

    # 管线逐日执行：规则证明、依赖生成与 terms 索引在同一写入流程内完成。
    assert store.compute(run, chart, cfg)["complete"]

    # 全新连接重开数据库，验证 D12 漏斗依赖确实落进了持久化反向索引。
    reopened = Horizon(store.path)
    with reopened.connect() as db:
        rows = db.execute(
            "SELECT value, mask FROM terms WHERE run=? AND kind='timing_dependency'",
            (run,)).fetchall()
    d12_indexed = [row["value"] for row in rows if row["value"].startswith("D12|")]
    assert d12_indexed, "D12 月日漏斗依赖必须进入持久化反向索引，不能只在内存记录中出现"

    # 取出携带 D12 证明的记录，反查应期引用。
    record = reopened.get(run, START)
    assert any(rule["id"] == "D12" for rule in record["rules"])

    # search_terms 走与写入时相同的预计算 D06 键路径；D12 漏斗不得被该路径跳过。
    terms = Horizon.search_terms(record)
    assert any(kind == "timing_dependency" and value.startswith("D12|")
               for kind, value in terms)

    related = reopened.related_to_record(run, record)
    funnel_refs = [ref for ref in related["references"]
                   if ref.get("dependency", {}).get("family") == "month_day_funnel"]
    assert funnel_refs, "重开后按记录反查应能取回 D12 月内漏斗引用"
    for ref in funnel_refs:
        dep = ref["dependency"]
        assert dep["edge"][0] == "D12"
        assert dep["lunar_month_identity"]
        assert dep["stage"] == "流日"

    # 区间报告把结构重现、D06 继承与 D12 月内漏斗分开汇总。
    report = reopened.period_report(run, "month", START)
    assert report["dependencies"]["funnel"], "区间报告应列出 D12 月内漏斗摘要"
    assert isinstance(report["dependencies"]["inheritance"], list)
    assert isinstance(report["evidence"], list)
    for entry in report["dependencies"]["funnel"]:
        assert entry["edge"][0] == "D12"
        assert entry["stage"] == "流日"
        assert entry["lunar_month"]
    # 结构重现条目不带依赖家族标注，与继承/漏斗不混同。
    assert all("family" not in row for row in report["evidence"])
