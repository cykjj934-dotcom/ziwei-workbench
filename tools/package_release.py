"""Assemble one synthetic-data release with the macOS bundle and source."""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RELEASE_DOCS = ("ACCEPTANCE.md", "RUNTIME_COVERAGE.md", "coverage.json", "test-results.txt",
                "benchmark-daily.json", "benchmark-hourly.json", "benchmark-phases.json",
                "xcheck_iztro_report.json", "SOURCE_PROVENANCE.md")
TOOL_FILES = ("bench_horizon.py", "bench_phases.py", "coverage_report.py", "smoke_macos.py",
              "package_release.py", "generate_audit_examples.py", "xcheck.py", "xcheck_iztro.js", "gen_cases.py")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("bundle", type=Path)
    p.add_argument("output", type=Path)
    ns = p.parse_args()
    subprocess.run(["codesign", "--verify", "--deep", "--strict", ns.bundle], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp) / "紫微飞星工作台"
        staging.mkdir()
        for n in ("README.md", "TASK_LEDGER.json", "THIRD_PARTY.md", "pyproject.toml",
                  "requirements.txt", "requirements.lock", "requirements-test.lock",
                  "requirements-build.lock"):
            shutil.copy2(ROOT / n, staging / n)
        for folder in ("ziwei_e", "vendor", "app"):
            shutil.copytree(ROOT / folder, staging / folder,
                            ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
        for folder, files in [
            ("docs", RELEASE_DOCS), ("tools", TOOL_FILES),
            ("tests", ("test_workbench_regression.py", "test_reference_rules.py", "test_advanced_pass.py")),
            ("docs/examples", ("80yr-daily.json", "80yr-hourly.json", "proof-paths.json", "complex-reports.json")),
        ]:
            dest = staging / folder
            dest.mkdir(parents=True, exist_ok=True)
            for name in files:
                shutil.copy2(ROOT / folder / name, dest / name)
        subprocess.run(["ditto", ns.bundle, staging / "紫微飞星工作台.app"], check=True)
        subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", staging, ns.output], check=True)
    subprocess.run(["unzip", "-tq", ns.output], check=True)
    print(sha256(ns.output.read_bytes()).hexdigest(), ns.output)


if __name__ == "__main__":
    main()
