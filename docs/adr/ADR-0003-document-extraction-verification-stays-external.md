# ADR-0003: Document-extraction verification stays outside the numerical gate

- **Status:** proposed
- **Date:** 2026-12-20
- **Deciders:** BoozeLee
- **Binds:** anyone proposing to add Opas/document-extraction code, templates or
  the research brief to this repository

## Context

ELOHIM is a gate for numerical claims: eight skills, each owning an instrument,
a checksum-pinned ledger, a backlog, traps re-derived independently, and a
proven negative control. It is standard-library only and runs on Python 3.10.

On 2026-12-20 a separate ground-truth-by-construction harness was built for
Opas (`getopas.app`), a Finnish official-letter extraction product. The harness
generates seeded KELA/Verohallinto/Migri decisions, renders SFS 2487-style
letters, and verifies extractor output against the generator with a
deterministic, no-LLM verifier plus an adapter for Opas's own
`DecodeResponse.structuredData` contract. It has 205 passing tests and is
published at `BoozeLee/opas-test-harness`.

The two projects share a thesis -- a claim is not a finding until it is bound to
a check that can fail -- and not a runtime. The harness declares
`requires-python = ">=3.11"` and depends on `pydantic>=2.5` and `jinja2>=3.1`.
This repository declares `>=3.10` and no runtime dependencies. This ADR decides
where the harness belongs.

## Decision

It belongs outside this repository.

1. The Opas harness does not become a skill, an instrument, or an in-repo tool
   here. It is related work, published separately.
2. The research brief is linked, not committed. It is prose with unpinned
   figures; committing it would put unbound numbers into the tree whose thesis
   is that numbers are bound.
3. Code reuse, if it happens, is a separate consumer of the published
   `elohim-gate`, not a new dependency of this package.
4. Reconsidering this requires a stdlib-only implementation of the verifier with
   a committed negative-control fixture. That would be a new proposal, measured
   on its own merits, not a revival of this one.

## Verification

The in-repo side of the measurement is checkable:

```bash
grep -n 'requires-python' pyproject.toml   # requires-python = ">=3.10"
grep -n '^dependencies' pyproject.toml     # no match: no runtime dependencies
python3 tests/test_all.py                 # ALL_SKILLS_PASS
```

The harness's own declaration lives in its repository, not this one, so this ADR
does not assert it from inside the gate; the ROADMAP entry records it with the
date it was read (2026-12-20). A dependency/floor mismatch is the kind of claim
that can go stale: if the harness drops pydantic and jinja2 and lowers its floor,
the entry is wrong and must be re-measured, not inherited.

## Consequences

- The pinned counts in `README.md` and `docs/ROADMAP.md` do not move.
- ELOHIM keeps one runtime contract: stdlib-only, Python 3.10+.
- The Opas harness keeps its own dependencies and release cadence.
- The brief stays reachable at
  `https://boozelee.github.io/opas-test-harness/` without being part of this
  tree.
- If a real interface need appears -- for example, the harness wants a callable
  primitive from `elohim-gate` -- that is a change in the consumer, or a
  separately measured change here with its own ADR.
