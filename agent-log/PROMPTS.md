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
