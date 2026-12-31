"""Break each rule of `--challenge`, `draft` and the CI step on purpose, one at a time.

The tests must fail every time. This edits a temporary copy, never your files.
Run: python3 tools/break_challenge_rules.py (needs pytest)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ("test_hidden_failures.py", "test_challenge.py", "test_draft.py", "test_check_action.py", "test_check_command.py")
CHALLENGE, DRAFT = "elohim_gate/challenge.py", "elohim_gate/draft.py"
SHELL = "elohim_gate/shell.py"
CHECK, ACTION = "elohim_gate/check.py", "actions/check/action.yml"
RULES = [
    ("a missed written break sinks the claim", CHALLENGE, 'good = not out["missed"] and not out["no_answer"]', "good = True"),
    ("missing every automatic break sinks the claim", CHALLENGE, 'good = out["caught"] > 0', "good = True"),
    ("strict needs every automatic break", CHALLENGE, "all_needed = written or strict", "all_needed = written"),
    ("no path out of the copy", CHALLENGE, 'if Path(name).is_absolute() or ".." in Path(name).parts:', "if False:"),
    ("no links", CHALLENGE, "if walk.is_symlink():", "if False:"),
    ("a written break is exact", CHALLENGE, "if count != 1:", "if count < 1:"),
    ("a break must change something", CHALLENGE, "if find == replace:", "if False:"),
    ("no bytecode cache in the copy", CHALLENGE, 'SKIP = ("__pycache__", ', "SKIP = ("),
    ("a check may not repair the break", CHALLENGE, "and path.read_bytes() != broken:", "and False:"),
    ("work on a copy", CHALLENGE, "path = root / name\n            original", "path = cwd / name\n            original"),
    ("only a proven check passes", CHECK, 'if tested[i]["result"] != "proven":', "if False:"),
    ("a contradicted claim is not challenged", CHECK, 'if row["class"] != "reproduced":\n                continue', "if False:\n                continue"),
    ("a pass admits missed breaks", CHECK, "        if left:", "        if False:"),
    ("a check that read the original gets a hint", CHECK, 'if test["missed"] and not test["caught"]:', "if False:"),
    ("a pipe is refused", SHELL, 'if "|" in marks and "pipefail" not in on:', "if False:"),
    ("an or is refused", SHELL, 'if "||" in marks:', "if False:"),
    ("a semicolon is refused", SHELL, 'if (";" in marks or "\\n" in marks) and "errexit" not in on:', "if False:"),
    ("quoted text is not an operator", SHELL, "elif char in \"'\\\"\":", "elif False:"),
    ("a refused command fails its claim", CHECK, 'row["class"] = weak[0]', "pass"),
    ("a break may not only be a syntax error", CHALLENGE, "and _parses(source) and not _parses(broken)", "and False"),
    ("a pass admits it was never seen to fail", CHECK, "if ok and not args.challenge:", "if False:"),
    ("a stale Python cache is not used", CHECK, "os.environ[name] = empty", "pass"),
    ("every check has its own cache", CHECK, "os.environ[name] = empty", "os.environ[name] = os.path.join(os.getcwd(), 'shared')"),
    ("the last run counts", DRAFT, "latest[argv] = failed", "latest.setdefault(argv, failed) if not failed else None"),
    ("shell commands are not used", DRAFT, "if any(c in SHELL for c in command.strip()):", "if False:"),
    ("a sentence never gets a check", DRAFT, '"check": None}', '"check": {"argv": ["true"], "expect_exit": 0}}'),
    ("side agents are ignored", DRAFT, 'or entry.get("isSidechain")', ""),
    ("a call without a result is ignored", DRAFT, "if failed is not None]", "]"),
    ("the project cannot replace the tool", ACTION, "python3 -I -c", "python3 -c"),
    ("a misspelt option is refused", ACTION, "must be true or false\"; exit 2", "must be true or false\"; true"),
    ("a claims file name is not an option", ACTION, '-- "$ELOHIM_CLAIMS"', '"$ELOHIM_CLAIMS"'),
]


def tests_pass(copy: Path) -> bool:
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
         *("tests/" + t for t in TESTS)], cwd=copy, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(copy), "PYTHONDONTWRITEBYTECODE": "1"})
    if done.returncode not in (0, 1):  # 1 means a test failed; the rest is a broken setup
        sys.exit(done.stdout + done.stderr)
    return done.returncode == 0


def main() -> int:
    missed = 0
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary) / "copy"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", ".pytest_cache", "out", ".venv"))
        if not tests_pass(copy):
            sys.exit("the tests fail before anything is broken")
        for name, file, old, new in RULES:
            path = copy / file
            original = path.read_text(encoding="utf-8")
            if original.count(old) != 1:
                sys.exit("cannot break this rule, the code has changed: " + name)
            path.write_text(original.replace(old, new), encoding="utf-8")
            caught = not tests_pass(copy)
            path.write_text(original, encoding="utf-8")
            missed += not caught
            print("%s  %s" % ("caught" if caught else "MISSED", name), flush=True)
    print("%d of %d caught" % (len(RULES) - missed, len(RULES)))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
