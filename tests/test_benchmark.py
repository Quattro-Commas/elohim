"""The benchmark's published table must be what the benchmark prints."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_published_result_is_the_measured_one(tmp_path):
    spec = importlib.util.spec_from_file_location("elohim_benchmark", ROOT / "benchmark" / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = module.results(tmp_path)
    for page in (ROOT / "benchmark" / "README.md", ROOT / "README.md"):
        text = page.read_text(encoding="utf-8")
        for key, label in (("check", "`check`"), ("challenge", "`check --challenge`")):
            cells = re.search(r"^\| %s \| (\d+) of (\d+) \| (\d+) \| (\d+) \|$" % re.escape(label),
                              text, re.MULTILINE)
            assert cells, (page, label)
            assert tuple(map(int, cells.groups())) == (
                sum(r[key] == r["deserves"] for r in rows), len(rows),
                sum(r[key] and not r["deserves"] for r in rows),
                sum(r["deserves"] and not r[key] for r in rows)), page
