"""Hand-authored offline fixtures. They are never sent to Gemini or put in its cache."""

import csv
from pathlib import Path

import pytest

from call_parser import load_batch
from gemini_extraction import ExtractionRun, _validate
from lead_sheet import write_lead_sheet


BATCH = Path(__file__).resolve().parents[1] / "data" / "batch-afternoon"


def fact(kind, detail, scope, line, amount=None):
    return kind, detail, scope, line, amount


I, S, C, F, SC = "Indicator", "Strategy/backtest", "Conversion", "Fix or change to existing code", "Screener/scanner"
FIXTURE = {
    "7132": ('Lucky asks for "sure-shot" signals, tips, and guaranteed profit.', [
        fact("job_scope", "Indicator", I, 2), fact("out_of_scope_request", "Guaranteed profit and trading tips", I, 2),
        fact("budget", "Maximum budget", I, 6, 800), fact("callback_requested", "kal", I, 8),
    ]),
    "3170": ("Lucky declines after discussing the minimum price and guarantees.", [
        fact("objection", "Budget is capped at 800 and guarantees are unavailable", I, 5), fact("closed", "Client declines", I, 5),
    ]),
    "8403": ("Kavya wants a 3-minute Supertrend and VWAP indicator.", [
        fact("job_scope", "Indicator", I, 2), fact("requirement", "Rules for Supertrend and VWAP", I, 4),
        fact("budget", "Maximum budget", I, 6, 5500), fact("callback_requested", "Thursday", I, 10),
    ]),
    "6010": ("Karan quotes 7,000, then offers 5,500.", [
        fact("callback_fulfilled", "Sales quotation call", I, 1), fact("price_offer", "Initial quote", I, 1, 7000),
        fact("objection", "Kavya thinks 7,000 is too high", I, 2), fact("price_offer", "Reduced offer", I, 3, 5500),
        fact("callback_requested", "Monday shaam", I, 4),
    ]),
    "4647": ("Kavya accepts 5,500 and asks to speak to the developer.", [
        fact("callback_fulfilled", "Sales decision call", I, 1), fact("agreed_price", "Indicator price accepted", I, 2, 5500),
        fact("callback_scheduled", "Nikhil Wednesday afternoon call karega", I, 3),
    ]),
    "8436": ("The developer and Kavya agree to change the scope to a strategy.", [
        fact("callback_fulfilled", "Developer consultation completed", I, 1),
        fact("scope_change", "Indicator replaced with Strategy/backtest", S, 4),
        fact("deadline", "Client requested delivery by month end", S, 6),
        fact("callback_scheduled", "Karan kal call karke naya price batayega", S, 7),
    ]),
    "8716": ("Kavya agrees to 10,000 and Karan confirms the 5,000 advance.", [
        fact("callback_fulfilled", "New strategy price given", S, 1), fact("price_offer", "Strategy quote", S, 1, 11000),
        fact("agreed_price", "Strategy price accepted", S, 3, 10000), fact("receipt_confirmed", "Advance received", S, 5, 5000),
        fact("callback_scheduled", "13 November afternoon Nikhil first-version demo", S, 5),
    ]),
    "6835": ("Rahul requests an MT4 conversion and separately asks about a scanner.", [
        fact("job_scope", "MT4 conversion to Pine", C, 2), fact("job_scope", "Scanner for 40 forex pairs", SC, 4),
        fact("budget", "About 4,500 for conversion", C, 6, 4500), fact("deadline", "Next Friday", C, 8),
    ]),
    "5834": ("Rahul accepts the conversion and postpones the scanner.", [
        fact("price_offer", "Scanner quote", SC, 1, 8500), fact("objection", "Combined price is too high", C, 2),
        fact("agreed_price", "Accepts conversion alone", C, 4, 4500),
        fact("callback_scheduled", "Karan Wednesday at 11 am about payment", C, 5),
    ]),
    "5664": ("Karan confirms the conversion payment and schedules the technical call.", [
        fact("callback_fulfilled", "Payment follow-up completed", C, 1),
        fact("paid_total_confirmed", "Conversion payment received", C, 1, 4500),
        fact("callback_scheduled", "Nikhil tomorrow afternoon", C, 3),
    ]),
    "4293": ("Nikhil confirms the conversion rules and promises delivery.", [
        fact("callback_fulfilled", "Conversion technical discussion held", C, 1),
        fact("delivery_promised", "Delivery 13 November", C, 7),
        fact("callback_scheduled", "13 November evening Karan will call", C, 7),
    ]),
    "7068": ("Rahul confirms delivery and wants to discuss the scanner in December.", [
        fact("callback_fulfilled", "Delivered strategy checked with customer", C, 1), fact("delivered", "Pine conversion delivered", C, 1),
        fact("callback_requested", "December ke pehle hafte mein Karan call karna", SC, 4),
    ]),
    "4189": ("Meera asks about fixing alerts in her Pine script.", [
        fact("job_scope", "Fix an existing Pine script", F, 2), fact("callback_requested", "kal shaam", F, 10),
    ]),
    "6666": ("Meera asks to move the sales call to after next Monday.", [
        fact("callback_rescheduled", "Agle hafte Monday ke baad", F, 2),
    ]),
    "4060": ("Karan gets the alert details and schedules the developer call.", [
        fact("callback_fulfilled", "Sales discussion on alerts completed", F, 2),
        fact("callback_scheduled", "Nikhil aaj 4:30 baje call karega", F, 5),
    ]),
    "6584": ("The developer confirms candle-close alerts and price in the message.", [
        fact("callback_fulfilled", "Developer reviewed the script issue", F, 1),
        fact("requirement", "Run the alert only on candle close", F, 5),
        fact("callback_scheduled", "Karan kal call karke price batayega", F, 8),
    ]),
    "3820": ("Meera accepts 2,500 and promises payment later.", [
        fact("callback_fulfilled", "Fix pricing call held", F, 1), fact("objection", "Quote seems high for a small fix", F, 2),
        fact("agreed_price", "Fix price accepted", F, 4, 2500), fact("payment_promise", "Payment parso", F, 4, 2500),
        fact("callback_scheduled", "parso call karunga", F, 5),
    ]),
    "6903": ("Vikram requests a custom EMA and RSI indicator.", [
        fact("job_scope", "Indicator", I, 4), fact("requirement", "EMA crosses with RSI filter", I, 6),
        fact("budget", "Around 6,500", I, 10, 6500), fact("deadline", "Within 10 days", I, 12),
    ]),
    "8015": ("Vikram accepts 6,500 after discussing repainting.", [
        fact("agreed_price", "Indicator price accepted", I, 4, 6500), fact("objection", "Repainting risk", I, 4),
        fact("callback_requested", "Kal 12 baje call karo", I, 8),
    ]),
    "8497": ("Karan confirms full payment and schedules rule confirmation.", [
        fact("callback_fulfilled", "Payment follow-up held", I, 1), fact("paid_total_confirmed", "Full payment received", I, 1, 6500),
        fact("callback_scheduled", "Nikhil Thursday morning", I, 3),
    ]),
    "8155": ("Nikhil confirms indicator rules and schedules a delivery call.", [
        fact("callback_fulfilled", "Developer rule confirmation held", I, 1),
        fact("callback_scheduled", "5 November evening Karan will call", I, 9),
    ]),
    "7069": ("Vikram confirms delivery and requests a purple SELL label.", [
        fact("callback_fulfilled", "Delivery checked with customer", I, 1), fact("delivered", "Indicator deployed", I, 1),
        fact("revision_requested", "Change SELL to purple", I, 4), fact("callback_scheduled", "Nikhil will call kal subah", I, 7),
    ]),
    "6664": ("The developer confirms the revision and promises delivery that evening.", [
        fact("callback_fulfilled", "Developer confirms the purple SELL label", I, 1),
        fact("revision_started", "First free revision in progress", I, 3), fact("delivery_promised", "Updated version aaj shaam tak", I, 3),
    ]),
    "8316": ("Faisal requests breakout scanning across 150 stocks.", [
        fact("job_scope", "Scan 150 stocks", SC, 2), fact("requirement", "Breakout with volume threshold", SC, 4),
        fact("budget", "Up to 7,500", SC, 6, 7500), fact("deadline", "Within two weeks", SC, 8),
    ]),
    "8294": ("Faisal confirms screener scope, price and next payment call.", [
        fact("job_scope", "Screener", SC, 2), fact("objection", "TradingView capacity for 150 stocks", SC, 6),
        fact("agreed_price", "Screener quote accepted", SC, 6, 7500), fact("callback_requested", "Kal 11 baje call karna", SC, 8),
    ]),
    "9728": ("Karan confirms 7,500 received and schedules a developer call.", [
        fact("callback_fulfilled", "Payment follow-up held", SC, 1), fact("paid_total_confirmed", "Full payment received", SC, 1, 7500),
        fact("callback_scheduled", "Nikhil Friday afternoon", SC, 3),
    ]),
    "6808": ("Nikhil confirms the grouped screener and asks for the stock list.", [
        fact("callback_fulfilled", "Developer discussed screener rules", SC, 1),
        fact("requirement", "Rules / breakout: Close above the highest high of 52 weeks", SC, 1),
        fact("callback_scheduled", "Karan Wednesday ko list ke liye call karega", SC, 7),
    ]),
    "9010": ("Karan confirms the list, work in progress, and the delivery call.", [
        fact("callback_fulfilled", "List follow-up held", SC, 1), fact("development_started", "Work has started", SC, 1),
        fact("callback_scheduled", "Monday 9 ko afternoon Nikhil delivery ke liye call karega", SC, 3),
    ]),
}


