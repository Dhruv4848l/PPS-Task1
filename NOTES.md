# Task 1 development notes

## Step 4 verification

- Compared the implemented work types, price ranges, minimum, advance and revision terms, status values, and owner values with the three batch rule files. Checked the six Call 1 quality examples against the transcripts. Rahul's source-file-only rules leave his provisional quality at Warm under the approved assumption.
- Confirmed the money rules using Kavya's accepted ₹10,000 and confirmed ₹5,000 advance and Meera's accepted ₹2,500 with zero confirmed paid. Tests also cover repeated receipts, distinct equal installments, cumulative totals, conflicting evidence, and whole-INR validation.
- Ran `python -m pytest -v -p no:cacheprovider tests/test_business_rules.py` with pytest plugin autoload disabled and `GEMINI_API_KEY` removed from the test process. All 33 cases passed. The tests supply structured facts directly and require neither `.env` nor any API call.
- Recorded the user's correction in `PLAN.md`. A pending callback remains open until transcript evidence shows it was fulfilled, cancelled or rescheduled. A later call on the same job alone is insufficient.
- Git denied creation of `.git/index.lock` when staging Step 4. The files remain available in the working tree and the current commit is `76bface`.

## Step 5 verification

- Ran `python -m pytest -v -p no:cacheprovider` offline with pytest plugin autoload disabled and `GEMINI_API_KEY` removed from the test process. All 76 tests passed, including eight separately named cases loaded directly from `callback_examples.csv` and the six Part B transcript callback cases.
- Checked the Sunday shift, working-hours boundaries, month and year rollover, callback versus delivery promises, and review reasons for unclear dates and times. The test for "between 4 and 5" caught an incorrect 11:00 default. Fixed the time-range detection and reran the suite.
- Git denied creation of `.git/index.lock` when staging the callback files. They remain in the working tree at HEAD `76bface`.

## Step 6 verification

- Compared the parsed call order against an independent chronological sort of the source headers. The six roster leads have 28 unique calls, with Asha first for every lead. Checked roster names and phones against the CSV and verified that the parser keeps Asha's notes in a separate field.
- Call 6584 remains in Meera's history. Its transcript matches the source body verbatim, including line endings. The parser warns that it has no speaker labels.
- In temporary batch copies, checked empty files, malformed headers, missing separators, invalid timestamps, unknown lead IDs, invalid UTF-8 and duplicate call IDs. Checked filename and reason in the warnings and verified unaffected histories. Identical copies retain the original call. Conflicting copies are excluded and logged for review.
- Ran the full offline suite with `python -m pytest -q -p no:cacheprovider`, with third-party plugin autoload disabled and `GEMINI_API_KEY` removed from the test process. All 89 cases passed.
- Git denied creation of `.git/index.lock` when staging Step 6. HEAD remains at `76bface`.

## Step 7 verification

- Added transcript-only extraction with the pinned `gemini-3.1-flash-lite` model at temperature 0. `python -m gemini_extraction` runs extraction and builds the cache under `cache/gemini`. The parser calculates the SHA-256 from the same file bytes it parses. Cache entries record that hash, the model and the extraction version.
- Ran the full offline suite with `python -m pytest -q -p no:cacheprovider`, with third-party plugin autoload disabled and `GEMINI_API_KEY` removed from the test process. All 106 tests passed, including 17 new tests. The mocked cold batch validated 28 calls with 28 requests. Keyless replay validated all 28 from cache with zero requests. Editing the temporary copy of call 6584 caused one request and 27 cache hits.
- Checked invalid JSON/schema, fabricated and misattributed quotes, line numbers, unlabelled verbatim evidence, corrupt cache entries, bounded retries, and an uncached keyless run that preserved existing outputs and cache entries.
- Live Gemini was blocked. The probe for call 7132 failed all three attempts, and an unauthenticated connectivity check returned a host lookup error (11001) before any HTTP response. Live validated: 0. Live cache hits: 0. Probe failed: 1. Remaining calls unattempted: 27.
- Git denied creation of `.git/index.lock` when staging Step 7. HEAD remains at `76bface`, and the files are unstaged.

## Step 8 verification

