"""`elohim check`: run the checks behind somebody's claims, from where you stand.

`claim-ledger` already measures a claims file, but its own verdict is about the
pinned fixture this repository ships, so any other file reads FAIL there by
construction. This command asks the question a user has: did every claim in
*my* file reproduce, in *this* directory?

It measures nothing itself. Every row comes from the instrument's `measure()`,
and this file only decides what the rows add up to.

It RUNS the commands in the claims file. Read a file you did not write first;
`--show` prints the commands without running them.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shlex
import sys
import tempfile
from pathlib import Path

from elohim_gate import shell

EXAMPLE = {
    "schema": "elohim.claim_ledger.claims/1",
    "author": "who made these claims",
    "claims": [
        {
            "id": "tests-pass",
            "text": "the unit tests pass",
            "check": {
                "argv": ["python3", "-m", "pytest", "-q", "tests"],
                "expect_exit": 0,
                "asserts": "tests",
            },
        }
    ],
}

MEANING = {
    "reproduced": "the check ran and agreed",
    "contradicted": "the check ran and disagreed",
    "unverified": "the claim names no check",
    "no_op_check": "the check looks at nothing",
    "off_scope_check": "the check does not mention what the claim is about",
    "check_never_ran": "the check could not run",
    "no_expectation": "the claim does not say which exit code it expects",
    "hidden_failure": "the check can pass even when what it runs fails",
    "unproven": "the check passes, but it missed a break it should have noticed",
    "not_tested": "the check passes, but nothing shows it could have failed",
}

#: A good check looks hollow when it never reads the copy, so say so where it happens.
ORIGINAL = ("if the command uses an absolute path or an installed copy of your code, it "
            "read the original, not the broken copy")


def _load_instrument(skills: Path):
    path = skills / "claim-ledger" / "instrument" / "claim_ledger.py"
    spec = importlib.util.spec_from_file_location("elohim_claim_ledger", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.run_check = _with_own_cache(module.run_check)  # the instrument itself is pinned
    return module


def _with_own_cache(run_check):
    """Give every check an empty Python cache of its own.

    Python trusts a cached .pyc when the source has the same size and whole-second
    mtime. After an edit of one digit within that second, a check would run the old
    code and agree with a claim that is no longer true.
    """
    name = "PYTHONPYCACHEPREFIX"

    def run(argv: list[str], cwd: Path) -> dict:
        before = os.environ.get(name)
        with tempfile.TemporaryDirectory(prefix="elohim-cache-",
                                         ignore_cleanup_errors=True) as empty:
            os.environ[name] = empty
            try:
                return run_check(argv, cwd)
            finally:
                if before is None:
                    del os.environ[name]
                else:
                    os.environ[name] = before
    return run


def _problem(doc: object) -> str | None:
    """Why this document cannot be measured, or None."""
    if not isinstance(doc, dict) or not isinstance(doc.get("claims"), list):
        return "it needs a top-level object with a \"claims\" list"
    if not doc["claims"]:
        return "it contains no claims, and an empty file proves nothing"
    for number, claim in enumerate(doc["claims"], 1):
        if not isinstance(claim, dict):
            return "claim %d is not an object" % number
        for key in ("id", "text"):
            if not isinstance(claim.get(key), str) or not claim[key].strip():
                return "claim %d needs a text value for \"%s\"" % (number, key)
        check = claim.get("check")
        if check is None:
            continue
        if not isinstance(check, dict) or not isinstance(check.get("argv", []), list):
            return "the check of claim %d needs \"argv\" as a list" % number
        if not isinstance(check.get("asserts", ""), str):
            return "the check of claim %d needs \"asserts\" as text" % number
        expect = check.get("expect_exit")
        if expect is not None and type(expect) is not int:
            return "the check of claim %d needs \"expect_exit\" as a whole number" % number
    return None


def main(argv: list[str], skills: Path) -> int:
    ap = argparse.ArgumentParser(
        prog="elohim check",
        description="Run the check behind every claim in a file. Exit 0: all "
                    "reproduced. Exit 1: at least one did not. Exit 2: the file "
                    "could not be read.",
        epilog="This runs the commands in the file. Use --show to read them first.",
    )
    ap.add_argument("claims", nargs="?", help="claims file (JSON)")
    ap.add_argument("--show", action="store_true",
                    help="print the claims and their commands, run nothing")
    ap.add_argument("--example", action="store_true", help="print a claims file to start from")
    ap.add_argument("--challenge", action="store_true",
                    help="also break what each claim is about, in a temporary copy, and "
                         "fail claims whose check does not notice")
    ap.add_argument("--strict", action="store_true",
                    help="with --challenge, an automatic break that is missed also fails")
    ap.add_argument("--max-breaks", type=int, default=20, metavar="N",
                    help="automatic breaks per claim (default 20)")
    ap.add_argument("--json", action="store_true", help="machine-readable result")
    args = ap.parse_args(argv)

    if args.example:
        print(json.dumps(EXAMPLE, indent=2))
        return 0
    if not args.claims:
        ap.error("give a claims file, or --example to see one")

    if args.max_breaks < 1:
        ap.error("--max-breaks needs a number of 1 or more")
    if args.strict and not args.challenge:
        ap.error("--strict only means something with --challenge")

    path = Path(args.claims).resolve()
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print("elohim check: cannot read %s: %s" % (args.claims, exc), file=sys.stderr)
        return 2
    problem = _problem(doc)
    if problem:
        print("elohim check: %s: %s" % (args.claims, problem), file=sys.stderr)
        return 2

    if args.show:
        for claim in doc["claims"]:
            command = (claim.get("check") or {}).get("argv") or []
            print("%s\n    %s" % (claim["text"], shlex.join(map(str, command)) or "(no check)"))
        return 0

    m = _load_instrument(skills).measure(path, Path.cwd())
    rows = m["rows"]
    # The instrument is pinned, and sees only that the shell exited as expected.
    for claim, row in zip(doc["claims"], rows):
        if row["class"] == "reproduced":
            weak = shell.problem([str(a) for a in claim["check"]["argv"]])
            if weak:
                row["class"] = weak[0]
                m["warnings"].append("%s: %s" % (claim["id"], weak[1]))
    tested: list[dict | None] = [None] * len(rows)
    if args.challenge:
        from elohim_gate.challenge import challenge

        for i, (claim, row) in enumerate(zip(doc["claims"], rows)):
            if row["class"] != "reproduced":
                continue
            tested[i] = challenge(claim, Path.cwd(), limit=args.max_breaks, strict=args.strict)
            if tested[i]["result"] != "proven":
                row["class"] = tested[i]["result"]
    # Decided on the rows, not on the instrument's `verdict_ok`, which does not
    # count a check that names no expected exit code.
    held = sum(1 for row in rows if row["class"] == "reproduced")
    ok = held == len(rows) and not m["self_authored"]

    if args.json:
        print(json.dumps({
            "schema": "elohim.check/1",
            "verdict": "PASS" if ok else "FAIL",
            "reproduced": held,
            "total": len(rows),
            "self_authored": m["self_authored"],
            "claims": [
                {"id": c["id"], "text": c["text"], "result": r["class"],
                 "expected_exit": r["expect_exit"], "actual_exit": r["actual_exit"],
                 "command": (c.get("check") or {}).get("argv"),
                 "seen_to_fail": bool(t and t["caught"]),
                 **({"challenge": t} if t else {})}
                for c, r, t in zip(doc["claims"], rows, tested)
            ],
            "warnings": m["warnings"],
        }, indent=2))
        return 0 if ok else 1

    for claim, row, test in zip(doc["claims"], rows, tested):
        mark = "ok  " if row["class"] == "reproduced" else "FAIL"
        print("%s  %s" % (mark, claim["text"]))
        if row["class"] != "reproduced":
            print("      %s: %s" % (row["class"], MEANING.get(row["class"], "")))
        if test:
            total = test["caught"] + len(test["missed"]) + len(test["no_answer"])
            if total:
                print("      noticed %d of %d breaks" % (test["caught"], total))
            for what in test["missed"]:
                print("      missed: %s" % what)
            if test["missed"] and not test["caught"]:
                print("      " + ORIGINAL)
            for what in test["no_answer"]:
                print("      no answer: %s" % what)
            if test["reason"]:
                print("      %s" % test["reason"])
    for warning in m["warnings"]:
        print("note  %s" % warning)
    if m["self_authored"]:
        print("FAIL  these claims were written by the run being judged")
    print("\n%d of %d claims reproduced\nverdict %s" % (held, len(rows), "PASS" if ok else "FAIL"))
    if ok and not args.challenge:
        print("Passed, but never seen to fail: --challenge tests whether each check could.")
    if args.challenge and ok:
        left = sum(len(x["missed"]) + len(x["no_answer"]) for x in tested if x)
        if left:
            print("Every check noticed at least one break, but %d went unnoticed (listed above)."
                  % left)
        else:
            print("Every check noticed every break that was tried.")
    print("This says the checks agree with the claims, not that the work is good.")
    return 0 if ok else 1
