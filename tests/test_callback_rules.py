import csv
from datetime import datetime, timezone
from pathlib import Path

import pytest

from callback_rules import CallbackResult, calculate_callback


EXAMPLES = (
    Path(__file__).resolve().parents[1]
    / "data" / "batch-afternoon" / "examples" / "callback_examples.csv"
)


def csv_cases():
    with EXAMPLES.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            case_id = f"{row['call_date_time'][:10]}-{row['lead_said'].replace(' ', '-')}"
            yield pytest.param(
                row["call_date_time"], row["lead_said"], row["expected_callback"], id=case_id
            )


@pytest.mark.parametrize(("timestamp", "wording", "expected"), list(csv_cases()))
def test_callback_csv(timestamp, wording, expected):
    result = calculate_callback(datetime.fromisoformat(timestamp), wording)
    assert result.next_callback == expected
    assert result.review_reason is None


@pytest.mark.parametrize(
    ("timestamp", "wording", "expected"),
    [
        pytest.param("2026-11-07 18:22", "Kal shaam ko call kar lena.",
                     "2026-11-09 18:00", id="4189-kal-shaam-sunday-shift"),
        pytest.param("2026-11-09 18:08", "Agle hafte Monday ke baad call karna.",
                     "2026-11-17 11:00", id="6666-agle-hafte-monday-ke-baad"),
        pytest.param("2026-11-13 18:04", "December ke pehle hafte mein call karna",
                     "2026-12-01 11:00", id="7068-december-first-week"),
        pytest.param("2026-11-18 12:17", "Okay, parso call karunga.",
                     "2026-11-20 11:00", id="3820-parso"),
        pytest.param("2026-11-17 11:06", "Nikhil aaj 4:30 baje call karega.",
                     "2026-11-17 16:30", id="4060-aaj-430-baje"),
        pytest.param("2026-11-04 11:05", "Monday 9 ko afternoon mein Nikhil delivery ke liye call karega.",
                     "2026-11-09 15:00", id="9010-monday-9-afternoon"),
    ],
)
def test_callback_part_b_transcripts(timestamp, wording, expected):
    result = calculate_callback(datetime.fromisoformat(timestamp), wording)
    assert result.next_callback == expected
    assert result.review_reason is None


@pytest.mark.parametrize(
    "wording",
    ["You will get the updated version aaj shaam tak.", "Delivery 18 November tak.",
     "I will send the file tomorrow evening.", "Payment parso kar dungi."],
    ids=["revision-delivery", "dated-delivery", "file-delivery", "payment-promise"],
)
def test_milestone_alone_does_not_schedule_callback(wording):
    assert calculate_callback(datetime(2026, 11, 5, 11, 7), wording) == CallbackResult()


def test_agreed_live_review_creates_callback():
    result = calculate_callback(
        datetime(2026, 11, 5, 11, 7),
        "13 November ko afternoon mein Nikhil first version dikhayega.",
        agreed_live_review=True,
    )
    assert result.next_callback == "2026-11-13 15:00"


@pytest.mark.parametrize(
    ("wording", "reason"),
    [
        ("call me at 4:30", "date is missing"),
        ("call me tomorrow or Friday", "Multiple callback dates"),
        ("call me tomorrow at 4 or 5", "multiple callback times"),
        ("call me tomorrow between 4 and 5", "multiple callback times"),
        ("call me tomorrow around 4:30", "time is vague"),
        ("call me tomorrow morning or evening", "multiple callback times"),
        ("call me Monday 10", "weekday and day of month disagree"),
        ("call me on 31 November", "Invalid callback date"),
        ("call me tomorrow at 9 pm", "outside working hours"),
        ("call me tomorrow at midnight", "outside working hours"),
        ("call me tomorrow at 04:30", "outside working hours"),
        ("call me tomorrow at 4 pm in the morning", "conflicts with its stated time of day"),
        ("call me tomorrow at 4:60", "clock time is invalid"),
        ("call me today at 11 am", "earlier than the call timestamp"),
        ("call me on 2026-11-03", "before the call date"),
    ],
)
def test_ambiguous_or_invalid_schedule_returns_review_reason(wording, reason):
    result = calculate_callback(datetime(2026, 11, 4, 12), wording)
    assert result.callback_at is None
    assert result.review_reason and reason in result.review_reason


@pytest.mark.parametrize(
    ("timestamp", "wording", "expected"),
    [
        ("2026-12-26 12:00", "call me first week of next month", "2027-01-01 11:00"),
        ("2026-12-26 12:00", "call me on 2 January", "2027-01-02 11:00"),
        ("2026-11-05 10:00", "call me tomorrow at 10 am", "2026-11-06 10:00"),
        ("2026-11-05 10:00", "call me tomorrow at 7 pm", "2026-11-06 19:00"),
        ("2026-11-05 10:00", "call me tomorrow at noon", "2026-11-06 12:00"),
        ("2026-11-05 10:00", "call me after Sunday", "2026-11-09 11:00"),
        ("2026-11-05 10:00", "call me next week", "2026-11-09 11:00"),
        ("2026-11-05 10:00", "call me next week on Tuesday", "2026-11-10 11:00"),
    ],
)
def test_rollover_working_hours_and_range_boundaries(timestamp, wording, expected):
    result = calculate_callback(datetime.fromisoformat(timestamp), wording)
    assert result.next_callback == expected
    assert result.review_reason is None


def test_aware_reference_is_converted_to_batch_local_date():
    timestamp = datetime(2026, 11, 6, 22, tzinfo=timezone.utc)
    assert calculate_callback(timestamp, "kal shaam").next_callback == "2026-11-09 18:00"
