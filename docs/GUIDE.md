# Guide

The technical reference for the numerical gate. For the plugin and `elohim check`, start
with the [README](../README.md).

## What it refuses to do

- It does not trust its own source. `ledger.json` pins the SHA-256 and byte
  count of the instrument. A mismatch is reported with both hashes and can never
  resolve to a passing verdict. A measurement that moved its own ruler proves
  nothing.
- It does not let a regression hide inside the thing that verifies it. Every trap
  is re-derived by `check_traps.py` with its own inline code, never by importing
  the instrument's helpers. A trap that shares the code it tests cannot fail.
- It does not edit its own prose. New measurements land in `backlog.json` and
  stay there until a human promotes them, and every promotion has to name the
  way it can fail.
- It does not let a claim outrun its measurement. A fact's `claim` sentence is
  part of the assertion. This repo shipped one ledger whose prose asserted the
  opposite of the numbers it was pinned to, and every gate stayed green, which
  is exactly why the rule is written down here.
- It does not touch the network or depend on a package. The hygiene lint enforces
  standard-library imports only, plus a tokenizer check for identifiers a shell
  sanitizer can rewrite. The published wheel declares no runtime dependencies
  either, so `pip install` moves code and never resolves a package the gate could
  have been tampered with.

## Commands that hide a failure

`elohim check` refuses a shell command that can pass while the thing it runs fails. The
result is `hidden_failure`, and the note says why.

| Refused | Use instead |
|---|---|
| `sh -c "tests \| tail"` | `bash -o pipefail -c "tests \| tail"`, or only `tests` |
| `sh -c "tests \|\| true"` | `tests` |
| `sh -c "tests; echo done"` | `sh -c "tests && echo done"` |

It reads the text of the command and nothing else, so it does not see a pipe inside a script
file such as `./check.sh`. `--challenge` can still find that.

## Old copies of Python code

Python keeps compiled copies of your code. When a file keeps its size and changes within the
same second, Python can run the old copy. `elohim check` therefore gives every check an empty
cache of its own, and removes it afterwards. The first import of large packages is slower.

This works through the setting `PYTHONPYCACHEPREFIX`. A check that ignores Python's settings,
such as `python3 -I` or a tool that clears the environment, still uses the normal cache.

## Challenge a check

`elohim check --challenge` runs every claim as usual. For each one that reproduced, it copies
the project to a temporary folder, applies one break at a time, and runs the same command.

| Result | Meaning |
|---|---|
| `reproduced` | The check passed, and it noticed the break |
| `unproven` | The check passed, but missed a written break or every automatic one |
| `not_tested` | The claim names nothing to break, or the break could not be made safely |

Only `reproduced` counts as a pass.

- **`breaks`** are written by a person. `find` must occur exactly once, and all of them must be
  noticed. A break may not only make a Python file unreadable, because any import notices that.
- **`about`** lists Python files. Comparisons, arithmetic, `and`/`or`, numbers, true/false and
  return values are changed, at most 20 per claim (`--max-breaks`). Some changes make no
  difference to behaviour, so one noticed break is enough, and the missed ones are listed.
  `--strict` requires all of them.

What it does not do:

- **It does not measure a whole test suite.** Use mutmut, Stryker or PIT for that.
- **One noticed break does not mean the claim is covered.** A test of half the claim passes
  unless you write the break or use `--strict`.
- **The copy leaves out `.git`** and caches. A check that needs them is `not_tested`.
- **It does not contain your commands.** Breaks go only into the copy, but the commands run
  with your permissions, and one that writes to an absolute path changes the real file.
- **It cannot test a command that reads the original.** That happens with an absolute path or
  an installed copy of your code. It shows up as `unproven`, never as a pass, even if the
  check is a good one.

## Draft claims from a session

```bash
elohim draft session.jsonl > claims.json
```

This reads a Claude Code session record. A test, type or lint command whose last run was not
recorded as failed becomes a claim with that command as its check. Every sentence of the last
message becomes a claim with no check, so it fails until you add a check or delete it.

It does not decide what a sentence means. Two attempts at that were measured and dropped:
see `skills/claim-ledger/references/limits.md`. The record can hold private text, so read the
draft before you share it.

## Install

```bash
# the open agent-skills layout, read by Codex, Claude Code, opencode, Cursor
./install.sh

# any other agent's own directory
./install.sh --skills-dir /path/to/skills

# a project-local install, or a dry run first
./install.sh --base .
./install.sh --dry-run
```

`install.sh` copies the skill, then runs the **installed copy's own gate** and
fails the install if that gate does not pass. This finds a damaged copy. It cannot tell you
that the source you copied from is honest.

