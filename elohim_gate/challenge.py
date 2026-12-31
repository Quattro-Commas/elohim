"""Could the check behind a claim have failed? Break the subject and find out.

`elohim check` shows that a check agrees with a claim. A check can agree because
the claim is true, or because it would have agreed with anything. This module
tells the two apart: it copies the project to a temporary folder, breaks what the
claim is about, runs the same command there, and looks for the answer to change.

A claim can say how to break it:

    "breaks": [{"file": "cart.py", "find": "a + b", "replace": "a - b"}]

or only what it is about, and Python files are then broken automatically:

    "about": ["cart.py"]

Nothing here is a judgement and no model is involved. Breaks are only ever written to
the copy: one is refused unless its file is a plain file inside it. The check itself is
the caller's command and is not contained, so one that writes to an absolute path still
changes the real file.
"""

from __future__ import annotations

import ast
import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

#: Left out of the copy. Caches matter for correctness, not size: Python trusts a
#: cached .pyc when the source's size and whole-second mtime match, so a same-size
#: break made within that second would run the unbroken code and look missed.
SKIP = ("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git")

DEFAULT_LIMIT = 20
DEFAULT_TIMEOUT = 120

_COMPARE = {ast.Eq: "!=", ast.NotEq: "==", ast.Lt: ">=", ast.GtE: "<",
            ast.Gt: "<=", ast.LtE: ">", ast.In: "not in", ast.NotIn: "in",
            ast.Is: "is not", ast.IsNot: "is"}
_ARITHMETIC = {ast.Add: "-", ast.Sub: "+", ast.Mult: "+", ast.Div: "*",
               ast.FloorDiv: "*", ast.Mod: "*"}


class Refused(ValueError):
    """A break that cannot be made safely or exactly as written."""


def _inside(root: Path, name: object) -> Path:
    """The plain file `name` inside `root`, or Refused."""
    if not isinstance(name, str) or not name.strip():
        raise Refused("a break needs a file name")
    path = root / name
    if Path(name).is_absolute() or ".." in Path(name).parts:
        raise Refused("%s is outside the project folder" % name)
    walk = root
    for part in Path(name).parts:
        walk = walk / part
        if walk.is_symlink():
            raise Refused("%s goes through a link, which could lead to your real files" % name)
    if not path.is_file():
        raise Refused("%s is not a file in the project folder" % name)
    return path


def _offsets(source: bytes) -> list[int]:
    starts, at = [0], 0
    for line in source.splitlines(keepends=True):
        at += len(line)
        starts.append(at)
    return starts


def python_breaks(source: bytes) -> list[tuple[int, int, bytes, str]]:
    """Every (start, end, new text, description) this module knows how to make.

    ast reports columns in UTF-8 bytes, so all of this works on bytes.
    """
    tree = ast.parse(source)
    starts = _offsets(source)

    def pos(line: int, col: int) -> int:
        return starts[line - 1] + col

    found = []

    def swap(left: ast.expr, right: ast.expr, new: str, old: ast.AST) -> None:
        a = pos(left.end_lineno, left.end_col_offset)
        b = pos(right.lineno, right.col_offset)
        gap = source[a:b]
        # Parentheses or a comment between the operands: skip, never guess.
        if any(c in gap for c in b"()#\\\n"):
            return
        found.append((a, b, b" " + new.encode() + b" ",
                      "line %d: %s becomes %s" % (left.end_lineno, gap.decode().strip(), new)))

    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            swap(node.left, node.comparators[0], _COMPARE[type(node.ops[0])], node)
        elif isinstance(node, ast.BinOp) and type(node.op) in _ARITHMETIC:
            swap(node.left, node.right, _ARITHMETIC[type(node.op)], node)
        elif isinstance(node, ast.BoolOp) and len(node.values) == 2:
            swap(node.values[0], node.values[1],
                 "or" if isinstance(node.op, ast.And) else "and", node)
        elif isinstance(node, ast.Return) and node.value is not None and not (
                isinstance(node.value, ast.Constant) and node.value.value is None):
            a = pos(node.value.lineno, node.value.col_offset)
            b = pos(node.value.end_lineno, node.value.end_col_offset)
            # `return (a + b)`: the value's span excludes the parentheses, which is fine.
            found.append((a, b, b"None", "line %d: returns None" % node.lineno))
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                new = str(not node.value)
            elif isinstance(node.value, int):
                new = str(node.value + 1)
            else:
                continue
            a = pos(node.lineno, node.col_offset)
            b = pos(node.end_lineno, node.end_col_offset)
            found.append((a, b, new.encode(),
                          "line %d: %s becomes %s" % (node.lineno, source[a:b].decode(), new)))

    keep = []
    for start, end, new, what in sorted(set(found)):
        broken = source[:start] + new + source[end:]
        try:
            ast.parse(broken)
        except (SyntaxError, ValueError):
            continue  # a syntax error is caught by any import, so it proves little
        keep.append((start, end, new, what))
    return keep


def _parses(source: bytes) -> bool:
    try:
        ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    return True


