---
name: check-claims
description: Checks claims about finished work by running a command for each one after the user approves. Use when the user asks to verify, prove or double-check that work is really done, such as "did the tests really pass", "prove it works" or "check what you just told me". Not for reviewing code quality, checking facts on the web or ordinary test runs.
---

# Check claims

Tie each claim to a command that would fail if the claim were false. Show the
commands, wait for a yes, run them, and report what held.

## 1. Write the claims down

Take each claim in the words it was made in. Do not soften it. For each one, choose:

- **Command:** what will be run, from the project folder.
- **Expected exit code:** the code that means the claim is true, usually 0.

Choose good checks:

- Pick a command that would fail if the claim were false.
- The command must look at the thing the claim is about. A passing test in another
  folder proves nothing here.
- A command that succeeds whatever the project contains, such as `true` or `echo`, is
  not a check.
- Prefer commands that only read or test. Do not deploy, publish, delete or send.
- Keep each command plain and complete. Do not hide it inside another shell, and do not
  add anything that covers up a failure, such as `|| true` or a pipe that loses the
  exit code.
- If no command can test a claim, say so and mark it **unverified**. Do not invent one.

## 2. Show the commands and wait

Show every claim, its command and its expected exit code in one numbered table. Say
which folder the commands will run in, and point out any that can change files or use
the network. Ask whether to run them, then stop.

Being asked to check something is not approval of commands the user has not seen. Reading
files to choose a good check is fine. Running the checks early is not.

## 3. Run exactly what was approved

After a clear yes, run each command once, separately, exactly as shown. Note its real
exit code. If a command has to change for any reason, go back to step 2 and ask again.

## 4. Report every claim

| Result | When |
|---|---|
| **Held** | The command ran and gave the expected exit code |
| **False** | The command ran and gave a different exit code |
| **Could not run** | The program is missing, or the command was stopped or timed out |
| **Unverified** | No command could test it |

Only **Held** counts as a pass. List the others first, with the exit code and the line of
output that explains it. Then give the total, such as "2 of 3 claims held".

- Never weaken a check or reword a claim to get a pass. Fix the work or withdraw the
  claim, and say which you did.
- If a test command ran no tests, the claim did not hold, whatever the exit code.
- If you wrote the claims yourself, say that a pass is not an independent review.
- A pass means the commands agreed with the claims, not that the work is good.