def offline_fixture(batch):
    responses = {}
    for history in batch.calls_by_lead.values():
        for call in history:
            summary, entries = FIXTURE[call.call_id]
            lines = call.transcript.splitlines()

            def cite(number):
                assert 1 <= number <= len(lines), f"Invalid offline evidence position: {call.call_id}:{number}"
                return [{"call_id": call.call_id, "line_number": number, "line": lines[number - 1]}]

            responses[call.call_id] = _validate(call, {
                "call_id": call.call_id, "summary": {"text": summary, "evidence": cite(1)},
                "facts": [dict(kind=kind, detail=detail, scope=scope, evidence=cite(line), amount_inr=amount)
                          for kind, detail, scope, line, amount in entries],
            })
    return ExtractionRun(responses, (), (), {})


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        return reader.fieldnames, {row["lead_id"]: row for row in reader}


@pytest.fixture
def fixture_sheet(tmp_path):
    batch = load_batch(BATCH)
    path = tmp_path / "offline-fixture" / "out" / "lead_sheet.csv"
    write_lead_sheet(batch, offline_fixture(batch), BATCH / "lead_sheet_template.csv", path)
    return batch, path


def test_csv_template_roster_and_all_calls_round_trip(fixture_sheet):
    batch, path = fixture_sheet
    headers, rows = read_rows(path)
    assert headers == (BATCH / "lead_sheet_template.csv").read_text().strip().split(",")
    assert len(rows) == 6
    ids = []
    for lead_id, row in rows.items():
        assert (row["name"], row["phone"]) == (batch.leads[lead_id].name, batch.leads[lead_id].phone)
        actual_ids = [line.split(": ", 1)[0] for line in row["call_summaries"].splitlines()]
        assert actual_ids == [call.call_id for call in batch.calls_by_lead[lead_id]]
        ids.extend(actual_ids)
    assert len(ids) == len(set(ids)) == 28
    assert '"sure-shot" signals, tips' in rows["KCL-2211"]["call_summaries"]
    assert "\n3170:" in rows["KCL-2211"]["call_summaries"]