- Implemented `python -m lead_sheet` with `out/lead_sheet.csv` as the normal destination. The writer checks the template header, preserves roster names and phones, and writes one call-ID-prefixed summary line per chronological call, including a placeholder when extraction fails.
- Ran `python -m pytest -q -p no:cacheprovider` offline with third-party plugin autoload disabled and `GEMINI_API_KEY` removed from the test process. All 116 tests passed. The ten new tests verify six rows, 28 unique summary IDs, CSV round-tripping, deal replacement and separation, confirmed payments, callback resolution, and isolation of extraction failures. The first fixture run exposed an off-by-one evidence line for call 6808. Corrected it against the transcript and reran the suite.
- Generated the six-row preview from hand-authored, schema-validated offline facts in a temporary directory. The fixture run created no Gemini cache and wrote no production CSV.
- A live batch run still needs to verify that Gemini supplies the evidence coverage and scope labels used by the reducer. Compare its 28 summaries and the six rows' quality, work type, status, prices, receipts, callbacks, ownership and review reasons against the original transcripts before treating the production sheet as verified.
- Git denied creation of `.git/index.lock` when staging Step 8. HEAD remains at `76bface`, and the files are unstaged.

## Step 9 verification

- Generated five temporary fixture packs at the `out/handoff/` layout: `KCL-2212.md`, `KCL-2213.md`, `KCL-2214.md`, `KCL-2215.md`, and `KCL-2216.md`. Confirmed that Lucky, Kavya's superseded indicator and Rahul's deferred scanner produced no additional packs. The fixture run left the production directory and Gemini cache untouched.
- Ran `python -m pytest -q -p no:cacheprovider` offline with plugin autoload disabled and `GEMINI_API_KEY` removed from the test process. All 137 tests passed, including 21 new cases for the output set, template order, quote identity and lead ownership, unlabelled call 6584, and the five jobs' requirements and open questions.
- The complete referenced acceptance-test attachment was unavailable. Reconstructed the checks using the visible P01–P03 criteria, the exact template, Part B and the transcripts. The labels for the remaining cases may differ from the attachment.
- Validated Gemini batch extractions remain unavailable. A live run still needs to verify the five-pack output set, topic labels and replacements, requirement coverage, quote selection and open questions against the original calls. The extractor prompt now gives field/topic formatting instructions and its version updates automatically. No production packs were generated.
- Git denied creation of `.git/index.lock` when staging Step 9. HEAD remains at `76bface`, and the files are unstaged.

## Step 10 verification

Compared the regenerated offline fixture packs with the independent transcript audit and the available Step 9 acceptance criteria. The output set was `KCL-2212.md`, `KCL-2213.md`, `KCL-2214.md`, `KCL-2215.md`, and `KCL-2216.md`. All five matched the template title, heading and field order. Every quoted line matched the complete source transcript line and the lead that owned the cited call. No additional pack was generated for Lucky, the superseded indicator or the deferred scanner. The complete referenced Step 9 acceptance attachment remained unavailable.

| Pack | Transcript audit and review decision |
| --- | --- |
| KCL-2212, Kavya | Call 8436 confirms the strategy, 3-minute Nifty rules, ATR stop, opposite-signal or 3:10 pm exit, required metrics and month-end request. Call 8716 confirms INR 10000 agreed, INR 5000 received, the 13 November 15:00 IST developer demo and 18 November delivery. Sizing and backtest dates already appeared in Open questions. Both require lead review because they change results and validation. The demo channel also needs confirmation and now appears in both places. The agreed demo time remains unchanged. The target and short-entry questions stay in the pack for scope confirmation. The promised delivery meets the earlier month-end request and creates no deadline conflict. |
| KCL-2213, Rahul | Call 4293 supplies the conversion rules, GBPUSD H4, 40/80-pip stop/target and trailing stop. Call 7068 accepts fixed quantity and confirms delivery. The trailing-stop settings stay in Open questions for technical follow-up on the delivered job. The separate December scanner remains a sales follow-up. Call 6835's dependence on an uninspected `.mq4` file remains the lead-review reason because it affects Call 1 quality. |
| KCL-2214, Meera | Calls 6584 and 3820 support the existing-script fix, candle-close alerts, price in the alert, unchanged logic and INR 2500 agreed with zero confirmed paid. The script file and affected alert names are handoff inputs to confirm before implementation. The lead-sheet review still flags uncertain speaker attribution in 6584. Its unlabelled lines render verbatim. |
| KCL-2215, Vikram | Calls 6903 and 8155 cover the EMA/RSI details, timeframe, symbols, alerts and inputs. Calls 7069 and 6664 support the purple SELL revision, one of two free revisions used, and the 12 November cutoff. The current requirement is purple, and historical quotes preserve their original wording. The revision delivery promise creates no callback. No outstanding pack questions or lead-review reason were identified. |
| KCL-2216, Faisal | Call 6808 confirms the daily rule, volume filter, groups, tables, alerts and 9 November delivery. Call 9010 confirms receipt of the CSV and the developer delivery call. The lookback boundary already appeared in Open questions and now also requires lead review. A close cannot strictly exceed a high that includes the current bar. The fourth group of 30 remains a pack question about how to populate and display the final group. |

