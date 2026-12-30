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
import shlex
import sys
from pathlib import Path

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
}


def _load_instrument(skills: Path):
    path = skills / "claim-ledger" / "instrument" / "claim_ledger.py"
    spec = importlib.util.spec_from_file_location("elohim_claim_ledger", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
    ap.add_argument("--json", action="store_true", help="machine-readable result")
    args = ap.parse_args(argv)

    if args.example:
        print(json.dumps(EXAMPLE, indent=2))
        return 0
    if not args.claims:
        ap.error("give a claims file, or --example to see one")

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
                 "command": (c.get("check") or {}).get("argv")}
                for c, r in zip(doc["claims"], rows)
            ],
            "warnings": m["warnings"],
        }, indent=2))
        return 0 if ok else 1

    for claim, row in zip(doc["claims"], rows):
        mark = "ok  " if row["class"] == "reproduced" else "FAIL"
        print("%s  %s" % (mark, claim["text"]))
        if row["class"] != "reproduced":
            print("      %s: %s" % (row["class"], MEANING.get(row["class"], "")))
    for warning in m["warnings"]:
        print("note  %s" % warning)
    if m["self_authored"]:
        print("FAIL  these claims were written by the run being judged")
    print("\n%d of %d claims reproduced\nverdict %s" % (held, len(rows), "PASS" if ok else "FAIL"))
    print("This says the checks agree with the claims, not that the work is good.")
    return 0 if ok else 1
