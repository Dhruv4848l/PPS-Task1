# Task 1 — Call notes to developer handoff

This Python pipeline processes the afternoon batch of 28 calls across six leads. It sorts calls by their IST timestamps and keeps Asha’s auto notes separate from the transcripts. Gemini extracts structured facts with transcript evidence. Python applies the business rules for lead quality, job scope, status, payments, callbacks, and handoff eligibility.

## Inputs

All batch inputs are under `data/batch-afternoon/`.

| Path | Purpose |
| --- | --- |
| `calls/*.txt` | Call ID, lead ID, timestamp, caller, transcript, and any auto notes |
| `leads.csv` | Roster of six leads with their IDs, names, and phone numbers |
| `business_rules.md`, `work_types.md`, `price_list.md` | Business rules, work classifications, and price references |
| `lead_sheet_template.csv`, `handoff_template.md` | Required CSV columns and Markdown structure |
| `examples/callback_examples.csv` | Eight worked callback examples used by the tests |
| `fact_review.json` | Transcript-bound audit corrections and job-label mappings for the afternoon batch |

## Setup and run

From the Task 1 directory, use Python 3.11 or newer and install the runtime dependencies and pytest.

```powershell
python -m pip install -r requirements.txt pytest
```

For uncached calls, set `GEMINI_API_KEY` in the environment or in the ignored `.env` file at the Task 1 root. Keep the key out of Git and chat. Use these entry points in order to populate the cache, write the lead sheet, and render the handoff packs.

```powershell
python -m gemini_extraction
python -m lead_sheet
python -m handoff
```

All three commands default to `--batch-dir data/batch-afternoon` and `--cache-dir cache/gemini`. The report commands also look up cached facts and extract any misses. Lead-sheet output can be redirected with `--output`, and the pack directory with `--output-dir`.

## Outputs

- `out/lead_sheet.csv` follows the supplied column order. It keeps one row per roster lead and one chronological summary per call. It includes Call 1 quality, work type, status, objection, next callback in IST, owner, agreed and confirmed-paid amounts in INR, and reasons for human review.
- `out/handoff/<lead_id>.md` follows the supplied handoff template and gives the developer the requirements, payment state, complete transcript lines with call IDs, and open questions for a committed job. The reviewed afternoon batch produced five packs, `KCL-2212.md` through `KCL-2216.md`.

## Gemini cache and errors

The extractor pins `gemini-3.1-flash-lite` at temperature 0 and checks the response schema and cited evidence before writing a cache entry. The cache key includes the call file’s SHA-256, model ID, and extraction version. A complete, valid cache supports a keyless run with zero requests. On a cache miss without credentials, the command names `GEMINI_API_KEY`, exits nonzero, and preserves existing reports.

The parser logs individual bad call files with their names and reasons and continues with usable records. A missing required input path returns a nonzero exit code. Transient Gemini failures get bounded retries. A call that still fails extraction is flagged before the pipeline continues with unaffected calls.

## Offline tests

In PowerShell from the Task 1 directory, run the full suite and the focused callback suite. The tests use fixtures and mocked clients for Gemini behavior and require no API key.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
Remove-Item Env:GOOGLE_API_KEY -ErrorAction SilentlyContinue
python -B -m pytest -q -p no:cacheprovider
python -B -m pytest -q -p no:cacheprovider tests/test_callback_rules.py
```

## Verification

The offline reproducibility check compared one CSV and five handoff packs. All six files were byte-identical on the warm rerun and after keyless regeneration from the retained cache. The cold fixture pass made 28 mock requests. Each replay made zero. [NOTES.md](NOTES.md#step-11-verification) records all six SHA-256 hashes, test counts, and failure checks.

The production reports use all 28 validated live Gemini responses plus the evidence-backed corrections in `fact_review.json`. Both report commands apply the corrections in memory, recheck the existing schema and verbatim transcript evidence, and leave the cached responses unchanged. All six lead rows and five packs passed the independent transcript audit. The warm rerun reproduced all six report files byte for byte with zero Gemini requests. See [NOTES.md](NOTES.md#step-13-reviewed-live-reconciliation) for the audit findings and SHA-256 hashes.