The baseline fixture lead sheet omitted review reasons for Kavya and Faisal. The verified fix shares the material open questions between the handoff and lead sheet, adds the demo contact question and review reason, and restores Kavya's month-end request alongside her confirmed milestones in the fixture pack. The full offline pytest suite passed all 138 tests. The regenerated outputs used hand-authored, schema-validated offline fixtures in a temporary directory. Production packs and validated live Gemini batch facts were unavailable. Git denied `.git/index.lock` when staging, and HEAD remains at `76bface`.

## Step 11 verification

- Recovered the original working tree and ran `python -B -m pytest -q -p no:cacheprovider` with third-party plugin autoload disabled and `GEMINI_API_KEY` unset. All 138 tests passed.
- Copied the supplied afternoon inputs to an isolated temporary directory. A Python harness used the schema-validated facts from `tests/test_handoff.py` as a mock Gemini response source. It called both report entry points against a shared empty temporary cache and produced six files with 28 mock requests, one for each call. No production cache or report files were written.
- Ran `python -B -m lead_sheet --batch-dir <copy> --cache-dir <mock-cache> --output <temp-out>/lead_sheet.csv` and `python -B -m handoff --batch-dir <copy> --cache-dir <mock-cache> --output-dir <temp-out>/handoff` as fresh subprocesses without a key or .env in their working directory. The warm rerun and the regeneration after deleting only the six reports returned 0 for both commands and matched all six original files byte for byte. Replaying those paths through the mock also recorded zero requests in each pass.
- An empty call (`call_9999.txt`) and a call without the transcript separator (`call_9998.txt`) were both logged with filenames and reasons. Both commands returned 0. All six leads remained, the five unaffected rows were identical, and all five packs were unchanged.
- A missing batch path and a keyless cold cache each returned 1 from both report modules. The first error identified the missing path and the second named `GEMINI_API_KEY`. The six existing report files were unchanged.
- These results cover fixture-backed behavior only. The live Gemini batch remains unverified. No live requests were made. At verification, HEAD was `76bface`, and the implementation and notes were still unstaged.

| Report | Fixture SHA-256, identical on all three runs |
| --- | --- |
| `out/lead_sheet.csv` | `dc364b529903f64cd6dd2319ca145634cd9b52904674a4ceb428505e34257088` |
| `out/handoff/KCL-2212.md` | `3152fa5039621ca61935917bf01b698067522af224393ac6276888050b499d38` |
| `out/handoff/KCL-2213.md` | `8f69b5e09050b5f7690dfa0fbc0911daa2bd1734324c17392c9986fb48d7cf76` |
| `out/handoff/KCL-2214.md` | `0115af98be9e15dcc37e54a3f630445d0c11e3638b6356c670373609349f4947` |
| `out/handoff/KCL-2215.md` | `c2754b88abd2b7d058f60fa43eb660344ffb16a90d8b454b6ce91e5cb6a89924` |
| `out/handoff/KCL-2216.md` | `0e43647309f2be37470e8661586cb0759839cd9deafc2cf26bb9018c77f4ccb9` |

## Step 12 verification

