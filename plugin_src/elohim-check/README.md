# elohim-check

Claude says "the tests pass" or "the bug is fixed". This plugin has Claude tie each of
those claims to a command that can prove it wrong, run the commands after you approve
them, and tell you which claims held.

## Install it

In Claude Code:

```
/plugin install elohim-check --marketplace Quattro-Commas/elohim
```

## Use it

Ask in your own words, or type `/elohim-check:check-claims`:

- "Check that what you just told me is true."
- "Prove that the tests pass and the build works."
- "Did you really fix that bug? Show me."

Claude lists each claim with its command and waits. After you say yes, it runs them in
your project folder, shows each exit code, and reports every claim as held, false, could
not run or unverified.
Only "held" counts as a pass.

## What it contains

Instructions for Claude, and nothing else. There are no scripts, nothing is installed
and there is nothing to set up.

## What it runs and sends

- The plugin collects nothing, stores nothing and sends nothing.
- The commands you approve run on your computer with your own permissions. They can
  change files or use the network, so read them first.
- Claude is told never to run the checks without your yes. That is an instruction, not a
  security barrier. Claude Code's own permission settings still apply, and they are what
  enforces limits.

## What a pass means

It means the commands agreed with the claims. It does not mean the work is good, or that
the claims cover everything. When Claude wrote both the work and the claims, a pass is
not an independent review.

Claude reads the results itself, so it can make mistakes. For a checker that decides from
the exit codes without an AI, see
[elohim-check on PyPI](https://pypi.org/project/elohim-check/).

## If something goes wrong

- **A check could not run:** the program it needs is probably missing. Ask Claude for a
  check that uses what your project already has.
- **The check looks too easy:** tell Claude what would have to break for it to fail, and
  ask for a stronger one.
- **Claude did not use the plugin:** type `/elohim-check:check-claims`.

Report problems at https://github.com/Quattro-Commas/elohim/issues. MIT licence.
