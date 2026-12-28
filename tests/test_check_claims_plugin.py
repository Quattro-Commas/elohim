"""The `elohim-check` plugin, run from a copy outside this repository.

A plugin is installed as a folder on its own, so testing it in the checkout would
pass even if it reached back into this tree for a file it does not carry.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "elohim-check"
SCRIPT = Path("skills/check-claims/scripts/check_claims.py")
PY = sys.executable
TOUCH = {"argv": [PY, "-c", "open('ran.txt', 'w')"], "expect_exit": 0}


@pytest.fixture
def project(tmp_path):
    shutil.copytree(PLUGIN, tmp_path / "plugin", ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "project").mkdir()
    return tmp_path / "project"


def write(project, *checks, text="claim"):
    path = project.parent / "claims.json"
    path.write_text(json.dumps({"author": "agent", "claims": [
        {"id": "c%d" % i, "text": text, **({"check": c} if c else {})}
        for i, c in enumerate(checks)]}), encoding="utf-8")
    return path


def run(project, *args):
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "ELOHIM_CLAIM_AUTHOR")}
    return subprocess.run([PY, str(project.parent / "plugin" / SCRIPT), *map(str, args)],
                          cwd=project, capture_output=True, text=True, env=env)


def approve(project, path):
    return run(project, path, "--approved", hashlib.sha256(path.read_bytes()).hexdigest())


def exits(code, **extra):
    return {"argv": [PY, "-c", "raise SystemExit(%d)" % code], "expect_exit": 0, **extra}


def test_an_approved_true_claim_passes_and_leaves_the_plugin_untouched(project):
    before = sorted((project.parent / "plugin").rglob("*"))
    done = approve(project, write(project, TOUCH))
    assert done.returncode == 0, done.stdout + done.stderr
    assert (project / "ran.txt").exists(), "the check did not run in the caller's folder"
    assert sorted((project.parent / "plugin").rglob("*")) == before


@pytest.mark.parametrize(("check", "result"), [
    (exits(1), "contradicted"),
    (None, "unverified"),
    ({"argv": ["true"], "expect_exit": 0}, "no_op_check"),
    (exits(0, asserts="src/payments"), "off_scope_check"),
    ({"argv": ["no-such-program-here"], "expect_exit": 0}, "check_never_ran"),
])
def test_control_one_hollow_claim_fails_the_file(project, check, result):
    done = approve(project, write(project, exits(0), check))
    assert done.returncode == 1, done.stdout + done.stderr
    assert result in done.stdout


@pytest.mark.parametrize("approval", [(), ("--approved", "0" * 64), ("--approved", "")])
def test_control_nothing_runs_without_the_right_approval(project, approval):
    done = run(project, write(project, TOUCH), *approval)
    assert done.returncode == 3, done.stdout + done.stderr
    assert "ran.txt" in done.stdout, "the command was not shown"
    assert not (project / "ran.txt").exists(), "a command ran without approval"


def test_control_an_edit_after_approval_runs_nothing(project):
    old = hashlib.sha256(write(project, exits(0)).read_bytes()).hexdigest()
    done = run(project, write(project, TOUCH), "--approved", old)
    assert done.returncode == 3
    assert "the file changed" in done.stdout
    assert not (project / "ran.txt").exists()


def test_control_characters_cannot_hide_a_command(project):
    """Erase-line, a fake new row and a right-to-left override all stay visible."""
    hostile = "ok\x1b[2K\r\n2. harmless\u202e"
    path = write(project, {"argv": [PY, "-c", "raise SystemExit(1)", hostile],
                           "expect_exit": 0}, text=hostile)
    for done in (run(project, path), approve(project, path)):
        assert not set("\x1b\r\u202e") & set(done.stdout), repr(done.stdout)
    shown = run(project, path).stdout
    assert "\\x1b" in shown and "\\u202e" in shown
    assert not any(line.startswith("2. ") for line in shown.splitlines())


@pytest.mark.parametrize("content", ["not json", "[]", '{"claims": []}', "\udcff"])
def test_an_unusable_file_is_never_a_pass(project, content):
    path = project.parent / "claims.json"
    path.write_bytes(content.encode("utf-8", "surrogateescape"))
    done = approve(project, path)
    assert done.returncode == 2, done.stdout + done.stderr
    assert "Traceback" not in done.stderr


def _sync():
    spec = importlib.util.spec_from_file_location(
        "sync_adapters_for_plugin", ROOT / "tools" / "sync_adapters.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_committed_plugin_matches_its_sources():
    sync = _sync()
    assert sync.verify_assembled(sync.check_plugin_files(), PLUGIN) == 0


@pytest.mark.parametrize(("change", "label"), [
    (lambda d: (d / "README.md").write_text("edited"), "DIFFERS"),
    (lambda d: (d / SCRIPT.parent / "vendor" / "check.py").write_text("edited"), "DIFFERS"),
    (lambda d: (d / "LICENSE").unlink(), "MISSING"),
    (lambda d: (d / "extra.txt").write_text("x"), "EXTRA"),
])
def test_control_a_changed_plugin_is_refused(tmp_path, capsys, change, label):
    sync = _sync()
    files, dst = sync.check_plugin_files(), tmp_path / "elohim-check"
    sync.assemble(files, dst)
    assert sync.verify_assembled(files, dst) == 0
    change(dst)
    assert sync.verify_assembled(files, dst) == 1
    assert label in capsys.readouterr().err
