"""规则注册表测试：覆盖统计、ID 唯一、模块路径可解析。"""
import pytest

from ziwei_e import rules


def test_registry_loads():
    reg = rules.registry()
    assert reg["version"]
    assert len(reg["techniques"]) >= 60


def test_status_counts_sum():
    s = rules.coverage_summary()
    assert sum(s["by_status"].values()) == s["total"]


def test_no_duplicate_ids():
    ids = [t["id"] for t in rules.techniques()]
    assert len(ids) == len(set(ids))


def test_module_paths_resolve():
    problems = rules.verify_registry()
    assert problems == [], problems


def test_implemented_have_module():
    for t in rules.techniques("implemented"):
        assert t["module"] not in ("-", ""), t["id"]


def test_variants_documented():
    v = rules.sihua_variant_report()
    assert "庚" in v and len(v["庚"]["忌"]) == 3
