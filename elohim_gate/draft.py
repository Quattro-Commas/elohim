"""`elohim draft`: turn a recorded agent session into a claims file to finish.

Two earlier extractors guessed what prose meant. One was wrong about 79% of the
time and the other almost always, so this does not guess. It reads only recorded
structure: which commands ran, and whether the record says they failed.

  * A command that ran a known test, type or lint tool and was not recorded as failed
    becomes a claim with that command as its check.
  * Every sentence of the agent's last message becomes a claim with NO check. A claim
    without a check fails, so nothing the agent said can be left out silently: a
    person has to give each one a check or delete it.

The record is not proof. `elohim check` runs every command again.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path

#: First words that identify a checking tool. Exact, so a miss is visible in review.
TOOLS = (
    ("pytest",), ("python", "-m", "pytest"), ("python3", "-m", "pytest"),
    ("python", "-m", "unittest"), ("python3", "-m", "unittest"),
    ("uv", "run", "pytest"), ("tox",), ("nox",), ("mypy",), ("ruff", "check"),
    ("npm", "test"), ("npm", "run", "test"), ("npm", "run", "build"), ("npm", "run", "lint"),
    ("npx", "tsc"), ("npx", "vitest"), ("npx", "jest"), ("pnpm", "test"), ("yarn", "test"),
    ("bun", "test"), ("cargo", "test"), ("cargo", "check"), ("cargo", "clippy"),
    ("go", "test"), ("go", "vet"), ("make", "test"), ("make", "check"), ("mvn", "test"),
    ("gradle", "test"), ("./gradlew", "test"), ("dotnet", "test"),
)
#: A shell feature means the recorded result may not be the tool's own, e.g. `|| true`.
SHELL = set("|&;<>`$(){}\n*?~")


def _blocks(entry: object) -> list[dict]:
    message = entry.get("message") if isinstance(entry, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def read(lines: list[str]) -> tuple[list[tuple[str, bool]], str]:
    """([(command, recorded as failed)], the agent's last message)."""
    commands: dict[str, list] = {}
    last = ""
    for line in lines:
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("isSidechain"):
            continue
        for block in _blocks(entry):
            kind = block.get("type")
            if entry.get("type") == "assistant" and kind == "text":
                last = str(block.get("text", ""))
            elif kind == "tool_use" and isinstance(block.get("input"), dict):
                command = block["input"].get("command")
                if isinstance(command, str):
                    commands[str(block.get("id"))] = [command, None]
            elif kind == "tool_result" and str(block.get("tool_use_id")) in commands:
                commands[str(block["tool_use_id"])][1] = bool(block.get("is_error"))
    return [(c, failed) for c, failed in commands.values() if failed is not None], last


def sentences(text: str) -> list[str]:
    text = re.sub(r"```.*?(```|\Z)", " ", text, flags=re.DOTALL)
    out = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(#+|[-*+>]|\d+[.)])\s+", "", line).replace("**", "").strip()
        if not re.search(r"\w", line) or set(line) <= set("|-: "):
            continue
        out += [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9`\"'])", line) if p.strip()]
    return list(dict.fromkeys(out))


def draft(lines: list[str]) -> dict:
    commands, last = read(lines)
    latest: dict[tuple[str, ...], bool] = {}
    skipped = 0
    for command, failed in commands:
        if any(c in SHELL for c in command.strip()):
            skipped += any(" ".join(t) in command for t in TOOLS)
            continue
        try:
            argv = tuple(shlex.split(command))
        except ValueError:
            continue
        if any(argv[:len(t)] == t for t in TOOLS):
            latest.pop(argv, None)
            latest[argv] = failed  # only the last run of a command counts
    claims = [{"id": "ran-%d" % i, "text": "`%s` passes" % shlex.join(argv),
               "check": {"argv": list(argv), "expect_exit": 0}}
              for i, (argv, failed) in enumerate(latest.items(), 1) if not failed]
    claims += [{"id": "said-%d" % i, "text": text, "check": None}
               for i, text in enumerate(sentences(last), 1)]
    return {"schema": "elohim.claim_ledger.claims/1", "author": "drafted from a session record",
            "claims": claims,
            "draft": {"last_run_failed": [shlex.join(a) for a, f in latest.items() if f],
                      "checks_inside_shell_commands_not_used": skipped}}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="elohim draft",
        description="Draft a claims file from a Claude Code session record (.jsonl). It "
                    "runs nothing. Give every \"said\" claim a check or delete it.")
    ap.add_argument("session", help="session record, one JSON object per line")
    args = ap.parse_args(argv)
    try:
        lines = Path(args.session).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        print("elohim draft: cannot read %s: %s" % (args.session, exc), file=sys.stderr)
        return 2
    doc = draft(lines)
    if not doc["claims"]:
        print("elohim draft: found no commands or final message in %s" % args.session,
              file=sys.stderr)
        return 2
    print(json.dumps(doc, indent=2, ensure_ascii=False))
    ran = sum(c["check"] is not None for c in doc["claims"])
    print("%d claims with a check, %d sentences that still need one"
          % (ran, len(doc["claims"]) - ran), file=sys.stderr)
    return 0