- **Checked by hand.** Compared the six lead decisions and 28 chronological call summaries with the transcript audit. Checked the five handoff packs against the available acceptance criteria, including template order, job requirements, open questions, and complete verbatim quotations from the cited lead’s transcript. Call 6584’s unlabelled lines stayed verbatim. The full referenced Step 9 attachment was unavailable.
- **Callback correction.** The parser initially treated “call me tomorrow between 4 and 5” as a callback at 11:00. The time-range test exposed the incorrect default. The corrected parser returns a review reason for multiple possible callback times and leaves the callback time unset.
- **Lead review corrections.** Kavya’s position size and backtest period (8436) remain handoff questions and now also trigger lead review. The first-version demo still counts as the developer follow-up on 13 November at 15:00 IST. Its contact method (8716) remains open, and the promised 18 November delivery fits her earlier month-end request. Faisal’s 52-week lookback boundary (6808) also appears in both places. A close cannot exceed a high that includes the current bar. The fourth group’s display stays a handoff question.
- **Tests and reproducibility.** Both README test commands ran without an API key. The full suite passed **138 tests**, and the focused callback suite passed **43 tests**. A fresh temporary fixture render independently reproduced all six Step 11 hashes above. Step 11 recorded zero differing files on each replay, with **28 mock requests** to populate the cache and **0** on both the warm rerun and keyless regeneration. Empty and malformed call files were logged and processing continued with exit code 0. A missing input path and a keyless cold cache each returned 1 and preserved all six reports.
- **Verification scope.** Report generation, replay, keyless regeneration, and failure checks used temporary, schema-validated offline fixtures and a mocked Gemini client. No fixture data entered the production cache. The earlier live probe failed at host lookup after three attempts, so zero live Gemini extractions were validated.
- **Git.** HEAD remained at `76bface`, with the README, verification write-up, and implementation unstaged.

## Step 13 verification

- Exported the 12 visible messages from the dedicated Claude session to `agent-log/chat.md`. The native Codex transcript export was unavailable. The continuation includes the logged user prompts and labelled summaries of the visible assistant replies.
- Retried Gemini using the locally configured key. DNS resolved the API host, and the live probe validated one call. The batch and targeted replays ultimately yielded **24 validated live extractions out of 28**. Calls `3170`, `5834`, and `8015` returned invalid monetary amounts. Call `8436` returned evidence that did not match a verbatim source line at the cited position. The retry also encountered intermittent connection failures and HTTP 503 responses.
- The production lead sheet and five packs remain pending because the batch is incomplete. The independent audit comparison, the zero-request warm replay and the byte-identical live report check remain pending. No fixture reports were included in the hand-in. The `.env` and live cache directory are ignored.
- The chat export and available commit candidates were scanned for common credential patterns and the configured key without displaying values. No matches were found. There were no live reports to scan. The final commit remains pending, with HEAD at `76bface` and nothing staged.

### Step 13 targeted retry and live audit

- Requested fresh diagnostics and targeted retries only for `3170`, `5834`, `8015`, and `8436`. In the diagnostics for `3170` and `8015`, integer amounts appeared on `quote` facts. In `5834`, integer amounts appeared on two `job_scope` facts and an `objection` fact. In `8436`, the cited `scope_change` used altered or incomplete text that matched no whole transcript line. All four corrected responses passed the existing monetary and exact-evidence validators. The 24 original cache entries were preserved byte for byte. The cache now has **28 of 28 validated live entries**.
- Ran `python -B -m lead_sheet` and `python -B -m handoff`. The lead sheet contained six roster rows and all 28 summaries in audited order. Comparison with the transcript audit found **22 differing decision fields across six rows**. Lucky stayed open, Kavya had the wrong callback date, Rahul’s conversion was not shown as delivered, Meera’s agreement was missing, and Vikram’s and Faisal’s statuses and payments were wrong. Live scope labels and event classifications separated facts that the audit assigns to the same job.
- The only handoff packs emitted were `KCL-2212.md` and `KCL-2213.md`. Both passed verbatim quote validation but lacked key audited requirements. The expected `KCL-2214.md`, `KCL-2215.md`, and `KCL-2216.md` were absent. A warm rerun reproduced all three available files byte for byte, with zero mocked request-entry invocations and zero network invocations. The six-file live acceptance check remains open.
- The three live outputs are retained locally for review. Fixture outputs stayed separate. The credential scan included the export and three live files and printed only counts and any affected file paths. The audit discrepancies kept the hand-in unstaged and uncommitted.

### Step 13 reviewed live reconciliation

