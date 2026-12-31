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
[The guide](https://github.com/Quattro-Commas/elohim/blob/main/docs/GUIDE.md#challenge-a-check) has the rules and the limits. This is not in a
published release yet.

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

> A number is a finding only after its residual was measured.

The repository also holds a stricter gate, for numbers. Eight instruments measure hard
mathematics and what an agent claimed about it, pin every result, and refuse to pass if
anything moved, including the instrument itself.

![A full run of the gate, ending in a pass](https://raw.githubusercontent.com/Quattro-Commas/elohim/main/docs/demo.svg)

It exists because of six specific failures. Each one produced a result that was internally
consistent, readable and wrong, and none of them announced itself. Each is now a check that
runs on every invocation.

<details>
<summary>The six failures</summary>

1. **A Pisot decay rate fitted with a regression that biased it by more than half
   the signal.** A log-linear fit over the first 40 terms returned 0.7470861
   where deflation gives 0.7373527, a bias of 9.73e-03 that is 1.26 of the fit's
   own slope standard errors. The cause is structural: the n=1 and n=3 terms are
   not Pisot errors at all, and they account for 63 percent of it.
   `estimator-bias`
2. **A superellipse perimeter of `2.828` instead of `2*pi`,** from one off-by-one
   in an exponent. `elohim`
3. **A claimed conserved quantity in a Collatz trace.** Over 45 steps the
   per-step multiplier ranged from 3.000067290 to 3.200000000, leaving a residual
   of 4.67e-06. The product does telescope to exactly `1/n0`, and that is a
   tautology rather than a conservation law, so it is filed as a non-invariant
   and nobody re-derives it. `invariant-hunter`
4. **A precision budget treated as sufficient.** The rule gives 109 working
   digits at n≤200, but the bound breaks at every probed precision below a
   crossover at 83, leaving 26 digits of margin. `precision-budget`
5. **Pisot's bound of 2 quoted as attained.** It is a supremum that is never
   attained. Tribonacci reaches 1.999974821665813 at n=192 and plastic
   1.9999995588370636 at n=183, and raising the ceiling to n≤3200 shrinks
   tribonacci's deficit 4933× to 5.10e-09 rather than closing it.
   `tolerance-prover`
6. **A "holding set" assumed to be an interval.** On the plastic residual route
   precision 38 breaks, 39 holds, 40 breaks, and 41 holds again.
   `tolerance-prover`

</details>

<details>
<summary>The eight gated skills, and what they pin</summary>

| skill | measures | facts | traps | instrument |
|---|---|---|---|---|
| `elohim` | Pisot decay, superellipse perimeters, Parry numbers, log saturation, and the recorded non-invariants | 25 | 6 | 30497 B, `a920cdd5…` |
| `invariant-hunter` | Collatz traces and seed valuations, as refutations | 3 | 5 | 11853 B, `10a206f3…` |
| `precision-budget` | the working-digit budget, its crossover, and its starved maximum | 9 | 6 | 23807 B, `2baf65bb…` |
| `estimator-bias` | fitting a Pisot decay rate, and the bias that survives | 15 | 7 | 28213 B, `dddfdebd…` |
| `tolerance-prover` | how tight Pisot's bound of 2 really is, and route dependence | 23 | 7 | 33152 B, `2182c01c…` |
| `reproducibility` | which interpreter classes reproduce each sibling's shard, and the one that splits | 6 | 7 | 14557 B, `42320e9f…` |
| `pay-signal` | stated preference against revealed preference, and which needs have no verified demand | 9 | 5 | 23785 B, `22b464ff…` |
| `claim-ledger` | what an agent asserted, bound to a check that can be run and can fail | 13 | 10 | 21451 B, `6271dcfa…` |

103 pinned facts, 53 independent trap re-derivations, 8 instrument pins. Every one of
those three totals is checked against the tree on every run and the table is bound to
them by `claim_binding.py`, which fails the build if any cell stops matching what the
tree actually holds. The *cell* figures come from each skill's own committed ledger, so
they are pinned values rather than a second copy typed in here. Full derivations with
residuals live in each skill's `references/`.

One figure in this file is not a gate result and is labelled as such rather than
counted with the rest: `claim-ledger`'s recall measurement, read by hand out of one
real agent session — claims adjudicated 14,
of which contradicted 0,
and asserted-but-never-measured 2. It is a bound on one agent's one afternoon and it
does not establish a rate for agents in general — `docs/ROADMAP.md` and
`skills/claim-ledger/references/limits.md` carry it with the caveats attached, including
the part that matters most: with the replay gate neutered to echo its own labels, the
figure comes out identical, so the number does not prove the gate works.

**The claims file is agent-authored, and that is the honest limit of the whole skill.**
`claim-ledger` reads a claims file; it does not parse a conversation. Who writes that
file, and whether the run being judged wrote it, decides how much the gate is worth,
and for the shipped corpus the answer is: the author. Two automatic ways around that
were built against real transcripts and both were rejected on measurement. A
failure-keyword classifier called 15 of 19 real failures undisclosed at roughly a 79%
false-positive rate — the agent had diagnosed the failure without ever using the word.
A metric-noun binding reported 120 contradicted claims whose sampled rows were all
spurious, matching "Push 25" to a `git log` line that merely contained the word
*commit*. So the gate is strict about assertions and blind to the prose around them,
and the recall figure above is a hand-adjudicated measurement rather than something
any tool derived.

`skills/elohim-harness/` is the shared gate all eight run through. It has no
instrument and no ledger of its own, so it is not one of the eight.

</details>

## Documentation

| Read | For |
|---|---|
| [Guide](https://github.com/Quattro-Commas/elohim/blob/main/docs/GUIDE.md) | Installing the skills, every flag, verifying a clone, the layout |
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
