---
name: check-claims
description: Checks claims about finished work by running a command for each one after the user approves. Use when the user asks to verify, prove or double-check that work is really done, such as "did the tests really pass", "prove it works" or "check what you just told me", or asks to check an elohim claims file. Not for reviewing code quality, checking facts on the web or ordinary test runs.
---

# Check claims

Tie each claim to a command that would fail if the claim were false. Show the
commands, wait for a yes, run them, and report what held.

## 1. Write the claims down

Skip this step if the user already has a claims file. Otherwise write a JSON file in a
temporary folder, not in the user's project:

```json
{
  "schema": "elohim.claim_ledger.claims/1",
  "author": "claude",
  "claims": [
    {
      "id": "tests-pass",
      "text": "the unit tests in tests/ pass",
      "check": {
        "argv": ["python3", "-m", "pytest", "-q", "tests"],
        "expect_exit": 0,
        "asserts": "tests"
      }
    }
  ]
}
```

- `text`: one claim, in the words it was made in. Do not soften it.
- `argv`: the command, one list item per argument. It runs in the current folder.
- `expect_exit`: the exit code that means the claim is true.
- `asserts`: a short piece of text that must appear in the command, naming what the
  claim is about.

Choose good checks:

- Pick a command that would fail if the claim were false.
- Prefer commands that only read or test. Do not deploy, publish, delete or send.
- Do not wrap commands in `sh -c` or `bash -c`. That hides what they do.
- If no command can test a claim, leave out `check`. It is then reported as unverified,
  which is the honest result.

## 2. Show the commands

Run this from the project folder. It runs none of the checks and exits with 3:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check_claims.py" /path/to/claims.json
```

Show the user every claim and its command in your reply, and ask whether to run them.
Then stop and wait. Being asked to check something is not approval of commands the user
has not seen.

## 3. Run them after a yes

Use the checksum printed in step 2:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check_claims.py" /path/to/claims.json --approved SHA256
```

If the file changes for any reason, go back to step 2 and ask again.

## 4. Report

| Exit | Meaning |
|---|---|
| 0 | Every claim held |
| 1 | At least one claim did not hold |
| 2 | The file could not be used, or the tool failed. Not a pass |
| 3 | Not approved. Nothing ran |

- Give the result of every claim, failures first.
- Never weaken a check or reword a claim to get a pass. Fix the work or withdraw the
  claim, and say which you did.
- If you wrote the claims yourself, say that a pass is not an independent review.
- A pass means the commands agreed with the claims, not that the work is good.
