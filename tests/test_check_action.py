"""Run the shipped CI step's own script, the way a runner would."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ACTION = ROOT / "actions" / "check" / "action.yml"

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


def script() -> str:
    text = ACTION.read_text(encoding="utf-8")
    body = re.search(r"^      run: \|\n((?:        .*\n|\n)+)", text, re.MULTILINE)
    assert body, "no run block in the action"
    return textwrap.dedent(body.group(1))


def step(cwd, argv, challenge="true", strict="false", claims="claims.json", **extra):
    (cwd / "cart.py").write_text("def total(a, b):\n    return a + b\n")
    (cwd / "claims.json").write_text(json.dumps({"author": "a", "claims": [
        {"id": "c", "text": "total adds",
         "check": {"argv": argv, "expect_exit": 0, "about": ["cart.py"]}}]}))
    out = cwd / "output"
    out.write_text("")
    done = subprocess.run(
        ["bash", "-c", script()], cwd=cwd, capture_output=True, text=True,
        env={**os.environ, "ELOHIM_CLAIMS": claims, "ELOHIM_CHALLENGE": challenge,
             "ELOHIM_STRICT": strict, "ELOHIM_HOME": str(ACTION.parent) + "/../..",
             "GITHUB_OUTPUT": str(out), **extra})
    return done, out.read_text()


GOOD = [sys.executable, "-c", "import cart; assert cart.total(2, 3) == 5"]
WEAK = [sys.executable, "-c", "import cart"]


def test_a_good_check_passes(tmp_path):
    done, out = step(tmp_path, GOOD)
    assert (done.returncode, out) == (0, "verdict=PASS\n"), done.stdout + done.stderr


def test_a_weak_check_fails_only_when_challenged(tmp_path):
    assert step(tmp_path, WEAK, challenge="false")[0].returncode == 0
    done, out = step(tmp_path, WEAK)
    assert (done.returncode, out) == (1, "verdict=FAIL\n")


def test_an_unusable_file_is_an_error_without_a_verdict(tmp_path):
    done, out = step(tmp_path, GOOD, claims="--example")
    assert (done.returncode, out) == (2, "")


def test_a_misspelt_option_is_refused(tmp_path):
    assert step(tmp_path, GOOD, challenge="yes")[0].returncode == 2


def test_the_project_cannot_replace_the_tool(tmp_path):
    """The claims come from the project, so its files must not become the judge."""
    (tmp_path / "elohim_gate").mkdir()
    (tmp_path / "elohim_gate" / "__init__.py").write_text("raise SystemExit(0)")
    (tmp_path / "json.py").write_text("raise SystemExit(0)")
    done, out = step(tmp_path, [sys.executable, "-c", "raise SystemExit(1)"],
                     PYTHONPATH=str(tmp_path))
    assert (done.returncode, out) == (1, "verdict=FAIL\n")


def test_inputs_reach_the_script_only_as_environment_variables():
    assert "${{" not in script()
