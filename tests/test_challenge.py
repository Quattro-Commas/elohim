"""`--challenge` must tell a check that can fail from one that cannot.

Each control below is a check that agrees with its claim. Only some could have done
anything else, and that difference is the whole feature.
"""

from __future__ import annotations

import json
import os
import py_compile
import subprocess
import sys
from pathlib import Path

import pytest

from elohim_gate.challenge import python_breaks

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
CART = "def total(a, b):\n    return a + b\n"
GOOD = [PY, "-c", "import cart; assert cart.total(2, 3) == 5"]
WEAK = [PY, "-c", "import cart; cart.total(2, 3)"]
WRITTEN = {"breaks": [{"file": "cart.py", "find": "a + b", "replace": "a - b"}]}


def run(cwd, check, *args, env=None):
    (cwd / "claims.json").write_text(json.dumps({
        "author": "agent", "claims": [{"id": "c", "text": "total adds", "check": check}]}))
    done = subprocess.run(
        [PY, "-c", "import sys; sys.path.insert(0, %r); from elohim_gate.cli import main; "
                   "sys.exit(main())" % str(ROOT), "check", "claims.json", "--json", *args],
        cwd=cwd, capture_output=True, text=True,
        env={**{k: v for k, v in os.environ.items() if k != "PYTHONPATH"}, **(env or {})})
    payload = json.loads(done.stdout) if done.stdout.startswith("{") else None
    return done.returncode, payload["claims"][0] if payload else done.stderr


@pytest.fixture
def project(tmp_path):
    (tmp_path / "cart.py").write_text(CART)
    return tmp_path


def check(argv, **extra):
    return {"argv": argv, "expect_exit": 0, **extra}


@pytest.mark.parametrize("how", [WRITTEN, {"about": ["cart.py"]}])
def test_a_check_that_notices_is_accepted(project, how):
    code, row = run(project, check(GOOD, **how), "--challenge")
    assert (code, row["result"]) == (0, "reproduced")
    assert row["challenge"]["result"] == "proven" and row["challenge"]["caught"] >= 1


@pytest.mark.parametrize("how", [WRITTEN, {"about": ["cart.py"]}])
def test_a_check_that_cannot_notice_is_unproven(project, how):
    assert run(project, check(WEAK, **how))[0] == 0, "without --challenge it looks fine"
    code, row = run(project, check(WEAK, **how), "--challenge")
    assert (code, row["result"]) == (1, "unproven")
    assert row["challenge"]["missed"]


def test_a_claim_that_names_nothing_to_break_is_not_a_pass(project):
    code, row = run(project, check(GOOD), "--challenge")
    assert (code, row["result"]) == (1, "not_tested")


def test_one_missed_written_break_is_enough(project):
    more = {"breaks": WRITTEN["breaks"] + [
        {"file": "cart.py", "find": "def total(a, b):", "replace": "def total(a, b, c=0):"}]}
    code, row = run(project, check(GOOD, **more), "--challenge")
    assert (code, row["result"], row["challenge"]["caught"]) == (1, "unproven", 1)


def test_strict_fails_on_a_missed_automatic_break(project):
    (project / "cart.py").write_text(CART + "\ndef unused():\n    return 7\n")
    about = check(GOOD, about=["cart.py"])
    assert run(project, about, "--challenge")[0] == 0
    code, row = run(project, about, "--challenge", "--strict")
    assert (code, row["result"]) == (1, "unproven")


def shown(cwd, challenge=True):
    """The exit code and what a person sees, for the claims file `run` left behind."""
    done = subprocess.run(
        [PY, "-c", "import sys; sys.path.insert(0, %r); from elohim_gate.cli import main; "
                   "sys.exit(main())" % str(ROOT), "check", "claims.json",
         *(["--challenge"] if challenge else [])],
        cwd=cwd, capture_output=True, text=True)
    return done.returncode, done.stdout


@pytest.mark.parametrize("how, said, unsaid", [
    (WRITTEN, "noticed every break", "at least one"),
    ({"about": ["cart.py"]}, "noticed at least one break, but 1 went unnoticed", "every break"),
])
def test_a_pass_does_not_claim_more_than_was_noticed(project, how, said, unsaid):
    """The untested function's break is missed, and the closing line has to say so."""
    (project / "cart.py").write_text(CART + "\n\ndef spare(a):\n    return a\n")
    code, _ = run(project, check(GOOD, **how), "--challenge")
    assert code == 0
    code, printed = shown(project)
    assert code == 0
    assert said in printed and unsaid not in printed


@pytest.mark.parametrize("good_check, hinted", [(False, True), (True, False)])
def test_a_check_that_read_the_original_gets_a_hint(project, good_check, hinted):
    original = "import sys; sys.path.insert(0, %r); " % str(project)
    argv = GOOD if good_check else [PY, "-c", original + GOOD[2]]
    run(project, check(argv, about=["cart.py"]), "--challenge")
    code, printed = shown(project)
    assert code == (0 if good_check else 1)
    assert ("installed copy of your code" in printed) is hinted


def test_your_files_are_never_changed(project):
    before = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    run(project, check(GOOD, about=["cart.py"]), "--challenge")
    for path, data in before.items():
        assert path.read_bytes() == data


