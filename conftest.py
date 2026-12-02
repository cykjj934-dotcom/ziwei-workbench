"""把 pytest 临时目录固定到项目内唯一子目录，避开宿主 /var/folders 复用冲突。"""
import os
from pathlib import Path


def pytest_configure(config):
    base = Path(__file__).resolve().parent / ".tmp" / f"run-{os.getpid()}"
    base.mkdir(parents=True, exist_ok=True)
    config.option.basetemp = str(base)
