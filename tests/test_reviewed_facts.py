import copy
import json

import pytest

from gemini_extraction import ExtractionRun, _validate
from reviewed_facts import apply_review
from test_lead_sheet import BATCH, load_batch


def _response(batch):
    call = next(call for call in batch.calls_by_lead["KCL-2213"] if call.call_id == "5834")
    lines = call.transcript.splitlines()

    def quote(index):
        return {"call_id": call.call_id, "line_number": index, "line": lines[index - 1]}

    result = _validate(call, {
        "call_id": call.call_id,
        "summary": {"text": "Discussed conversion and scanner", "evidence": [quote(1)]},
        "facts": [
            {"kind": "price_offer", "detail": "Scanner quote", "scope": "40-pair scanner", "amount_inr": 8500, "evidence": [quote(1)]},
            {"kind": "agreed_price", "detail": "Accepted only conversion", "scope": "MT4 to Pine conversion", "amount_inr": 4500, "evidence": [quote(1), quote(4)]},
        ],
    })
    return call, ExtractionRun({call.call_id: result}, (call.call_id,), (), {})


def test_review_scopes_scanner_separately_and_keeps_live_response():
    batch = load_batch(BATCH)
    call, run = _response(batch)
    original = copy.deepcopy(run.facts_by_call)
    reviewed = apply_review(batch, run, BATCH / "fact_review.json")
    facts = reviewed.facts_by_call[call.call_id]["facts"]
    assert run.facts_by_call == original
    assert facts[0]["scope"] == "Screener/scanner"
    assert facts[1]["scope"] == "MT4 to Pine conversion"
    callback = next(fact for fact in facts if fact["kind"] == "callback_scheduled")
    assert callback["evidence"][0]["line"] == call.transcript.splitlines()[4]


def test_review_rejects_stale_transcript_binding(tmp_path):
    batch = load_batch(BATCH)
    call, run = _response(batch)
    review = json.loads((BATCH / "fact_review.json").read_text(encoding="utf-8"))
    review[call.call_id]["transcript_sha256"] = "0" * 64
    override = tmp_path / "fact_review.json"
    override.write_text(json.dumps(review), encoding="utf-8")
    with pytest.raises(ValueError, match="transcript changed since fact review"):
        apply_review(batch, run, override)
