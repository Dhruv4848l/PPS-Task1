# Prompt log

Every message the user sends to the coding agent (Claude Code, Opus 5.5), copied word for word.
The agent adds entries; earlier entries are never changed. Times come from the `date` command (IST).

Note: Prompts 1 and 2 were sent before this log existed, so their times were not captured.
The logging rules come from `AGENT-SETUP-PROMPT.md` (committed in this repo). The user asked the agent
to run that setup ("start it", Prompt 3) instead of pasting the setup text as a message.

---

## Prompt 1 (2026-11-27, time not captured)

```text
hi
```

- Greeted back and asked what to work on. No files changed, no commands run.

---

## Prompt 2 (2026-11-27, time not captured)

```text
start working over  this task
```

- Read HANDOUT.md, AGENT-SETUP-PROMPT.md and ../TASK1-START.md, listed the folder (`ls`, `cat`). No files changed.
- Asked how to start; the user picked "I'll paste it myself (Recommended)" for the setup prompt.

---

## Prompt 3 (2026-11-27 16:20)

```text
start it
```

- Ran the setup from AGENT-SETUP-PROMPT.md: `git init`, made `.gitignore` (.env, .venv/, node_modules/, __pycache__/), made this log.
- Git user name/email were already set globally, so no repo-local config was added. Checked `git check-ignore .env` prints `.env`.
- Committed all files as "Setup" (`git commit -F .git/COMMIT_DRAFT.txt`).
- Correction: the user first chose to paste the setup prompt themselves, then changed it to "start it" (agent runs the setup).

---

## Prompt 4 (2026-11-27 16:24)

```text
Before we start the task, set up this folder. Do these steps now:

1. If this folder has no .git folder of its own, run `git init` here, even if a parent folder is a git repository.
2. If git has no user name or email, set them for this repository only (`git config user.name` and `git config user.email`).
3. Make a `.gitignore` file that ignores `.env`, `.venv/`, `node_modules/` and `__pycache__/`.
4. Make the folder `agent-log/` and the file `agent-log/PROMPTS.md`. If the file is already there, keep it and continue its numbering.
5. Add this whole message to `agent-log/PROMPTS.md` as the next "Prompt N", with the date and time.
6. Commit all files. Use the commit message format below, with the title "Setup".

From now on, follow these rules.

LOG EVERY MESSAGE
- When I send you a message, first add it to `agent-log/PROMPTS.md` as the next "Prompt N", with the date and time. Copy it word for word. Do not shorten or reword it.
- Get the date and time by running the `date` command. Do not guess it.
- If my message has an API key, password or token in it, write [SECRET REMOVED] in its place, in the log and in commit messages.
- If you are in a plan or read-only mode and cannot write files, log the message as soon as you can write again.
- Under each prompt, add 1 to 3 lines: what you did, the files you changed, and the commands you ran.
- If I reject, undo or correct your work, write that down in one line.
- Never change or delete earlier entries in `agent-log/PROMPTS.md`.

COMMIT WHEN A PIECE OF WORK IS DONE
- Do not commit after every message. Commit when one piece of work is finished and runs (for example, one step of the plan), or when I tell you to commit.
- Use this commit message format:

    <one line: what this commit adds or changes>

    Prompts for this commit:
    - Prompt 4 (10:42): <my message, word for word>
    - Prompt 5 (10:47): <my message, word for word>

    Corrections: <what I rejected, undid or corrected, or "none">
    Commands run: <the main commands, for example the tests>

- List every prompt since the last commit, in order. If a prompt is longer than 15 lines, write its first 15 lines and then "(full text: agent-log/PROMPTS.md, Prompt N)".
- Write the commit message to the file `.git/COMMIT_DRAFT.txt` and commit with `git commit -F .git/COMMIT_DRAFT.txt`. Git never tracks files inside `.git/`.

KEYS
- Never put API keys or passwords in a file that git tracks. Read them from an environment variable or from `.env`.

When the setup is done, reply "Setup done" and wait for my next message.
```

- Steps 1-4 were already done in Prompt 3 (commit 3f90bc4); checked them again: .git, .gitignore, git user, `git check-ignore .env`. Nothing redone.
- Added this message to agent-log/PROMPTS.md as Prompt 4 (step 5), committed as "Setup" (step 6). Commands: `date`, `git status`, `git commit -F .git/COMMIT_DRAFT.txt`.

---

## Prompt 5 (2026-11-27 16:54)

```text
AGENT-SETUP-PROMPT.md was overwritten by mistake before the Setup commit. Restore it exactly from the original pack at C:\Dhruv Maji\PPS Anantams\round2-afternoon\task1-call-handoff\AGENT-SETUP-PROMPT.md, check it is byte-identical with fc /b or git diff, and commit it.
```

- Found AGENT-SETUP-PROMPT.md was 2596 bytes (box text only, LF ending at the end missing); the original pack file is 3145 bytes with a 13-line header and the ```text fence. Copied the original over it with `cp`.
- Checked: `fc.exe /b` "no differences encountered", `git diff --no-index` empty, same sha256 (e234e4be...). `diff -rq` of the whole original pack vs this folder: no other differences.
- core.autocrlf=true (system git config) stores the file with LF inside git; `git checkout-index` on this machine gives back the exact original bytes. Committed (`git commit -F .git/COMMIT_DRAFT.txt`).