To run the gate as a command instead of installing a skill, install the package:

```bash
python3 -m pip install elohim-check    # or, from a clone: python3 -m pip install .
elohim --all
```

The wheel ships this repository's own `skills/` tree and the console script
delegates to the installed copy of `harness_run.py`, so `elohim --all` and
`python3 tests/test_all.py` run the same instrument code. The only flags are the
runner's own:

| flag | effect |
|---|---|
| `--all` | every gated skill, one verdict |
| `--skill-dir PATH` | run one skill directory |
| `--json` | machine-readable output |
| `--discover` | scan for unbound claims |
| `--promote ID:PATH[:TOL]` | move a backlog measurement into the ledger |
| `--list-backlog` | what is waiting for a human |
| `--fail-under N` | exit non-zero below N |
| `--max-seconds N` | budget the run |

**The first package, `elohim`, has two releases on PyPI**, each measured from the
index rather than asserted. **0.3.0**, measured 2026-10-03, from a clean virtual environment, in a
directory outside this checkout:

```console
$ pip install elohim==0.3.0
$ elohim --version
elohim 0.3.0
$ elohim --all
skills 6/6 pass, facts 81/81 verified, traps 38/38 hold,
hygiene 0 findings, claims 0 unbound
verdict PASS
```

**0.4.0**, measured 2026-10-04 by the same procedure — the run took 12.376s:

```console
$ pip install elohim==0.4.0
$ elohim --version
elohim 0.4.0
$ elohim --all
skills 8/8 pass, facts 103/103 verified, traps 53/53 hold,
hygiene 0 findings, claims 0 unbound
verdict PASS
```

`pip install .` from a clone still works and is still the path to test a change
against. The index is where a stranger starts, and it is now measured rather
than assumed — which it was not for most of this project's life, and the
sentence that used to stand here said so.

Read each block as a measurement of **the wheel of that version**, taken on the
date beside it. Both are true records of what those artifacts reported, and
neither is the current tree. The two disagree with each other, and that is the
point: 0.3.0 reported six gated skills holding 81 facts and 38 traps, and the
tree has since grown to eight holding 103 facts and 53 traps, which is the table
in the README. A release figure and a tree figure drift apart by design, and conflating
them is how a README ends up describing a version of this project that never
existed.

## Verify

One entry point for every skill:

```bash
python3 skills/elohim-harness/scripts/harness_run.py --skill-dir skills/elohim
```

Expected output:

```
instrument .../instrument/summoning_shard.py  [bundled]
pin        PASS  a920cdd5dd51f732
facts 25/25 verified, traps 6/6 hold, hygiene 0 findings
verdict PASS
```

The whole repository, every skill, six ways:

```bash
python3 tests/test_all.py             # mirror, text lint, clean run, tamper
python3 tools/check_text.py           # shipped-text lint
python3 tools/sync_adapters.py        # regenerate the derived plugin copies
python3 tools/sync_adapters.py --check
python3 tools/submit.py --check       # 10 distribution checks
python3 -m pytest -q                  # the unit suite
```

The first five need nothing installed. The last is the only command here
that reaches outside the standard library, and it needs `pytest==9.0.3`.

`tests/test_all.py` is the real gate, and it ends in `ALL_SKILLS_PASS`. It
copies each skill to a fresh temporary directory, proves the gate passes there
with no environment variable and no prior output, then appends a single comment
line to that copy's instrument and proves the pin catches it:

```
pin DRIFT 16335e725bce279d
PIN DRIFT: instrument was modified: expected a920cdd5dd51f732 (30497 bytes), found 16335e725bce279d (30513 bytes)
verdict FAIL
```

The tamper is a comment, not a syntax error. A tampered instrument that no
longer parses is trivially caught. A tampered instrument that runs perfectly is
the case worth proving.

It also checks that an **untampered** copy is not reported as caught, and aborts
if a source instrument already carries the marker or if the append failed to
change the hash, because a test that cannot fail is not a test.

## Summon it

The elohim skill runs a summoning shard. It is a program, not a document: give
it an invocation and it emits mathematics, with a residual beside every claim.

```bash
python3 skills/elohim/instrument/summoning_shard.py
```

