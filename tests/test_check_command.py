"""`elohim check` must fail for each way a claim can be hollow, and only then."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(tmp_path, *args, **env):
    return subprocess.run(
        [PY, "-c", "import sys; from elohim_gate.cli import main; sys.exit(main())",
         "check", *args],
        cwd=tmp_path, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(ROOT), **env},
    )


def claims(tmp_path, *checks):
    path = tmp_path / "claims.json"
    path.write_text(json.dumps({
        "author": "agent",
        "claims": [{"id": "c%d" % i, "text": "claim %d" % i, "check": c}
                   for i, c in enumerate(checks)],
    }), encoding="utf-8")
    return str(path)


def exits(code, **extra):
    return {"argv": [PY, "-c", "raise SystemExit(%d)" % code], "expect_exit": 0, **extra}


def test_true_claims_pass_and_run_in_the_callers_directory(tmp_path):
    (tmp_path / "here.txt").write_text("x", encoding="utf-8")
    check = {"argv": [PY, "-c", "open('here.txt')"], "expect_exit": 0, "asserts": "here.txt"}
    done = run(tmp_path, claims(tmp_path, check))
    assert done.returncode == 0, done.stdout + done.stderr
    assert "verdict PASS" in done.stdout


@pytest.mark.parametrize(("check", "result"), [
    (exits(1), "contradicted"),
    (None, "unverified"),
    ({"argv": ["true"], "expect_exit": 0}, "no_op_check"),
    (exits(0, asserts="src/payments"), "off_scope_check"),
    ({"argv": ["no-such-program-here"], "expect_exit": 0}, "check_never_ran"),
    ({"argv": [PY, "-c", "pass"]}, "no_expectation"),
])
def test_one_hollow_claim_fails_the_file(tmp_path, check, result):
    done = run(tmp_path, claims(tmp_path, exits(0), check), "--json")
    payload = json.loads(done.stdout)
    assert done.returncode == 1
    assert payload["schema"] == "elohim.check/1"
    assert payload["verdict"] == "FAIL"
    assert payload["claims"][1]["command"] == (check or {}).get("argv")
    assert [row["result"] for row in payload["claims"]] == ["reproduced", result]


def test_claims_by_the_run_being_judged_fail(tmp_path):
    done = run(tmp_path, claims(tmp_path, exits(0)), ELOHIM_CLAIM_AUTHOR="agent")
    assert done.returncode == 1
    assert "written by the run being judged" in done.stdout


@pytest.mark.parametrize("text", ["{", "[]", '{"claims": []}', '{"claims": [{"id": "a"}]}'])
def test_an_unusable_file_is_an_error_not_a_verdict(tmp_path, text):
    path = tmp_path / "claims.json"
    path.write_text(text, encoding="utf-8")
    done = run(tmp_path, str(path))
    assert done.returncode == 2
    assert "verdict" not in done.stdout


def test_show_runs_nothing(tmp_path):
    check = {"argv": [PY, "-c", "open('made', 'w')"], "expect_exit": 0}
    done = run(tmp_path, "--show", claims(tmp_path, check))
    assert done.returncode == 0 and "claim 0" in done.stdout and "made" in done.stdout
    assert not (tmp_path / "made").exists()


def test_the_example_is_a_file_the_command_accepts(tmp_path):
    example = run(tmp_path, "--example").stdout
    path = tmp_path / "claims.json"
    path.write_text(example, encoding="utf-8")
    assert run(tmp_path, "--show", str(path)).returncode == 0


# Python trusts a cached .pyc when the source has the same size and whole-second mtime,
# so an edit of one digit within a second leaves the old code running.
CACHES = {"PYTHONDONTWRITEBYTECODE": "", "PYTHONPYCACHEPREFIX": ""}
READS = {"argv": [PY, "-c", "import sys; sys.path[:0] = ['.']; import price; sys.exit(price.WRONG)"],
         "expect_exit": 0}


def write_price(tmp_path, wrong):
    path = tmp_path / "price.py"
    path.write_text("WRONG = %d\n" % wrong, encoding="utf-8")
    os.utime(path, (1_700_000_000, 1_700_000_000))


def plain(tmp_path):
    return subprocess.run(READS["argv"], cwd=tmp_path, env={**os.environ, **CACHES}).returncode


def test_a_stale_python_cache_cannot_make_a_claim_pass(tmp_path):
    write_price(tmp_path, 0)
    assert plain(tmp_path) == 0
    write_price(tmp_path, 1)
    assert plain(tmp_path) == 0, "the control: without help, Python still runs the old code"
    done = run(tmp_path, claims(tmp_path, READS), "--json", **CACHES)
    assert json.loads(done.stdout)["claims"][0]["result"] == "contradicted", done.stdout


def test_one_check_cannot_leave_a_stale_cache_for_the_next(tmp_path):
    write_price(tmp_path, 0)
    edit = {"argv": [PY, "-c", "import os; open('price.py', 'w').write('WRONG = 1\\n'); "
                               "os.utime('price.py', (1_700_000_000, 1_700_000_000))"],
            "expect_exit": 0}
    done = run(tmp_path, claims(tmp_path, READS, edit, READS), "--json", **CACHES)
    assert [c["result"] for c in json.loads(done.stdout)["claims"]] == [
        "reproduced", "reproduced", "contradicted"]


def test_the_check_cache_is_temporary(tmp_path):
    write_price(tmp_path, 0)
    show = {"argv": [PY, "-c", "import sys; open('where', 'w').write(sys.pycache_prefix)"],
            "expect_exit": 0}
    assert run(tmp_path, claims(tmp_path, READS, show), **CACHES).returncode == 0
    assert not Path((tmp_path / "where").read_text(encoding="utf-8")).exists()
    assert not (tmp_path / "__pycache__").exists()


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_the_main_help_names_the_other_commands(tmp_path, flag):
    done = subprocess.run(
        [PY, "-c", "import sys; from elohim_gate.cli import main; sys.exit(main())", flag],
        cwd=tmp_path, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT)})
    assert done.returncode == 0
    assert "elohim check" in done.stdout and "elohim draft" in done.stdout
    assert "--all" in done.stdout, "the gate's own options are still listed"
