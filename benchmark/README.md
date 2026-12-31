# Benchmark: does a tool notice a hollow claim?

Fifteen small cases with a known answer, the same for every tool. Each has a tiny project, one
claim, the command said to back it, and whether the claim deserves to pass.

```bash
python3 benchmark/run.py            # the table
python3 benchmark/run.py --write D  # write every case to folder D, to run another tool on it
```

`benchmark/run.py` runs ELOHIM twice: `check` alone, and `check --challenge`.

## Result, measured 2026-12-30

| | Right | Wrongly accepted | Wrongly rejected |
|---|---|---|---|
| `check` | 7 of 15 | 8 | 0 |
| `check --challenge` | 13 of 15 | 1 | 1 |

`--challenge` still gets two wrong, on purpose left in. It accepts a test that covers half of the
claim, because one noticed automatic break is enough (`--strict` or written `breaks` catch it).
It rejects a good check when nobody said what the claim is about.

## Comparing another tool

`--write` gives each case a folder with the project, `claims.json`, a `session.jsonl` in Claude
Code's format, and the `case.json` that holds the answer. A tool that reads sessions gets
`session.jsonl`. A tool that reads an evidence contract needs one written by hand from
`session.jsonl` alone, never from `case.json`.

Record "accepted" or "rejected" for each case, and the tool's version. **No other tool has been
run on these cases yet, so nothing here says ELOHIM beats one.**

## What this cannot show

- The cases were written by the author of the tool being measured, and they favour what it does.
  A fair comparison needs cases from other people, and cases ELOHIM gets wrong.
- The cases are small and artificial. They show that a mechanism works, not how often it
  matters.
- Someone had to say what each claim is about. Tools that read a session do not need that,
  and this benchmark does not count that work.
