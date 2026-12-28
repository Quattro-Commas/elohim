# elohim-check

Claude says "the tests pass" or "the bug is fixed". This plugin ties each of those
claims to a command that can prove it wrong, runs the commands after you approve
them, and tells you which claims held.

## Install it

In Claude Code:

```
/plugin install elohim-check --marketplace Quattro-Commas/elohim
```

## Use it

Ask Claude in your own words, or type `/elohim-check:check-claims`:

- "Check that what you just told me is true."
- "Prove that the tests pass and the build works."
- "Check the claims in claims.json."

Claude writes the claims down, shows you every command, and waits. After you say yes,
it runs them in your project folder and reports each result:

```
FAIL  the unit tests pass
      contradicted: the check ran and disagreed
ok    the changelog mentions version 2.1
```

A claim also fails if it has no check, if its command proves nothing (such as `true`
or `echo`), if the command never mentions what the claim is about, or if it cannot run.

## What you need

Python 3.10 or newer, available as `python3`. Nothing else is installed.

## What it runs and sends

- The plugin itself makes no network requests, collects nothing and keeps no copy of
  your claims.
- The commands you approve run on your computer with your own permissions. They can
  change files or use the network, so read them first. Each may take up to 120 seconds.
- Claude is told never to run the commands without your yes, and the script refuses a
  file that changed after you saw it. This is a safeguard against mistakes, not a
  security barrier. Do not approve a claims file you do not trust.

## What a pass means

It means the commands agreed with the claims. It does not mean the work is good, or
that the claims cover everything. When Claude wrote both the work and the claims, a
pass is not an independent review.

## If something goes wrong

| Exit code | Meaning |
|---|---|
| 0 | Every claim held |
| 1 | At least one claim did not hold |
| 2 | The claims file could not be used, or the tool failed |
| 3 | Not approved, so nothing ran |

- **`python3` is not found:** install Python 3.10 or newer.
- **"the file changed":** look at the commands again, then approve the new version.
- **"could not run":** the program in the check is missing, or took over 120 seconds.

Report problems at https://github.com/Quattro-Commas/elohim/issues. MIT licence.
