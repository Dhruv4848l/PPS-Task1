# Paste this into your coding agent first

1. Open your coding agent inside this task's folder.
2. Copy all the text in the box below.
3. Paste it as your first message to the agent.

- If git is not installed on your laptop, tell us before you start.
- If your agent cannot run commands, run the git commands yourself.
- If the agent asks for permission to run git, allow it.
- If you start a new chat, or the agent stops logging, paste the box again.
- Never paste an API key into the chat. Put it in `.env` yourself.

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
