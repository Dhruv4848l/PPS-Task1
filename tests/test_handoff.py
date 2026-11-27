"""Offline acceptance fixtures backed by original transcript lines, never by the Gemini cache."""

import re

import pytest

from call_parser import load_batch
from gemini_extraction import _validate
from handoff import verify_pack_quotes, write_handoffs
from lead_sheet import build_lead_rows
from test_lead_sheet import BATCH, C, F, I, S, SC, offline_fixture


TEMPLATE = BATCH / "handoff_template.md"
PACKS = {f"KCL-{number}.md" for number in range(2212, 2217)}
FIXTURE_DETAILS = {
    "8436": (S, (
        (1, "requirement", "Rules / entry indicators: Supertrend (7, 2) with VWAP"),
        (1, "requirement", "Timeframe: 3 min"),
        (1, "requirement", "Symbols: Nifty"),
        (2, "requirement", "Rules / metrics: Show win rate and drawdown"),
        (5, "requirement", "Rules / exits: 2 x ATR(14) stop, opposite signal or 3:10 pm square-off"),
    )),
    "8716": (S, ((5, "delivery_promised", "First version review 13 November, delivery 18 November"),)),
    "4293": (C, (
        (1, "requirement", "Rules / entry: MA 10 / MA 40 cross with RSI 14 > 50"),
        (1, "requirement", "Timeframe: H4"),
        (1, "requirement", "Symbols: GBPUSD"),
        (1, "requirement", "Rules / exits: SL 40 pips, TP 80 pips and a trailing stop"),
        (5, "requirement", "Inputs / quantity: Fixed quantity proposed"),
    )),
    "7068": (C, ((2, "requirement", "Inputs / quantity: Fixed quantity accepted, replacing 1% risk sizing"),)),
    "6584": (F, (
        (1, "requirement", "Rules / source: Client's own existing Pine script"),
        (5, "requirement", "Rules / unchanged logic: The rest of the logic stays unchanged"),
        (5, "requirement", "Alerts / timing: Run only on candle close"),
        (6, "requirement", "Alerts / message: Include price in the alert message"),
    )),
    "6903": (I, ((8, "requirement", "Timeframe: 30 min"), (8, "requirement", "Symbols: Nifty and FinNifty"))),
    "8155": (I, (
        (3, "requirement", "Rules / signals: EMA 10 / 30 on close, RSI 14, buy > 60 and sell < 40"),
        (5, "requirement", "Alerts / timing: Alerts on candle close"),
        (7, "requirement", "Rules / BUY label: BUY green below the candle"),
        (7, "requirement", "Rules / SELL label: SELL red above the candle"),
        (7, "requirement", "Inputs / settings: EMA lengths and RSI levels"),
    )),
    "7069": (I, ((5, "deadline", "Two free revisions through 12 November"),)),
    "6664": (I, (
        (1, "requirement", "Rules / SELL label: SELL purple above the candle"),
        (3, "requirement", "Rules / revisions: Revision 1 of 2 free revisions used"),
    )),
    "6808": (SC, (
        (1, "requirement", "Timeframe: Daily chart"),
        (1, "requirement", "Rules / breakout: Close above the highest high of 52 weeks"),
        (1, "requirement", "Rules / volume: Volume > 1.5 x 50-day average"),
        (3, "requirement", "Symbols: 150 stocks in 4 groups, 40 max per script"),
        (3, "requirement", "Rules / tables: One table per group"),
        (4, "requirement", "Alerts: Alert on breakout"),
        (7, "delivery_promised", "Delivery 9 November"),
    )),
    "9010": (SC, ((1, "requirement", "Rules / supplied list: List of stocks received as CSV"),)),
}


