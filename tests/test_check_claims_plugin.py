"""The `elohim-check` plugin holds instructions only, and matches its source.

Anthropic's directory refuses scripts from an organisation that is not Verified. That
rule runs on their side after a submission, so this holds the tree to it before one.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "elohim-check"
SKILL = Path("skills/check-claims/SKILL.md")


@pytest.fixture
def sync():
    spec = importlib.util.spec_from_file_location(
        "sync_adapters_for_plugin", ROOT / "tools" / "sync_adapters.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_committed_plugin_matches_its_source(sync):
    assert sync.verify_assembled(sync.check_plugin_files(), PLUGIN) == 0


@pytest.mark.parametrize(("change", "label"), [
    (lambda d: (d / "README.md").write_text("edited"), "DIFFERS"),
    (lambda d: (d / SKILL).unlink(), "MISSING"),
    (lambda d: (d / "extra.md").write_text("x"), "EXTRA"),
])
def test_control_a_changed_plugin_is_refused(sync, tmp_path, capsys, change, label):
    files, dst = sync.check_plugin_files(), tmp_path / "elohim-check"
    sync.assemble(files, dst)
    assert sync.verify_assembled(files, dst) == 0
    change(dst)
    assert sync.verify_assembled(files, dst) == 1
    assert label in capsys.readouterr().err


@pytest.mark.parametrize(("name", "text"), [
    ("skills/check-claims/run.py", "print(1)\n"),
    ("skills/check-claims/run.sh", "true\n"),
    ("notes.md", "#!/bin/sh\n"),
])
def test_control_a_script_in_the_source_is_refused(sync, tmp_path, monkeypatch, name, text):
    source = tmp_path / "source"
    sync.assemble(sync.check_plugin_files(), source)
    monkeypatch.setattr(sync, "CHECK_SOURCE", source)
    assert sync.check_plugin_files()
    (source / name).write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit, match=re.escape(name)):
        sync.check_plugin_files()


def test_the_marketplace_entry_points_at_the_plugin():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
    entry = next(p for p in market["plugins"] if p["name"] == manifest["name"])
    assert (ROOT / entry["source"]).resolve() == PLUGIN


def exit_code_rule_missing(text: str) -> bool:
    """Without both halves, a silent `grep` or `diff` failure reads as a pass."""
    return not ('echo "exit code: $?"' in text and "If it is missing, you do not know" in text)


def test_the_skill_makes_every_exit_code_visible():
    text = (PLUGIN / SKILL).read_text(encoding="utf-8")
    assert not exit_code_rule_missing(text)
    assert exit_code_rule_missing(text.replace('echo "exit code: $?"', ""))
    assert exit_code_rule_missing(text.replace("If it is missing, you do not know", ""))
