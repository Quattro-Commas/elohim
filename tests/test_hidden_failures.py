"""A shell command that loses a failure must not count as a check, and others must.

The first test runs every refused command for real, with a part that fails: each one
exits 0 anyway, which is the reason for refusing it.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from elohim_gate.shell import problem

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

LOSES = [
    ["sh", "-c", "false | tail -1"],
    ["sh", "-c", "false || true"],
    ["sh", "-c", "false; echo done"],
    ["sh", "-c", "false\necho done"],
    ["sh", "-c", "false & echo done"],
    ["bash", "-lc", "false 2>&1 | cat"],
    ["bash", "-ec", "false | cat"],
    ["bash", "-c", "set -e; false | cat"],
    ["bash", "-o", "pipefail", "-c", "false | cat; echo done"],
    ["bash", "-o", "pipefail", "-c", "false | cat || true"],
    ["/bin/sh", "-c", "false |\n cat"],
    ["env", "A=1", "sh", "-c", "false || true"],
    ["timeout", "9", "sh", "-c", "false; true"],
]
KEEPS = [
    ["sh", "-c", "true && false"],
    ["sh", "-c", "cd . &&\n false"],
    ["sh", "-c", "false > /dev/null 2>&1"],
    ["sh", "-ec", "false; echo done"],
    ["sh", "-c", "set -e\nfalse\necho done"],
    ["bash", "-o", "pipefail", "-c", "false | cat"],
    ["bash", "-c", "set -euo pipefail; false | cat; echo done"],
    ["bash", "-c", "false &> /dev/null"],
    ["sh", "-c", "false;"],
]
bash = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


@bash
@pytest.mark.parametrize("argv", LOSES, ids=lambda a: " ".join(a).replace("\n", "/"))
def test_a_command_that_loses_a_failure_is_refused(argv):
    assert subprocess.run(argv, capture_output=True).returncode == 0, "it does lose the failure"
    assert problem(argv)[0] == "hidden_failure"


@bash
@pytest.mark.parametrize("argv", KEEPS, ids=lambda a: " ".join(a).replace("\n", "/"))
def test_a_command_that_keeps_a_failure_is_accepted(argv):
    assert subprocess.run(argv, capture_output=True).returncode != 0, "it does keep the failure"
    assert problem(argv) is None


@pytest.mark.parametrize("argv", [
    ["python3", "-c", "print('a | b'); x = 1"],
    ["grep", "-E", "a|b", "file"],
    ["grep", "sh", "-c", "a;b"],
    ["sh", "-c", "grep -E 'a|b' file"],
    ["sh", "-c", 'tool --match="a;b" file'],
    ["sh", "-c", r"find . -name x -exec grep y {} \;"],
    ["sh", "./check.sh"],
    ["bash"],
    [],
])
def test_text_that_only_looks_like_an_operator_is_accepted(argv):
    assert problem(argv) is None


@pytest.mark.parametrize("script", ["true", "", "echo ok", "exit 0", "/bin/true", "echo a && true"])
def test_a_shell_that_looks_at_nothing_is_a_no_op(script):
    assert problem(["sh", "-c", script])[0] == "no_op_check"


def test_unclosed_quotes_are_refused():
    assert problem(["sh", "-c", "echo 'a"])[0] == "hidden_failure"


def check(cwd, argv, *args):
    (cwd / "claims.json").write_text(json.dumps({"author": "a", "claims": [
        {"id": "c", "text": "it works", "check": {"argv": argv, "expect_exit": 0}}]}))
    return subprocess.run(
        [PY, "-c", "import sys; from elohim_gate.cli import main; sys.exit(main())",
         "check", "claims.json", *args], cwd=cwd, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(ROOT)})


def test_the_command_refuses_it_and_says_why(tmp_path):
    done = check(tmp_path, ["sh", "-c", "false | cat"])
    assert done.returncode == 1
    assert "hidden_failure" in done.stdout and "pipefail" in done.stdout
    assert check(tmp_path, ["sh", "-c", "test -f claims.json"]).returncode == 0


def test_a_real_failure_is_still_called_one(tmp_path):
    row = json.loads(check(tmp_path, ["sh", "-c", "true | false"], "--json").stdout)["claims"][0]
    assert row["result"] == "contradicted"
