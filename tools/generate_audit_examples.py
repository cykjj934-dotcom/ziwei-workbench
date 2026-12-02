"""Generate anonymous complex reports and a pair of complete proof graphs."""
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ziwei_e.chart import chart_from_datetime
from ziwei_e.horizon import Horizon
from ziwei_e.pipeline import Pipeline, PipelineConfig


def main():
    chart = chart_from_datetime(datetime(2000, 6, 15, 12), "女")
    cfg = PipelineConfig.from_chart(chart, monthly_method="liang")
    engine = Pipeline(chart, cfg)
    choices = [engine.execute(date(2026, 1, 1) + timedelta(days=i)) for i in range(730)]
    match = max(choices, key=lambda row: (len(row.combos), len(row.rules)))
    day = date.fromisoformat(match.date)
    start, end = date(day.year, 1, 1), date(day.year, 12, 31)
    with tempfile.TemporaryDirectory(prefix="ziwei-examples-") as folder:
        store = Horizon(Path(folder) / "samples.db")
        profile = store.save_profile("合成", {"date": "2000-06-15 12:00", "gender": "女", "monthly_method": "liang"})
        run = store.prepare(profile, chart, cfg, start, end, True)
        store.compute(run, chart, cfg)
        daily = store.get(run, day)
        hourly = store.get(run, day, "午")
        complex_reports = {
            "profile": "synthetic",
            "daily": {"result": daily, "horizon_links": store.related_to_record(run, daily)},
            "hourly": {"result": hourly, "horizon_links": store.related_to_record(run, hourly)},
            "monthly": store.period_report(run, "month", day),
            "annual": store.period_report(run, "year", day),
        }
    folder = ROOT / "docs/examples"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "complex-reports.json").write_text(json.dumps(complex_reports, ensure_ascii=False, indent=2)+"\n")
    fields = ("date", "slot", "rules", "combos", "proof")
    proof = {"profile": "synthetic", "daily": {k: daily[k] for k in fields},
             "hourly": {k: hourly[k] for k in fields}}
    assert daily["combos"] and hourly["proof"]
    (folder / "proof-paths.json").write_text(json.dumps(proof, ensure_ascii=False, indent=2)+"\n")

    transfer_rules = {"D14", "D16", "D17"}
    witness_date = date(2027, 1, 1)
    engine = Pipeline(chart)
    day_record = engine.execute(witness_date).to_dict()
    hour_record = engine.execute(witness_date, 9).to_dict()

    def select(record):
        return {"date": record["date"], "slot": record["slot"], "layers": list(record["layers"]),
                "rules": [rule for rule in record["rules"] if rule["id"] in transfer_rules]}

    assert {r["id"] for r in select(hour_record)["rules"]
            if any(p["layer"] == "流时" for p in r["proof"])} == transfer_rules
    assert all(r["id"] != "D17" for r in select(day_record)["rules"])
    transfers = {"profile": "synthetic", "daily": select(day_record), "hourly": select(hour_record)}
    (folder / "hourly-transfers.json").write_text(json.dumps(transfers, ensure_ascii=False, indent=2)+"\n")


if __name__ == "__main__":
    main()