def offline_handoffs(batch):
    run = offline_fixture(batch)
    for history in batch.calls_by_lead.values():
        for call in history:
            if call.call_id not in FIXTURE_DETAILS:
                continue
            scope, facts = FIXTURE_DETAILS[call.call_id]
            response = run.facts_by_call[call.call_id]
            lines = call.transcript.splitlines()
            for number, kind, detail in facts:
                response["facts"].append({
                    "kind": kind, "detail": detail, "scope": scope, "amount_inr": None,
                    "evidence": [{"call_id": call.call_id, "line_number": number, "line": lines[number - 1]}],
                })
            _validate(call, response)
    return run


@pytest.fixture(scope="module")
def packs(tmp_path_factory):
    batch = load_batch(BATCH)
    out = tmp_path_factory.mktemp("offline-handoff-fixture") / "out" / "handoff"
    write_handoffs(batch, offline_handoffs(batch), TEMPLATE, out)
    return batch, out


def read_pack(out, lead_id):
    return (out / f"{lead_id}.md").read_text(encoding="utf-8")


def test_P01_exact_output_set(packs):
    _, out = packs
    assert {path.name for path in out.iterdir()} == PACKS


def test_P02_exclude_lucky(packs):
    batch, out = packs
    calls = batch.calls_by_lead["KCL-2211"]
    assert {call.call_id for call in calls} == {"7132", "3170"}
    assert not (out / "KCL-2211.md").exists()


def test_P03_heading_order_and_title(packs):
    batch, out = packs
    headings = [line for line in TEMPLATE.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]
    for filename in PACKS:
        lead_id = filename.removesuffix(".md")
        lines = read_pack(out, lead_id).splitlines()
        assert lines[0] == f"# Developer handoff: {lead_id} {batch.leads[lead_id].name}"
        assert [line for line in lines if line.startswith("## ")] == headings


def test_P04_requirement_fields_and_summary(packs):
    _, out = packs
    fields = [line for line in TEMPLATE.read_text(encoding="utf-8").splitlines() if line.startswith("- ") and line.endswith(":")]
    for filename in PACKS:
        pack = read_pack(out, filename.removesuffix(".md"))
        requirements = pack.split("## Requirements\n")[1].split("\n## Key lines")[0].strip().splitlines()
        assert all(re.match(r"- [^:]+: \S", line) for line in requirements)
        assert [line.split(":", 1)[0] + ":" for line in requirements] == fields
        assert len(pack.split("## Client summary\n")[1].split("\n## Work type")[0].strip().splitlines()) == 1


def calls_by_id(batch):
    return {call.call_id: call for history in batch.calls_by_lead.values() for call in history}


def test_Q01_verify_every_emitted_quote_against_original_call(packs):
    batch, out = packs
    index = calls_by_id(batch)
    for file in out.iterdir():
        verify_pack_quotes(read_pack(out, file.stem), file.stem, index)


@pytest.mark.parametrize(("case", "alter", "cited"), [
    ("Q02-changed-word", lambda line: line.replace("close", "open", 1), "6584"),
    ("Q03-changed-punctuation", lambda line: line.removesuffix("."), "6584"),
    ("Q04-translated", lambda _: "The alert will run only when the candle closes.", "6584"),
    ("Q05-partial", lambda line: line.split(". ")[0], "6584"),
    ("Q05-joined", lambda line: line + " Okay.", "6584"),
    ("Q06-wrong-same-lead-ID", lambda line: line, "3820"),
    ("Q06-unknown-ID", lambda line: line, "9999"),
    ("Q07-cross-lead", lambda _: "", "6664"),
    ("Q08-invented-label", lambda line: "Nikhil: " + line, "6584"),
    ("Q08-auto-note", lambda _: "lead_quality: Warm", "4189"),
], ids=lambda value: value if isinstance(value, str) and value.startswith("Q") else None)
def test_quote_rejection(packs, case, alter, cited):
    batch, out = packs
    index = calls_by_id(batch)
    pack = read_pack(out, "KCL-2214")
    line = index["6584"].transcript.splitlines()[4]
    original = f'- "{line}" (6584)'
    substitute = index[cited].transcript.splitlines()[0] if case == "Q07-cross-lead" else alter(line)
    assert original in pack
    with pytest.raises(ValueError, match="quote"):
        verify_pack_quotes(pack.replace(original, f'- "{substitute}" ({cited})', 1), "KCL-2214", index)


