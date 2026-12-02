"""Assemble a single source-only ZIP from the synthetic release inputs."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "Ziwei-Workbench-0.10.0"
ROOT_FILES = (
    "README.md", "DELIVERY.md", "THIRD_PARTY.md", "TASK_LEDGER.json", "pyproject.toml",
    "conftest.py", "requirements.txt", "requirements.lock", "requirements-test.lock",
    "requirements-review.lock", "requirements-build.lock",
)
DOCS = (
    "ACCEPTANCE.md", "COVERAGE.md", "RUNTIME_COVERAGE.md", "LEGACY_COVERAGE.md", "GAPS.md",
    "TEMPORAL_APPLICABILITY.md", "SOURCE_PROVENANCE.md", "coverage.json",
    "test-collected.txt", "test-results.txt", "benchmark-daily.json", "benchmark-hourly.json",
    "benchmark-phases.json", "benchmark-topic-scan.json", "xcheck_iztro_report.json",
    "benchmark-cases.json", "benchmark-answers.json", "ACCURACY_010.md",
)
TOOLS = (
    "bench_horizon.py", "bench_phases.py", "coverage_report.py", "gen_coverage.py", "gen_charts.py",
    "xcheck.py", "xcheck_iztro.js", "gen_cases.py", "cases.json", "generate_audit_examples.py",
    "gen_topic_examples.py", "bench_topic.py",
    "package_source.py", "bench.py", "bench_full.py", "package_release.py", "smoke_macos.py",
    "import_fate_bench.py", "sync_kb.py", "bench_cases.py", "bench_answers.py", "audit_public_benchmarks.py",
)


def release_paths():
    for name in ROOT_FILES:
        yield ROOT / name
    for folder, names in (("docs", DOCS), ("tools", TOOLS)):
        for name in names:
            yield ROOT / folder / name
    for name in ("80yr-daily.json", "80yr-hourly.json", "proof-paths.json",
                 "hourly-transfers.json", "complex-reports.json", "topic-kernel.json"):
        yield ROOT / "docs" / "examples" / name
    yield from (ROOT / "docs" / "charts").glob("*")
    yield from (ROOT / "tests").glob("test_*.py")
    yield from (ROOT / "app").glob("*.py")
    yield from (ROOT / "app").glob("*.sh")
    yield from (path for path in (ROOT / "ziwei_e").rglob("*")
                if path.suffix in {".py", ".json", ".jsonl", ".md", ".html", ".css", ".js"})
    yield from (path for path in (ROOT / "vendor").iterdir() if path.is_file() and not path.name.startswith("."))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    ns = parser.parse_args()
    paths = sorted(set(release_paths()))
    pending = ns.output.with_suffix(".zip.pending")
    with ZipFile(pending, "x", ZIP_DEFLATED, compresslevel=6) as archive:
        for path in paths:
            archive.write(path, f"{FOLDER}/{path.relative_to(ROOT).as_posix()}")
    with ZipFile(pending) as archive:
        corrupt = archive.testzip()
        if corrupt is not None:
            raise ValueError(f"CRC failure: {corrupt}")
    pending.replace(ns.output)
    print(f"{sha256(ns.output.read_bytes()).hexdigest()}  {ns.output}  ({len(paths)} files)")


if __name__ == "__main__":
    main()