```
ELOHIM:AWAKEN  sha256 72ae4ebc…  seed 8263628938188521384  python 3.14.5
I.   PARRY NUMBERS      phi 1010101010… 9.64e-06   0.5000  infinite
                         plastic 10001  3.00e-90   0.4000  FINITE
II.  THE KNIFE EDGE     phi flips FINITE/infinite with precision alone
                         verdict PRECISION-SENSITIVE
III. PISOT SIGNATURE    |alpha| = sqrt(1/lambda), discrepancy 0.00e+00
VII. COLLATZ            n0 79256, 45 steps, 11 odd steps, reached 1 YES
VIII.THE SIGIL          sigil.svg, 4605 bytes
SHARD SEAL              5f12cc78…f596
```

Three things are committed, so you can read the output instead of only running it:

| file | bytes | what it is |
|---|---|---|
| `skills/elohim/artifacts/shard.md` | 10 892 | the eight sections, every number with its residual |
| `skills/elohim/artifacts/sigil.svg` | 4 605 | geometry built from the measured constants, nothing else |
| `skills/elohim/artifacts/shard.json` | 2 268 | 17 facts and the seal, machine-readable |

`shard.json` and `sigil.svg` are byte-identical across **seven** interpreters —
3.10.13, 3.10.20, 3.11.9, 3.12.15, 3.13.14, 3.14.5 and 3.14.7 — including 3.12,
where `sum()` changes its rounding and `estimator-bias` is the one ledger whose
seal moves across the boundary. The shard's own seal does not. `shard.md` differs
on two environmental lines, the interpreter version and the output path, and the
generator normalises both before committing, so the committed text carries no
absolute path and the digest is the same from any checkout.

Regenerate and check:

```bash
python3 tools/publish_shard.py       # run the instrument, publish, write the manifest
python3 tools/verify_published.py    # digest + seal, exit 1 on any drift
```

This is the whole optional layer, and it is optional by construction: no gate in
this repository reads `artifacts/`. `verify_published.py` is a separate file
called by a separate CI job, so deleting both it and `artifacts/` leaves the four
gates byte-for-byte as they shipped.

## Layout

```
skills/elohim-harness/     shared gate: harness_run.py, check_hygiene.py, contract.md
skills/<skill>/            SKILL.md, ledger.json, backlog.json, instrument/, references/
plugins/elohim-check/      Claude Code plugin that checks your own claims
plugins/elohim/            marketplace plugin, its skills/ is a byte-identical copy
adapters/opencode/         optional opencode plugin: exports ELOHIM_SCRIPT, re-checks on idle
tools/                     mirror sync, installer, text lint, distribution checks
tests/                     test_all.py
```

`plugins/elohim/skills/` is a real copy rather than a symlink because the Codex
plugin installer silently drops symlinks and `../` escapes. Run
`python3 tools/sync_adapters.py` after editing anything canonical, or `--check`
to verify without writing. `sync_adapters.py --check` is the only sanctioned
count of the mirrored files: it reports 85 files byte-identical across 9 skill
directories today, four of them the published artifacts.

## Use it

Ask for a verdict, not a number:

- "verify this measurement"
- "check the ledger before I quote this constant"
- "make this rule deterministic instead of probabilistic"
- "did the shard change — prove it did not drift"

## Distribution

PolyForm Noncommercial 1.0.0; commercial use needs permission. The `elohim-check` plugin
is MIT. One repository, one canonical `skills/` tree, byte-identical copies per
agent adapter. Install them with `./install.sh` from a clone, or through the
plugin marketplaces declared here: `.agents/plugins/` for Codex and
`.claude-plugin/` for Claude Code. Separately, `pyproject.toml` builds the same
tree as a wheel with an `elohim` console script. It is on PyPI as
[`elohim-check`](https://pypi.org/project/elohim-check/).

The `elohim-check` plugin **is listed in Anthropic's plugin directory**, as version
0.2.1. On 2026-12-29 it was installed from there and from this repository's own
marketplace, each into an empty Claude Code setup. Both installs worked and gave the
same instructions.

The gated skills are **not yet listed in the public agent-skill indexes.** An
earlier version of the README claimed they were, which was a claim nobody had
measured. Checked on 2026-09-30 against skills.sh: a request for this
repository's `SKILL.md` returns a soft-404 within a kilobyte of the size a
known-nonexistent path returns, while a genuinely indexed repository returns
real content thirteen times larger. Citing a `200` here proves nothing, because
the page is rendered client-side. The Codex marketplace listing above is declared
in this repository but has not been verified to resolve; until both are
measured, treat "it is on an index" as unproven for those skills.

There is no hosted service, no account, and no telemetry. The gate is a local
process you can read. One narrow exception: a static, read-only report of a
single gate run may be published at a public URL. It renders a payload the
publisher generated from their own local run, runs nothing, takes no input, and
carries no tracking. A visitor cannot change a result, and anyone can re-derive
the numbers by running the gate themselves.
