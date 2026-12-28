#!/usr/bin/env python3
"""Show the commands behind a claims file, and run them once a person approved.

    check_claims.py claims.json                     show the commands, run nothing
    check_claims.py claims.json --approved SHA256   run them, if the file is unchanged

Exit codes: 0 every claim held, 1 at least one did not, 2 unusable file or tool
error, 3 not approved and nothing was run.

This file decides nothing about claims. `vendor/` holds exact copies of ELOHIM's own
checker, and every result comes from there.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import shlex
import sys
import tempfile
from pathlib import Path

# Never leave compiled files in the plugin's own folder.
sys.dont_write_bytecode = True

VENDOR = Path(__file__).resolve().parent / "vendor"
sys.path.insert(0, str(VENDOR))

import check  # noqa: E402

HELD, FAILED, UNUSABLE, NOT_APPROVED = 0, 1, 2, 3


def visible(text: str, keep: str = "") -> str:
    """Escape what a terminal would hide or act on, so a claim cannot disguise itself."""
    return "".join(c if c in keep or c.isprintable() else repr(c)[1:-1] for c in text)


def run_checker(*argv: str) -> tuple[int, str]:
    """Run ELOHIM's checker and return its exit code and everything it printed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = check.main(list(argv), VENDOR)
    return code, visible(out.getvalue(), keep="\n")


def show(claims: list) -> None:
    print("These commands will run in %s" % visible(str(Path.cwd())))
    for number, claim in enumerate(claims, 1):
        spec = claim.get("check") or {}
        command = shlex.join(map(str, spec.get("argv") or []))
        print("\n%d. %s" % (number, visible(claim["text"])))
        print("   command: %s" % (visible(command) or "(none, so this claim will fail)"))
        if command:
            print("   true if it exits with: %s" % spec.get("expect_exit"))


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("claims", type=Path, help="claims file (JSON)")
    ap.add_argument("--approved", metavar="SHA256",
                    help="checksum of the file whose commands a person approved")
    args = ap.parse_args()

    try:
        raw = args.claims.read_bytes()
    except OSError as exc:
        print("cannot read the claims file: %s" % visible(str(exc)), file=sys.stderr)
        return UNUSABLE
    sha = hashlib.sha256(raw).hexdigest()

    # What was approved is what runs: a private copy, taken before the comparison.
    with tempfile.TemporaryDirectory(prefix="elohim-check-") as folder:
        copy = Path(folder) / "claims.json"
        copy.write_bytes(raw)

        code, printed = run_checker("--show", str(copy))
        if code != 0:
            print(printed.replace(visible(str(copy)), visible(str(args.claims))),
                  end="", file=sys.stderr)
            return UNUSABLE

        if args.approved != sha:
            show(json.loads(raw)["claims"])
            print("\nsha256: %s" % sha)
            if args.approved is not None:
                print("NOT RUN: the file changed, or this is not its checksum.")
            print("NOT RUN: a person must approve these commands first.")
            return NOT_APPROVED

        code, printed = run_checker(str(copy))
        print(printed, end="")
        return code if code in (HELD, FAILED) else UNUSABLE


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # A crash exits 1 by default, which here means "a claim failed".
        print("tool error: %s: %s" % (type(exc).__name__, visible(str(exc))), file=sys.stderr)
        sys.exit(UNUSABLE)