The per-call ledger in `data/batch-afternoon/fact_review.json` records each decision, the corrected fact category or scope, and the transcript line numbers. Both report commands bind the ledger to a transcript digest and reconstruct complete, verbatim evidence before running the unchanged validators. The reports retain live summaries and unaffected live facts. The 28 raw cache files remain unchanged and excluded from Git.

| Lead | Audit mismatch traced and corrected |
| --- | --- |
| KCL-2211, Lucky | Calls 7132 and 3170 show prohibited requests and an explicit decline at the INR 800 ceiling. Gemini’s “Trading code development” scope split the decline from the indicator enquiry and left it open. The reviewed scopes attach the decline to the enquiry, close it as junk, and clear the owner and review flag. |
| KCL-2212, Kavya | Calls 4647, 8436 and 8716 identify the earlier developer consultation, the new strategy and the separate first-version demo. Gemini represented the demo as a requirement, leaving the November 4 callback active. Recorded fulfillment of the old callback, the new November 13 15:00 IST demo, and November 18 delivery. Restored the strategy rules, timeframe, symbols and audit questions. |
| KCL-2213, Rahul | Calls 4293 and 7068 describe the technical work and delivery of the MT4-to-Pine conversion. Gemini’s strategy labels split it into another job, and delivery was tagged only as a scope description. The conversion now shows delivered with confirmed fixed quantity. Calls 5834, 5664 and 7068 keep the scanner quote and December 1 callback separate. |
| KCL-2214, Meera | Calls 4060, 6584 and 3820 describe one existing-script fix, including both alert changes. The original scope labels split the INR 2,500 acceptance from the fix and retained the wrong callback. The merged job is waiting on payment with a November 20 11:00 IST sales callback. The unlabelled 6584 evidence stays verbatim. |
| KCL-2215, Vikram | Calls 8015 and 8497 evidence the INR 6,500 acceptance and confirmed payment. Calls 7069 and 6664 show delivery and the purple SELL revision in progress. Gemini omitted acceptance and split the revision away from the indicator. The review restores scope, payment, the updated SELL label and callback fulfillment. |
| KCL-2216, Faisal | Calls 8316 and 8294 establish a screener for 150 stocks, despite the initial “scalping tool” wording. Calls 9728, 6808 and 9010 link the confirmed INR 7,500 payment, grouping rules, development and scheduled delivery call to that same job. Gemini spread those facts across generic payment, development and list-processing labels. Restored the correct classification, status, price, owner and November 9 15:00 IST callback, with the lookback boundary still flagged. |

The live reports match all audited decision fields for six leads and retain all 28 summaries in chronological order. All five packs passed the template, requirements, open-question and verbatim quote checks. The full offline suite passed **140 tests**. The warm rerun made **zero Gemini requests** and produced **six byte-identical files**.

The final credential scan covered 66 files and found zero matches. Git refused to create `.git/index.lock` while staging the reviewed files. Nothing was staged or committed, and HEAD remains at `76bface`.

| Production report | SHA-256 |
| --- | --- |
| `out/handoff/KCL-2212.md` | `1d2ed3ebe3a65b9fe56dc965ddeb9d52772c01cbccc25c2c95e537e81ada740e` |
| `out/handoff/KCL-2213.md` | `e6200bcd4b12ed06cdcbec17d5eef34a582b910d8e7839b9f8fedf3f1865b1a6` |
| `out/handoff/KCL-2214.md` | `b78889aaefd3f64168314766472eaf50fd649c582960a385086d9df5fb9519ce` |
| `out/handoff/KCL-2215.md` | `56170a772b4deec28f2b80fcfb807559397506e8bd598554614f0e6b48a0000f` |
| `out/handoff/KCL-2216.md` | `61aaf45de8b7b3a75ca7b46bdb2220311141813dd269efc25e7689adfcc74dc3` |
| `out/lead_sheet.csv` | `f8cfe919f705516dc8340aeb3f4af20222cfb6d81eb85292e56662ca7f35f0ac` |

- A final keyless replay of both report commands in a fresh temporary directory regenerated all six production files byte for byte. The full offline suite passed 140 tests again, and the final credential scan found no matches. Git attributes pin the generated CSV and handoff Markdown files to LF so a Windows checkout preserves the verified bytes.
