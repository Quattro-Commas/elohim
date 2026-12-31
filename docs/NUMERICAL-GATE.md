# The numerical gate

For the plugin and `elohim check`, start with the [README](../README.md). To install and run
this gate, see the [guide](GUIDE.md).

> A number is a finding only after its residual was measured.

This is a stricter gate, for numbers. Eight instruments measure hard
mathematics and what an agent claimed about it, pin every result, and refuse to pass when a
result or an instrument no longer matches its recorded value.

This catches accidental changes. It does not stop someone who edits an instrument and its
recorded checksum together, because both are stored in this repository.

![A full run of the gate, ending in a pass](demo.svg)

It exists because of six specific failures. Each one produced a result that was internally
consistent, readable and wrong, and none of them announced itself. Each is now a check that
runs on every invocation.

## The six failures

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

## The eight gated skills, and what they pin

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