@pytest.mark.parametrize("name", ["../outside.py", "/etc/hostname", "missing.py", "link.py",
                                  "linked/inner.py"])
def test_a_break_outside_the_copy_is_refused(project, tmp_path_factory, name):
    elsewhere = tmp_path_factory.mktemp("real")
    (elsewhere / "inner.py").write_text("a + b")
    (project / "link.py").symlink_to(elsewhere / "inner.py")
    (project / "linked").symlink_to(elsewhere)
    how = {"breaks": [{"file": name, "find": "a + b", "replace": "a - b"}]}
    code, row = run(project, check(GOOD, **how), "--challenge")
    assert (code, row["result"]) == (1, "not_tested")
    assert (elsewhere / "inner.py").read_text() == "a + b"


def test_an_absolute_path_to_a_real_file_is_refused(project):
    """The dangerous one: the file exists and the break fits, so only the rule stops it."""
    real = project / "cart.py"
    how = {"breaks": [{"file": str(real), "find": "a + b", "replace": "a - b"}]}
    code, row = run(project, check(GOOD, **how), "--challenge")
    assert (code, row["result"]) == (1, "not_tested")
    assert "outside the project" in row["challenge"]["reason"]
    assert real.read_text() == CART


@pytest.mark.parametrize("item", [
    {"file": "cart.py", "find": "nowhere", "replace": "x"},
    {"file": "cart.py", "find": "a", "replace": "x"},
    {"file": "cart.py", "find": "a + b", "replace": "a + b"},
    {"file": "cart.py", "find": "", "replace": "x"},
    {"file": "cart.py"}, "cart.py"])
def test_a_break_that_is_not_exact_is_refused(project, item):
    code, row = run(project, check(GOOD, breaks=[item]), "--challenge")
    assert (code, row["result"]) == (1, "not_tested")


@pytest.mark.parametrize("argv", [GOOD, WEAK])
def test_a_break_that_only_makes_a_file_unreadable_is_refused(project, argv):
    """Any import notices that, so even a hollow check would look proven."""
    how = {"breaks": [{"file": "cart.py", "find": "(a, b):", "replace": "(a, b:"}]}
    code, row = run(project, check(argv, **how), "--challenge")
    assert (code, row["result"]) == (1, "not_tested")
    assert "unreadable" in row["challenge"]["reason"]


def test_a_pass_says_whether_the_check_was_seen_to_fail(project):
    plain = run(project, check(GOOD, **WRITTEN))[1]
    proven = run(project, check(GOOD, **WRITTEN), "--challenge")[1]
    hollow = run(project, check(WEAK, **WRITTEN), "--challenge")[1]
    assert [r["seen_to_fail"] for r in (plain, proven, hollow)] == [False, True, False]
    assert "never seen to fail" not in shown(project)[1]
    run(project, check(GOOD, **WRITTEN))
    assert "never seen to fail" in shown(project, challenge=False)[1]


def test_a_check_tied_to_the_real_folder_is_not_proven(project):
    """It reads the original, so it cannot see the break in the copy."""
    argv = [PY, "-c", "import sys; sys.path[0] = %r; import cart; assert cart.total(2, 3) == 5"
            % str(project)]
    code, row = run(project, check(argv, **WRITTEN), "--challenge")
    assert (code, row["result"]) == (1, "unproven")


def test_a_stale_bytecode_cache_does_not_hide_a_break(project):
    """Python can trust an old .pyc and run unbroken code.

    That happens when size and whole-second mtime match, which depends on timing. An
    unchecked .pyc is always trusted, so this does not depend on how fast the test runs.
    """
    py_compile.compile(str(project / "cart.py"), doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    assert list(project.glob("__pycache__/cart*"))
    code, row = run(project, check(GOOD, **WRITTEN), "--challenge")
    assert (code, row["challenge"]["result"]) == (0, "proven")


def test_a_check_that_repairs_the_break_is_not_believed(project):
    argv = [PY, "-c", "open('cart.py', 'w').write(%r)" % CART]
    code, row = run(project, check(argv, **WRITTEN), "--challenge")
    assert (code, row["result"]) == (1, "not_tested")
    assert "rewrote" in row["challenge"]["reason"]


def test_a_contradicted_claim_is_not_challenged(project):
    code, row = run(project, check([PY, "-c", "raise SystemExit(1)"], **WRITTEN), "--challenge")
    assert (code, row["result"]) == (1, "contradicted")
    assert "challenge" not in row


def test_strict_alone_is_an_error(project):
    assert run(project, check(GOOD), "--strict")[0] == 2


def test_automatic_breaks_change_code_and_still_parse():
    source = ('"""doc 1"""\n# é > 1\ndef f(x):\n    """doc 2"""\n'
              "    name = 'é'; ok = x > 3 and x != 9\n    return (x * 2) if ok else None\n").encode()
    found = python_breaks(source)
    assert len(found) >= 6
    texts = [source[:a] + new + source[b:] for a, b, new, _ in found]
    assert len(set(texts)) == len(texts) and source not in texts
    for text in texts:
        compile(text, "broken", "exec")
        assert b"doc 1" in text and b"doc 2" in text
