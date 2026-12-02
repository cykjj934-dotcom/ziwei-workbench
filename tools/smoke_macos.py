"""Exercise a built arm64 bundle across two independent process lifetimes (v1.0.0)."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic, sleep
from urllib.request import ProxyHandler, Request, build_opener

HTTP = build_opener(ProxyHandler({}))


def launch(executable, root):
    address = root / "address"
    address.unlink(missing_ok=True)
    env = {**os.environ, "ZIWEI_WORKSPACE": str(root), "ZIWEI_NO_BROWSER": "1", "ZIWEI_PORT": "0"}
    process = subprocess.Popen([executable], env=env)
    end = monotonic() + 15
    while not address.exists():
        if process.poll() is not None or monotonic() > end:
            if process.poll() is None:
                process.terminate()
                process.wait(5)
            raise RuntimeError((root / "workbench.log").read_text())
        sleep(.05)
    return process, address.read_text().strip()


def post(url, route, settings):
    full_path = route if route.startswith("/") else ("/workbench/" + route)
    request = Request(url + full_path, json.dumps(settings).encode(),
                      {"Content-Type": "application/json"})
    with HTTP.open(request, timeout=15) as response:
        return json.load(response)


def stop(process):
    process.terminate()
    process.wait(10)


def main():
    app_bundle = Path(sys.argv[1])
    device = app_bundle / "Contents/MacOS/紫微飞星工作台"
    native_ui = app_bundle / "Contents/MacOS/ZiweiDesktopUI"
    assert native_ui.is_file() and os.access(native_ui, os.X_OK), "缺少原生窗口程序 ZiweiDesktopUI"

    with tempfile.TemporaryDirectory(prefix="ziwei-native-test-") as folder:
        root = Path(folder)
        process, url = launch(device, root)
        try:
            with HTTP.open(url + "/", timeout=5) as response:
                page = response.read().decode()
                assert "/app.js" in page and 'id="reference-audit"' in page and 'id="zw-grid"' in page
            with HTTP.open(url + "/app.js", timeout=5) as response:
                js_code = response.read().decode()
                assert "/expert/bundle" in js_code and "renderWorkbenchChart" in js_code and "/expert/rust_master_book" in js_code
            with HTTP.open(url + "/full_life_worker.js", timeout=5) as response:
                worker_js = response.read().decode()
                assert "/expert/rust_full_life" in worker_js
            with HTTP.open(url + "/health", timeout=5) as response:
                health = json.load(response)
                assert health["ok"] and health["version"] == "1.0.0"

            # 验证全新 v1.0.0 梁派飞星专家引擎端点族与 Rust 多核全传引擎
            exp_bundle = post(url, "/expert/bundle", {
                "chart": {"calendar_mode": "lunar", "year": 1977, "month": 3, "day": 29, "hour": 12, "minute": 0, "gender": "男"},
                "reference_datetime": "2026-12-01",
            })
            assert exp_bundle["inference"]["completeness"] == "COMPLETE"
            assert exp_bundle["verification"]["ok"] is True
            assert len(exp_bundle["report"]["module_order"]) == 18

            rust_fl = post(url, "/expert/rust_full_life", {"result_id": exp_bundle["result_id"]})
            assert rust_fl["available"] is True
            assert rust_fl["full_life"]["total_years"] == 85
            assert len(rust_fl["full_life"]["category_scripts"]) == 6

            rust_day = post(url, "/expert/rust_day", {"result_id": exp_bundle["result_id"], "date": "2026-12-01"})
            assert rust_day["available"] is True and len(rust_day["day_detail"]["hours_12"]) == 12

            pal_view = post(url, "/expert/palace", {"result_id": exp_bundle["result_id"], "palace": "命宫"})
            assert pal_view["palace"]["ganzhi"] == "庚戌"

            exp_proof = post(url, "/expert/explain", {"result_id": exp_bundle["result_id"], "target_id": "LR-001"})
            assert exp_proof["backward_verification"]["ok"] is True

            # 验证原有工作台兼容性端点与跨进程持久化
            source_audit = post(url, "reference_audit", {"kind": "self", "target": "仆役"})
            assert len(source_audit["rows"]) == 4 and source_audit["totals"]["self"]["verified"] == 48
            assert next(row for row in source_audit["rows"] if row["hua"] == "忌")["source_scope"]
            assert source_audit["semantic_readings"] == 48
            profile = post(url, "save", {"name": "合成验证", "date": "2000-06-15 12:00",
                                         "gender": "女", "liunian_divide": "lichun"})["id"]
            relation = post(url, "analysis", {"profile": profile, "topic": "marriage",
                            "question": "第一个对象什么时候有", "start": "2027-02-04", "end": "2029-12-31"})
            assert relation["event_type"] == "dating_start" and relation["timing"]["year_audit"]["years"]
            assert not relation["timing"]["candidate_windows"]
            assert post(url, "verify", {"result": relation})["ok"]
            chart = post(url, "chart", {"profile": profile})
            assert len(chart["chart"]["palaces"]) == 12 and len(chart["graph"]["edges"]) == 48
            run = post(url, "compute", {"profile": profile, "start": "2027-02-04",
                                         "end": "2027-02-07", "hourly": True})["id"]
            deadline = monotonic() + 15
            while True:
                status = post(url, "status", {"run": run})
                if status["complete"]:
                    break
                assert not status["error"] and monotonic() < deadline, status
                sleep(.05)
            params = {"run": run, "date": "2027-02-04", "slot": "午"}
            exact = post(url, "instant", {"profile": profile, "instant": "2027-02-04T09:47"})
            assert exact["result"]["layers"]["流年"]["ganzhi"] == "丁未"
            before = post(url, "get", params)
            related = post(url, "related", {**params, "kind": "star", "value": "太阴"})
            assert related["references"]
            period = post(url, "period", {"run": run, "date": "2027-02-04", "kind": "month"})
            assert period["representative"]["proof"]
            assert before["result"]["layers"]["流年"]["ganzhi"] == "丁未"
        finally:
            stop(process)
        process, until = launch(device, root)
        try:
            after = post(until, "get", params)
            assert after == before
            assert post(until, "related", {**params, "kind": "star", "value": "太阴"}) == related
            assert post(until, "period", {"run": run, "date": "2027-02-04", "kind": "month"}) == period
            with HTTP.open(until + "/workbench/export?run=" + run, timeout=5) as response:
                lines = gzip.decompress(response.read()).splitlines()
            assert len(lines) == 53
            assert any(json.loads(line) == before["result"] for line in lines[1:])
            assert post(until, "quit", {})["ok"]
            assert process.wait(5) == 0
        finally:
            if process.poll() is None:
                stop(process)
    print("PASS: v1.0.0 native bundle, ZiweiDesktopUI, /expert/* 18-module engine, persistence, gzip export.")


if __name__ == "__main__":
    main()
