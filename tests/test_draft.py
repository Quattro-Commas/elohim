"""`elohim draft` reads the record and never decides what a sentence means."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from elohim_gate.draft import draft, sentences

ROOT = Path(__file__).resolve().parent.parent


def ran(number, command, failed=False, **extra):
    return [
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t%d" % number, "name": "Bash",
             "input": {"command": command}}]}, **extra},
        {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "t%d" % number, "is_error": failed,
             "content": "..."}]}, **extra}]


def said(text):
    return [{"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}]


def lines(*parts):
    return [json.dumps(entry) for part in parts for entry in part]


def checks(doc):
    return [c["check"]["argv"] for c in doc["claims"] if c["check"]]


def test_a_recorded_test_run_becomes_a_check():
    doc = draft(lines(ran(1, "pytest -q tests"), ran(2, "ls -la"), said("Done.")))
    assert checks(doc) == [["pytest", "-q", "tests"]]


def test_only_the_last_run_of_a_command_counts():
    doc = draft(lines(ran(1, "npm test"), ran(2, "npm test", failed=True), said("Done.")))
    assert checks(doc) == []
    assert doc["draft"]["last_run_failed"] == ["npm test"]


def test_shell_tricks_are_never_turned_into_a_check():
    doc = draft(lines(ran(1, "pytest || true"), ran(2, "pytest | tail -1"), said("Done.")))
    assert checks(doc) == []
    assert doc["draft"]["checks_inside_shell_commands_not_used"] == 2


def test_a_call_without_a_result_and_a_side_agent_are_ignored():
    doc = draft(lines(ran(1, "pytest")[:1], ran(2, "mypy", isSidechain=True), said("Done.")))
    assert checks(doc) == []


def test_every_sentence_of_the_last_message_needs_a_check():
    doc = draft(lines(said("Earlier."), said("**All tests pass.** I fixed the bug.\n- No TODOs left")))
    assert [c["text"] for c in doc["claims"]] == ["All tests pass.", "I fixed the bug.",
                                                  "No TODOs left"]
    assert all(c["check"] is None for c in doc["claims"])


def test_code_blocks_and_table_rules_are_not_sentences():
    assert sentences("Fixed.\n```\nx = 1\n```\n|---|---|\n") == ["Fixed."]


def test_an_unfinished_draft_fails_the_check(tmp_path):
    """The point of the design: what nobody checked cannot pass."""
    (tmp_path / "s.jsonl").write_text("not json\n" + "\n".join(lines(said("All tests pass."))))
    call = "import sys; sys.path.insert(0, %r); from elohim_gate.cli import main; sys.exit(main())"
    base = [sys.executable, "-c", call % str(ROOT)]
    made = subprocess.run([*base, "draft", "s.jsonl"], cwd=tmp_path, capture_output=True,
                          text=True, env=os.environ)
    assert made.returncode == 0, made.stderr
    (tmp_path / "claims.json").write_text(made.stdout)
    judged = subprocess.run([*base, "check", "claims.json"], cwd=tmp_path, capture_output=True,
                            text=True)
    assert judged.returncode == 1 and "unverified" in judged.stdout


def test_an_empty_record_is_an_error(tmp_path):
    (tmp_path / "s.jsonl").write_text("")
    done = subprocess.run(
        [sys.executable, "-c", "import sys; sys.path.insert(0, %r); from elohim_gate.cli import "
         "main; sys.exit(main())" % str(ROOT), "draft", "s.jsonl"], cwd=tmp_path,
        capture_output=True, text=True)
    assert done.returncode == 2
