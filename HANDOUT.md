# Task 1: Call notes to developer handoff

Kestrel Code Labs builds TradingView indicators, strategies and screeners for traders. Every new lead gets calls in this order:

1. **Call 1:** Asha, our AI voice agent. At the end of the call, Asha writes her own auto notes.
2. **Calls 2, 3, 5:** Karan, sales.
3. **Calls 4, 6:** Nikhil, the developer.

Not every lead gets all 6 calls. At the moment a person reads every call and updates a sheet by hand. Your job is to automate this.

You may use any coding agent (Claude Code, Cursor, Codex, Copilot, Antigravity) and any language. We watch how you use it.

## What we give you

You are told your batch on the day. Use only `data/batch-<your batch>/`. It has:

| File | What it is |
|---|---|
| `calls/` | One text file per call. About 28 calls for 6 leads. |
| `leads.csv` | The 6 leads. All names and numbers are fake. Do not call them. |
| `work_types.md` | Our 5 work types. |
| `price_list.md` | Our prices and payment rules. |
| `business_rules.md` | Working hours, call-back times, lead quality, status values. |
| `lead_sheet_template.csv` | The columns your lead sheet must have. |
| `handoff_template.md` | The shape of a developer handoff pack. |
| `examples/callback_examples.csv` | Worked examples of the call-back rules. |

If you need an LLM API key, ask us. We give you one for the test. Put it in .env yourself. Do not paste it into the agent chat.

Next to this handout you also get `AGENT-SETUP-PROMPT.md`. Paste it into your coding agent first. It sets up git and the prompt log.

## What to build

A pipeline that reads all the calls and writes two outputs.

### Output 1: the lead sheet

One CSV, with the columns in `lead_sheet_template.csv`. For each lead, after all its calls:

- `quality_after_call1`: Hot, Warm, Cold or Junk, rated from call 1 only (see `business_rules.md`).
- `work_type`: one of the 5 work types.
- `latest_status`: one of the status values in `business_rules.md`.
- `call_summaries`: one short line per call, with its call_id.
- `main_objection`: the client's main worry or push-back, if any.
- `next_callback`: the next call-back as `YYYY-MM-DD HH:MM`, following the business rules. Blank if none.
- `next_step_owner`: `sales`, `developer` or `none`.
- `price_agreed_inr` and `amount_paid_inr`.
- `needs_human` (`yes` or `no`) and `needs_human_reason`.

You may add columns or rows if you need them. Say why.

### Output 2: a developer handoff pack per job

One Markdown file per job, in the shape of `handoff_template.md`:

1. A one-paragraph client summary.
2. The work type.
3. The requirements: rules, timeframe, symbols, inputs, alerts, deadline, price.
4. Key lines from the calls, quoted word for word, each with its call_id.
5. Open questions: what the developer still needs to know.

A developer must be able to start work from the pack alone, without reading the calls. Make no pack for a lead that will not become a job.

## Your coding agent's record

We read how you prompted your coding agent. Set this up before you start.

1. Open `AGENT-SETUP-PROMPT.md`. Paste its text into your coding agent as your first message. The agent then sets up git and logs each of your messages in `agent-log/PROMPTS.md`. Each time a piece of work is done, it makes a commit that lists the prompts behind that work.
2. Do not edit `agent-log/` yourself.
3. At the end, save your agent's full chat into `agent-log/`. In Claude Code, use `/export`. In other agents, use their export option, or copy the whole chat into `agent-log/chat.md`.
4. Make a last commit. Hand in the whole folder, with the `.git` folder in it.

## Rules

1. Follow `business_rules.md`, `work_types.md` and `price_list.md` exactly.
2. Running the pipeline a second time must change nothing: no new rows, no changed values.
3. Errors are logged, not silent. One bad file must not stop the other leads.
4. Write at least one automated test. Use `examples/callback_examples.csv` as test cases. Show it passing.
5. No API keys in the code. Read them from an environment variable or a `.env` file.
6. When something is unclear, do not guess. Set `needs_human = yes` and write the reason.
7. Before you start building, show us your plan.

Ask questions before you start. Once you start, we do not help.

## What you show us at the end

1. Your pipeline running twice, with no change on the second run.
2. Your test passing.
3. Your lead sheet and your handoff packs.
4. In a few sentences: what you checked by hand, what the agent got wrong, and how you fixed it.
5. Your `agent-log/` folder and your git history (`git log`).

## How we score (10 points)

| # | What we check | Points |
|---|---|---|
| 1 | Lead sheet is right for all 6 leads: status, price agreed, amount paid, next-step owner | 2 |
| 2 | Every call-back date and time is right and follows the business rules | 2 |
| 3 | Lead quality after call 1 and work type are right for every lead | 1 |
| 4 | Handoff packs are complete, quotes are exact with call_id, and a developer can start work from the pack alone | 2 |
| 5 | Unclear cases go to a human, with a clear reason | 1 |
| 6 | Engineering basics: second run changes nothing, errors logged, at least one passing test, no keys in code | 1 |
| 7 | Coding-agent use: you planned first, read what the agent wrote, and corrected it at least once | 1 |