def test_Q08_accept_verbatim_unlabelled_6584(packs):
    batch, out = packs
    index = calls_by_id(batch)
    line = index["6584"].transcript.splitlines()[4]
    pack = read_pack(out, "KCL-2214")
    assert f'- "{line}" (6584)' in pack
    verify_pack_quotes(pack, "KCL-2214", index)


@pytest.mark.parametrize(("lead_id", "requirements", "questions"), [
    ("KCL-2212", ("Strategy/backtest", "Supertrend (7, 2)", "VWAP", "3 min", "Nifty", "2 x ATR(14)",
                  "opposite signal or 3:10 pm square-off", "win rate and drawdown", "13 November", "18 November",
                  "INR 10000 / INR 5000"), ("position size", "take-profit target", "date range", "short positions")),
    ("KCL-2213", ("Conversion", "MA 10 / MA 40 cross", "RSI 14 > 50", "GBPUSD", "H4", "SL 40 pips",
                  "TP 80 pips", "trailing stop", "Fixed quantity accepted", "Delivery is confirmed",
                  "INR 4500 / INR 4500"), ("trailing stop",)),
    ("KCL-2214", ("own existing Pine script", "candle close", "Include price", "logic stays unchanged",
                  "INR 2500 / INR 0", "payment is pending"), ("current Pine script file", "Which named alerts")),
    ("KCL-2215", ("EMA 10 / 30 on close", "RSI 14", "buy > 60 and sell < 40", "30 min", "Nifty and FinNifty",
                  "Alerts on candle close", "BUY green below", "SELL purple above", "EMA lengths and RSI levels",
                  "Revision 1 of 2", "12 November", "INR 6500 / INR 6500"), ()),
    ("KCL-2216", ("Daily chart", "highest high of 52 weeks", "1.5 x 50-day average", "150 stocks in 4 groups",
                  "40 max per script", "One table per group", "Alert on breakout", "received as CSV", "9 November",
                  "INR 7500 / INR 7500"), ("exclude today's bar", "fourth group of 30")),
])
def test_job_specific_requirements_and_questions(packs, lead_id, requirements, questions):
    _, out = packs
    pack = read_pack(out, lead_id)
    details = pack.split("## Key lines")[0]
    open_questions = pack.split("## Open questions")[1]
    assert all(value in details for value in requirements)
    assert all(value in open_questions for value in questions)
    assert "any other requirements" not in open_questions.casefold()
    if lead_id == "KCL-2212":
        assert "5500" not in details and "separate Indicator" not in details
        assert "Client requested delivery by month end" in details
        assert "developer show the scheduled first version" in open_questions
    if lead_id == "KCL-2213":
        assert "Screener/scanner opportunity remains for future discussion" in details
        assert "8500" not in details and "40 forex pairs" not in details
    if lead_id == "KCL-2215":
        assert "SELL red" not in details


def test_audited_material_gaps_flag_only_the_expected_leads(packs):
    batch, _ = packs
    rows = {item["lead_id"]: item for item in build_lead_rows(batch, offline_handoffs(batch))}
    assert {key for key, row in rows.items() if row["needs_human"] == "yes"} == {
        "KCL-2212", "KCL-2213", "KCL-2214", "KCL-2216",
    }
    kavya = rows["KCL-2212"]["needs_human_reason"]
    assert "Call 8436: position size" in kavya
    assert "Call 8436: backtest period" in kavya
    assert "Call 8716: first-version demo contact method" in kavya
    assert rows["KCL-2212"]["next_callback"] == "2026-11-13 15:00"
    assert "Call 6808: 52-week lookback boundary" in rows["KCL-2216"]["needs_human_reason"]
    assert "6835" in rows["KCL-2213"]["needs_human_reason"]
    assert "6584" in rows["KCL-2214"]["needs_human_reason"]
