"""Can this shell command still fail when the thing it runs fails?

`sh -c "tests | tail"` exits with the status of `tail`, so failing tests look like a
pass. Only the command's own text is read here and nothing is run. A command that could
lose a failure is named, even if it would not have lost one today.

A script in a file is not read, so a pipe inside `./check.sh` is not seen.
"""

from __future__ import annotations

import re

SHELLS = frozenset({"sh", "bash", "dash", "zsh", "ksh", "ash"})
#: Commands that only start another one, so the shell is one of their arguments.
STARTERS = frozenset({"env", "timeout", "nice", "nohup", "stdbuf", "command"})
#: These give the same answer whatever the project contains.
EMPTY = frozenset({"true", ":", "echo", "printf", "exit"})

_SETUP = re.compile(r"\s*set\s+([^;&|\n]*)(?:;|\n|&&)")
#: Not a loss: `&&` keeps a failure, and the others redirect output.
_HARMLESS = re.compile(r"&&|[<>]&|&>>?|>\|")


def _name(word: str) -> str:
    return word.rsplit("/", 1)[-1]


def script_of(argv: list[str]) -> tuple[list[str], str] | None:
    """(shell options, script) when argv runs `<shell> -c script`."""
    if not argv:
        return None
    for i in range(len(argv) if _name(argv[0]) in STARTERS else 1):
        if _name(argv[i]) not in SHELLS:
            continue
        for j in range(i + 1, len(argv)):
            if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", argv[j]):
                return argv[i + 1:j + 1], argv[j + 1] if j + 1 < len(argv) else ""
    return None


def _options(words: list[str]) -> set[str]:
    on = {"pipefail"} if "pipefail" in words else set()
    if "errexit" in words or any(re.fullmatch(r"-[A-Za-z]*e[A-Za-z]*", w) for w in words):
        on.add("errexit")
    return on


def _operators(script: str) -> list[str]:
    """Runs of ; | & < > and single newlines that stand outside quotes."""
    found, run, quote, i = [], "", "", 0
    while i < len(script):
        char = script[i]
        plain = char in ";|&<>"
        if run and not plain:
            found.append(run)
            run = ""
        if char == "\\" and quote != "'":
            i += 1  # the next character is literal
        elif quote:
            quote = "" if char == quote else quote
        elif char in "'\"":
            quote = char
        elif plain:
            run += char
        elif char == "\n":
            found.append(char)
        i += 1
    if quote:
        raise ValueError("unclosed quote")
    return found + [run] if run else found


def problem(argv: list[str]) -> tuple[str, str] | None:
    """(result, reason) when a pass from argv would show nothing, or None."""
    found = script_of(argv)
    if found is None:
        return None
    options, script = found
    on = _options(options)
    script = re.sub(r"\\\n", " ", script)
    script = re.sub(r"(&&|\|)[ \t]*\n\s*", r"\1 ", script)  # the line continues
    while (setup := _SETUP.match(script)) is not None:
        on |= _options(setup.group(1).split())
        script = script[setup.end():]
    script = script.strip().rstrip(";").strip()

    try:
        marks = "".join(_HARMLESS.sub("", run) + " " for run in _operators(script))
    except ValueError:
        return "hidden_failure", "its quotes do not match, so it cannot be read"
    if "||" in marks:
        return "hidden_failure", "`||` replaces a failure with the result of what follows it"
    if "|" in marks and "pipefail" not in on:
        return "hidden_failure", ("a pipe gives the result of its last command only; "
                                  "use `bash -o pipefail -c`")
    if "&" in marks:
        return "hidden_failure", "`&` does not wait for the result"
    if (";" in marks or "\n" in marks) and "errexit" not in on:
        return "hidden_failure", "only the last command decides the result; join them with `&&`"
    if all(not part.split() or _name(part.split()[0]) in EMPTY for part in script.split("&&")):
        return "no_op_check", "it runs nothing that looks at the project"
    return None
