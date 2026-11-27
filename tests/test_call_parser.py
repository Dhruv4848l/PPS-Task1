import csv
import logging
import shutil
from datetime import datetime
from pathlib import Path

import pytest

from call_parser import Lead, load_batch


BATCH = Path(__file__).resolve().parents[1] / "data" / "batch-afternoon"
EXPECTED_ORDER = {
    "KCL-2211": "7132 3170",
    "KCL-2212": "8403 6010 4647 8436 8716",
    "KCL-2213": "6835 5834 5664 4293 7068",
    "KCL-2214": "4189 6666 4060 6584 3820",
    "KCL-2215": "6903 8015 8497 8155 7069 6664",
    "KCL-2216": "8316 8294 9728 6808 9010",
}


@pytest.fixture
def batch_copy(tmp_path):
    return shutil.copytree(BATCH, tmp_path / "batch")


def call_order(batch):
    return {
        lead_id: " ".join(call.call_id for call in calls)
        for lead_id, calls in batch.calls_by_lead.items()
    }


def test_batch_has_six_chronological_histories_and_28_unique_calls():
    batch = load_batch(BATCH)
    assert call_order(batch) == EXPECTED_ORDER
    assert len(batch.leads) == 6
    all_ids = [call.call_id for calls in batch.calls_by_lead.values() for call in calls]
    assert len(all_ids) == len(set(all_ids)) == 28
    assert all(calls[0].is_asha for calls in batch.calls_by_lead.values())
    assert all(isinstance(call.date_time, datetime) for calls in batch.calls_by_lead.values() for call in calls)


def test_roster_fields_are_preserved_exactly(batch_copy):
    original = load_batch(BATCH)
    with (BATCH / "leads.csv").open(encoding="utf-8", newline="") as source:
        expected = {
            row["lead_id"]: Lead(row["lead_id"], row["name"], row["phone"])
            for row in csv.DictReader(source)
        }
    assert original.leads == expected

    name, phone = "  Mēera, Solanki  ", "  +91 00000 22214  "
    with (batch_copy / "leads.csv").open("a", encoding="utf-8", newline="") as target:
        csv.writer(target).writerow(["extra", name, phone, "", "", "", "", ""])
    assert load_batch(batch_copy).leads["extra"] == Lead("extra", name, phone)


def test_asha_notes_are_split_from_exact_transcript():
    asha = load_batch(BATCH).calls_by_lead["KCL-2214"][0]
    raw = asha.path.read_bytes().decode("utf-8-sig").splitlines(keepends=True)
    notes_start = next(i for i, line in enumerate(raw) if line.startswith("=== VOICE AGENT AUTO NOTES"))
    assert asha.call_id == "4189"
    assert asha.lead_id == "KCL-2214"
    assert asha.date_time == datetime(2026, 11, 7, 18, 22)
    assert asha.caller == "Asha (Kestrel voice agent)"
    assert asha.transcript == "".join(raw[5:notes_start])
    assert asha.auto_notes == "".join(raw[notes_start + 1:-1])
    assert "lead_quality: Warm" in asha.auto_notes
    assert "lead_quality: Warm" not in asha.transcript


def test_unlabelled_6584_is_usable_and_its_transcript_is_verbatim(caplog):
    batch = load_batch(BATCH)
    call = next(call for call in batch.calls_by_lead["KCL-2214"] if call.call_id == "6584")
    raw = call.path.read_bytes().decode("utf-8-sig").splitlines(keepends=True)
    assert call.transcript == "".join(raw[5:])
    assert call.transcript.startswith("Hello, Nikhil bol raha hoon.")
    assert call.auto_notes is None
    assert any(issue.path == call.path and issue.lead_id == call.lead_id for issue in batch.issues)
    assert "call_6584.txt: transcript has no speaker labels" in caplog.text


@pytest.mark.parametrize(
    ("find", "replace", "reason", "lead_id"),
    [
        pytest.param(None, b"", "empty call file", None, id="empty"),
        pytest.param(b"caller:", b"caller=", "malformed header line", "KCL-2211", id="malformed-header"),
        pytest.param(b"---", b"", "missing '---' transcript separator", "KCL-2211", id="missing-separator"),
        pytest.param(b"2026-10-30 11:04", b"2026-02-30 25:00", "invalid date_time", "KCL-2211", id="invalid-timestamp"),
        pytest.param(b"lead_id: KCL-2211", b"lead_id: KCL-9999", "unknown lead ID KCL-9999", "KCL-9999", id="unknown-lead"),
        pytest.param(None, b"\xff", "cannot read call file", None, id="invalid-utf8"),
    ],
)
def test_bad_call_is_logged_and_other_histories_are_unchanged(batch_copy, caplog, find, replace, reason, lead_id):
    original = batch_copy / "calls" / "call_3170.txt"
    bad_copy = original.with_name("call_9999.txt")
    bad_copy.write_bytes(replace if find is None else original.read_bytes().replace(find, replace, 1))
    batch = load_batch(batch_copy)
    assert call_order(batch) == EXPECTED_ORDER
    assert [(issue.path, issue.lead_id) for issue in batch.issues if reason in issue.reason] == [(bad_copy, lead_id)]
    assert any(
        record.levelno == logging.WARNING and bad_copy.name in record.getMessage() and reason in record.getMessage()
        for record in caplog.records
    )


def test_identical_duplicate_keeps_original_call_and_logs_copy(batch_copy, caplog):
    original = batch_copy / "calls" / "call_3170.txt"
    duplicate = original.with_name("a_copy_of_3170.txt")
    shutil.copyfile(original, duplicate)

    batch = load_batch(batch_copy)
    assert call_order(batch) == EXPECTED_ORDER
    assert batch.calls_by_lead["KCL-2211"][-1].path == original
    assert "a_copy_of_3170.txt: duplicate call ID 3170, matches call_3170.txt" in caplog.text


def test_conflicting_duplicate_is_quarantined_without_affecting_other_leads(batch_copy, caplog):
    original = batch_copy / "calls" / "call_3170.txt"
    duplicate = original.with_name("call_9999.txt")
    duplicate.write_bytes(original.read_bytes() + b"\nLucky: Different transcript.\n")

    batch = load_batch(batch_copy)
    assert call_order(batch) == {**EXPECTED_ORDER, "KCL-2211": "7132"}
    assert "call_3170.txt: conflicting duplicate call ID 3170" in caplog.text
    assert "call_9999.txt: conflicting duplicate call ID 3170" in caplog.text


def test_timestamp_tie_uses_call_id_order_and_logs_issue(batch_copy, caplog):
    path = batch_copy / "calls" / "call_6010.txt"
    path.write_bytes(path.read_bytes().replace(b"2026-10-29 11:14", b"2026-11-02 18:06"))

    batch = load_batch(batch_copy)
    assert call_order(batch) == {**EXPECTED_ORDER, "KCL-2212": "8403 4647 6010 8436 8716"}
    assert "call_6010.txt: timestamp tied with call 4647" in caplog.text
