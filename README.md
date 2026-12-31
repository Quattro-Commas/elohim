<p align="center">
  <img src="https://raw.githubusercontent.com/Quattro-Commas/elohim/main/docs/banner.svg" width="100%" alt="Elohim checks what your AI agent says it did. Three claims are shown with their exit codes: one held, two were false.">
</p>

<p align="center">
  <a href="https://github.com/Quattro-Commas/elohim/actions/workflows/ci.yml"><img src="https://github.com/Quattro-Commas/elohim/actions/workflows/ci.yml/badge.svg" alt="Core CI status"></a>
  <a href="https://pypi.org/project/elohim-check/"><img src="https://img.shields.io/pypi/v/elohim-check" alt="Latest version on PyPI"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10+-blue.svg" alt="Python 3.10 or newer"></a>
  <a href="https://github.com/Quattro-Commas/elohim/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-PolyForm%20Noncommercial-blue.svg" alt="PolyForm Noncommercial license"></a>
</p>

# Elohim

AI agents sometimes say work is finished when it isn't. Elohim ties each claim to a
command that could prove it wrong, runs it, and shows you which claims held.

It is free for noncommercial use, its source is public, and it runs on your own computer.
Commercial use needs [permission](#license).

## Start here

| You want to | Use | Set up |
|---|---|---|
| Check what Claude just told you | The Claude Code plugin | `/plugin install elohim-check@anthropic-plugin-directory` |
| Check claims in a script or CI, without an AI | The command line tool | `python3 -m pip install elohim-check` |
| Pin numerical results so they cannot drift | The gate and its eight skills | [The guide](https://github.com/Quattro-Commas/elohim/blob/main/docs/GUIDE.md) |

## Does it work?

Tests that pass prove little if they would have passed anyway. The repository has a small
benchmark for that: fifteen claims with known answers, many of them backed by a check that
looks fine and proves nothing.

| | Right | Wrongly accepted | Wrongly rejected |
|---|---|---|---|
| `check` | 7 of 15 | 8 | 0 |
| `check --challenge` | 13 of 15 | 1 | 1 |

`--challenge` breaks the code on purpose and sees whether the check notices
([how](#could-the-check-have-failed)). Reproduce the table from a clone with
`python3 benchmark/run.py`. I wrote the cases myself and they are small, so they show that
the mechanism works, not how often it matters. The
[benchmark page](https://github.com/Quattro-Commas/elohim/blob/main/benchmark/README.md) explains both misses.

## Inside the project

- **The checker is checked.** CI runs on Python 3.10, 3.12 and 3.14, and a test fails if the
  table above stops matching what the benchmark measures.
- **No runtime dependencies.** The package uses only Python's standard library.
- **Failures are written down.** The [case study](https://github.com/Quattro-Commas/elohim/blob/main/docs/CASE-STUDY.md)
  covers six confident, wrong results that led to this project, and what it still cannot do.

## Use it inside Claude Code

Install the plugin, then ask in your own words:

- "Check that what you just told me is true."
- "Prove that the tests pass and the build works."

Claude lists each claim with its command and waits. Nothing runs until you say yes.

In this example, a small sample project was made with two faults in it, and Claude was
given a report saying the work was finished. After approval, it answered (shortened):

> **1 of 3 claims held, so the work isn't finished as reported.**
>
> | Claim | Result | Exit code | Evidence |
> |---|---|---|---|
> | "All unit tests pass." | **False** | 1 (expected 0) | `AssertionError: 190 != 180`; 1 of 3 tests failed |
> | "No TODO comments are left in cart.py." | **False** | 0 (expected 1) | `7:    # TODO: handle prices with a comma, such as "1,50"` |
> | "The README says version 1.1.0." | **Held** | 0 (expected 0) | `3:Version 1.1.0` |

The plugin holds instructions and no code, so Claude reads the results itself. To install
it from this repository instead of Anthropic's directory:

```
/plugin install elohim-check --marketplace Quattro-Commas/elohim
```

## Use it on the command line

`elohim check` decides from the exit codes, without an AI. Run it from your project folder:

```bash
elohim check --example > claims.json   # a file to start from
elohim check --show claims.json        # read the commands, run nothing
elohim check claims.json               # run them: exit 0 only if every claim held
```

```
FAIL  the unit tests pass
      contradicted: the check ran and disagreed
```

A claim without a check fails, and so does a check that looks at nothing, such as `true`
or `echo`.

> [!WARNING]
> `elohim check` runs the commands in the file with your permissions. Read a file you did
> not write with `--show` first.

Install `elohim-check`, not [`elohim`](https://pypi.org/project/elohim/). The older package
stopped at 0.4.0 and has no `check` command. Both install the same `elohim` command, so
install only one of them.

### Could the check have failed?

A check can pass because the claim is true, or because it would have passed anyway. Say what
the claim is about, and `--challenge` breaks that in a temporary copy and runs the check again:

```json
"check": {
  "argv": ["python3", "-m", "pytest", "-q", "tests/test_cart.py"],
  "expect_exit": 0,
  "about": ["cart.py"]
}
```

```
$ elohim check --challenge claims.json
FAIL  the discount is tested
      unproven: the check passes, but it missed a break it should have noticed
      noticed 0 of 5 breaks
```

`about` breaks Python files automatically. For anything else, write the break yourself:
`"breaks": [{"file": "app.conf", "find": "timeout = 30", "replace": "timeout = 31"}]`.
[The guide](https://github.com/Quattro-Commas/elohim/blob/main/docs/GUIDE.md#challenge-a-check) has the rules and the limits.

### Run it in CI

```yaml
permissions:
  contents: read
steps:
  - uses: actions/checkout@v7
  - uses: Quattro-Commas/elohim/actions/check@COMMIT_SHA
    with:
      claims: claims.json
```

Replace `COMMIT_SHA` with a full commit ID of this repository. The step runs the commands in
the claims file, so use it with `pull_request`, never with `pull_request_target`.

## What a pass means

A pass means the commands agreed with the claims. It does not mean the work is good, or
that the claims cover everything. When the same agent wrote the work and the claims, a
pass is not an independent review.

## The numerical gate

The repository also holds a stricter gate, for numbers. It exists because of six specific
failures: results that were consistent, readable and wrong. Each is now a check that runs
every time. [Read about the gate and the failures](https://github.com/Quattro-Commas/elohim/blob/main/docs/NUMERICAL-GATE.md).

## Documentation

| Read | For |
|---|---|
| [Guide](https://github.com/Quattro-Commas/elohim/blob/main/docs/GUIDE.md) | Installing the skills, every flag, verifying a clone, the layout |
| [Numerical gate](https://github.com/Quattro-Commas/elohim/blob/main/docs/NUMERICAL-GATE.md) | The eight skills, their pinned results and the six failures |
| [Case study](https://github.com/Quattro-Commas/elohim/blob/main/docs/CASE-STUDY.md) | The argument, the evidence and the limits |
| [Roadmap](https://github.com/Quattro-Commas/elohim/blob/main/docs/ROADMAP.md) | What is next, and what was declined and why |
| [Changelog](https://github.com/Quattro-Commas/elohim/blob/main/CHANGELOG.md) | What changed in each release |
| [Contributing](https://github.com/Quattro-Commas/elohim/blob/main/CONTRIBUTING.md) | Adding a fact or a check, and the gates to run first |

## Security and privacy

No account, no telemetry and no runtime dependencies. The project collects nothing. See the
[privacy notice](https://github.com/Quattro-Commas/elohim/blob/main/PRIVACY.md) for the details, and the
[security policy](https://github.com/Quattro-Commas/elohim/blob/main/SECURITY.md) to report a vulnerability privately.

## Help and support

Ask in [Discussions](https://github.com/Quattro-Commas/elohim/discussions) or
[open an issue](https://github.com/Quattro-Commas/elohim/issues/new/choose).
[Support](https://github.com/Quattro-Commas/elohim/blob/main/SUPPORT.md) says which one to pick, and covers paid help. To reach the maintainer privately, use
[LinkedIn](https://www.linkedin.com/in/kiliaan-vanvoorden-a6a708352/).

AI wrote much of the code in this repository. Kiliaan Vanvoorden brings the ideas, the
failures that started it and the testing, and he checks the checker.

## License

[PolyForm Noncommercial 1.0.0](https://github.com/Quattro-Commas/elohim/blob/main/LICENSE). You may use, change and share
Elohim for any noncommercial purpose. The license also allows use by charities, schools,
public research organisations and government institutions.

**For commercial use, contact me first** on [LinkedIn](https://www.linkedin.com/in/kiliaan-vanvoorden-a6a708352/).

Two things stay under the MIT license: the `elohim-check` plugin for Claude Code, which has
[its own license file](https://github.com/Quattro-Commas/elohim/blob/main/plugins/elohim-check/LICENSE), and every
version published before this change, including 0.5.0 on PyPI.