def _spread(items: list, limit: int) -> list:
    """`limit` items, evenly spaced and always the same ones."""
    if len(items) <= limit:
        return items
    return [items[i * len(items) // limit] for i in range(limit)]


def _run(argv: list[str], cwd: Path, timeout: float) -> int | None:
    """The exit code, or None when the command gave no answer."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PWD": str(cwd)}
    try:
        proc = subprocess.Popen(argv, cwd=str(cwd), env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                start_new_session=(os.name == "posix"))
    except OSError:
        return None
    try:
        return proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL)  # the command's children too
        else:
            proc.kill()
        proc.wait()
        return None


def plan(claim: dict, root: Path, limit: int) -> tuple[list[tuple[str, bytes, str]], bool]:
    """([(file, broken contents, description)], were they written by a person)."""
    check = claim["check"]
    written = check.get("breaks")
    if written is not None:
        if not isinstance(written, list) or not written:
            raise Refused("\"breaks\" must be a list with at least one break")
        out = []
        for item in written:
            if not isinstance(item, dict):
                raise Refused("each break needs \"file\", \"find\" and \"replace\"")
            find, replace = item.get("find"), item.get("replace")
            if not isinstance(find, str) or not find or not isinstance(replace, str):
                raise Refused("each break needs \"file\", \"find\" and \"replace\"")
            source = _inside(root, item.get("file")).read_bytes()
            count = source.count(find.encode())
            if count != 1:
                raise Refused("%r appears %d times in %s, not once" % (find, count, item["file"]))
            if find == replace:
                raise Refused("a break must change something: %r" % find)
            broken = source.replace(find.encode(), replace.encode())
            if item["file"].endswith(".py") and _parses(source) and not _parses(broken):
                raise Refused("a break may not make %s unreadable: any import notices that, "
                              "so it proves nothing" % item["file"])
            out.append((item["file"], broken,
                        "%s: %r becomes %r" % (item["file"], find, replace)))
        return out, True

    about = check.get("about")
    if about is None:
        return [], False
    if not isinstance(about, list) or not about:
        raise Refused("\"about\" must be a list of files")
    out = []
    for name in about:
        source = _inside(root, name).read_bytes()
        if not str(name).endswith(".py"):
            raise Refused("%s is not a Python file, so write \"breaks\" for it" % name)
        try:
            options = python_breaks(source)
        except (SyntaxError, ValueError) as exc:
            raise Refused("%s cannot be parsed: %s" % (name, exc)) from exc
        out += [(name, source[:a] + new + source[b:], "%s %s" % (name, what))
                for a, b, new, what in options]
    if not out:
        raise Refused("nothing in %s can be broken automatically, so write \"breaks\""
                      % ", ".join(about))
    return _spread(out, limit), False


def challenge(claim: dict, cwd: Path, *, limit: int = DEFAULT_LIMIT,
              timeout: float = DEFAULT_TIMEOUT, strict: bool = False) -> dict:
    """Break the claim's subject and report whether its check noticed.

    result:
      proven      the check noticed (every written break, or at least one automatic)
      unproven    it missed a written break, or every automatic one
      unproven    also when a break gave no answer and nothing else settled it
      not_tested  the claim names neither "breaks" nor "about", or a break was refused

    An automatic break can leave behaviour unchanged, so a missed one is listed but
    does not sink a claim unless `strict` is set. A written one always does.
    """
    out = {"result": "not_tested", "caught": 0, "missed": [], "no_answer": [], "reason": ""}
    check = claim.get("check") or {}
    if "breaks" not in check and "about" not in check:
        out["reason"] = "the claim does not say what to break"
        return out
    argv, expect = [str(a) for a in check["argv"]], check["expect_exit"]

    with tempfile.TemporaryDirectory(prefix="elohim-") as temporary:
        root = Path(temporary) / "copy"
        try:
            shutil.copytree(cwd, root, symlinks=True, ignore=shutil.ignore_patterns(*SKIP))
            breaks, written = plan(claim, root, limit)
        except (Refused, OSError, shutil.Error) as exc:
            out["reason"] = str(exc)
            return out

        if _run(argv, root, timeout) != expect:
            out["reason"] = "the check does not pass in a copy of the project"
            return out
        for name, broken, what in breaks:
            path = root / name
            original = path.read_bytes()
            path.write_bytes(broken)
            code = _run(argv, root, timeout)
            if path.is_file() and not path.is_symlink() and path.read_bytes() != broken:
                out["reason"] = "the check rewrote %s, so its answer means nothing" % name
                return out
            path.write_bytes(original)
            if code is None:
                out["no_answer"].append(what)
            elif code == expect:
                out["missed"].append(what)
            else:
                out["caught"] += 1
        if _run(argv, root, timeout) != expect:
            out["reason"] = "the check no longer passes after the breaks were undone"
            return out

    all_needed = written or strict
    if all_needed:
        good = not out["missed"] and not out["no_answer"]
    else:
        good = out["caught"] > 0
    out["result"] = "proven" if good else "unproven"
    return out