@pytest.mark.parametrize(("lead_id", "expected"), [
    ("KCL-2211", ("Junk", "", "closed_junk", "", "0", "", "none")),
    ("KCL-2212", ("Warm", S, "advance_paid", "10000", "5000", "2026-11-13 15:00", "developer")),
    ("KCL-2213", ("Warm", C, "delivered", "4500", "4500", "2026-12-01 11:00", "sales")),
    ("KCL-2214", ("Cold", F, "waiting_payment", "2500", "0", "2026-11-20 11:00", "sales")),
    ("KCL-2215", ("Hot", I, "revision_in_progress", "6500", "6500", "", "developer")),
    ("KCL-2216", ("Hot", SC, "paid_in_development", "7500", "7500", "2026-11-09 15:00", "developer")),
])
def test_offline_fixture_decisions(fixture_sheet, lead_id, expected):
    _, path = fixture_sheet
    row = read_rows(path)[1][lead_id]
    fields = ("quality_after_call1", "work_type", "latest_status", "price_agreed_inr", "amount_paid_inr", "next_callback", "next_step_owner")
    assert tuple(row[field] for field in fields) == expected, row["needs_human_reason"]


def test_failed_extraction_keeps_unaffected_rows_and_placeholder(fixture_sheet, tmp_path):
    batch, reference = fixture_sheet
    run = offline_fixture(batch)
    del run.facts_by_call["8716"]
    run.failures["8716"] = "Gemini HTTP 503"
    output = tmp_path / "failed-offline-fixture" / "lead_sheet.csv"
    write_lead_sheet(batch, run, BATCH / "lead_sheet_template.csv", output)
    _, rows = read_rows(output)
    baseline = read_rows(reference)[1]
    assert rows.keys() == baseline.keys()
    assert all(rows[key] == baseline[key] for key in rows if key != "KCL-2212")
    affected = rows["KCL-2212"]
    assert affected["needs_human"] == "yes"
    assert "Call 8716: extraction unavailable (Gemini HTTP 503)" in affected["needs_human_reason"]
    assert affected["call_summaries"].endswith("8716: Summary unavailable")
    assert affected["price_agreed_inr"] == ""


def test_later_same_job_call_without_explicit_resolution_does_not_close_callback(tmp_path):
    batch = load_batch(BATCH)
    run = offline_fixture(batch)
    response = run.facts_by_call["6664"]
    response["facts"] = [item for item in response["facts"] if item["kind"] != "callback_fulfilled"]
    output = tmp_path / "out" / "lead_sheet.csv"
    write_lead_sheet(batch, run, BATCH / "lead_sheet_template.csv", output)
    assert read_rows(output)[1]["KCL-2215"]["next_callback"] == "2026-11-06 11:00"


def test_unscoped_amount_does_not_leak_between_rahuls_jobs(tmp_path):
    batch = load_batch(BATCH)
    run = offline_fixture(batch)
    facts = run.facts_by_call["5664"]["facts"]
    next(item for item in facts if item["kind"] == "paid_total_confirmed")["scope"] = None
    output = tmp_path / "out" / "lead_sheet.csv"
    write_lead_sheet(batch, run, BATCH / "lead_sheet_template.csv", output)
    row = read_rows(output)[1]["KCL-2213"]
    assert row["amount_paid_inr"] == "0"
    assert "Call 5664: paid_total_confirmed does not identify which job it covers" in row["needs_human_reason"]
