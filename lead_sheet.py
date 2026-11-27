"""Reduce extracted call facts and write the Task 1 lead-sheet CSV."""

import argparse
import csv
import io
import logging
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from business_rules import (
    CallOneFacts, LeadQuality, LeadStatus, MoneyEvidence, MoneyEvidenceKind, NextStepOwner,
    WorkType, rate_call_one, resolve_job_money,
)
from call_parser import Batch, Call, Lead, load_batch
from callback_rules import calculate_callback
from gemini_extraction import ExtractionRun, MissingGeminiKey, extract_calls
from reviewed_facts import apply_review


# Keep CSV fields explicit so a changed template fails loudly.
COLUMNS = (
    "lead_id", "name", "phone", "quality_after_call1", "work_type", "latest_status",
    "call_summaries", "main_objection", "next_callback", "next_step_owner", "price_agreed_inr",
    "amount_paid_inr", "needs_human", "needs_human_reason",
)
_WORK = (
    (WorkType.CONVERSION, r"\b(?:conversion|convert|port(?:ing)?|\.mq4|mt4|mt5)\b"),
    (WorkType.SCREENER, r"\b(?:screen(?:er|ing)|scan(?:ner|ning)?)\b"),
    (WorkType.FIX, r"\b(?:fix|bugfix|repair)\b|existing (?:code|script)"),
    (WorkType.STRATEGY, r"\b(?:strategy|backtest)\b"),
    (WorkType.INDICATOR, r"\bindicator\b"),
)
_MONEY = {
    "price_offer": MoneyEvidenceKind.QUOTE, "agreed_price": MoneyEvidenceKind.ACCEPTED_PRICE,
    "price_counteroffer": MoneyEvidenceKind.COUNTEROFFER, "payment_promise": MoneyEvidenceKind.PAYMENT_PROMISE,
    "customer_claims_sent": MoneyEvidenceKind.CUSTOMER_SENT_CLAIM,
    "receipt_confirmed": MoneyEvidenceKind.CONFIRMED_RECEIPT,
    "paid_total_confirmed": MoneyEvidenceKind.CONFIRMED_TOTAL,
}
_CONFIRMED_MONEY = {"agreed_price", "receipt_confirmed", "paid_total_confirmed"}
_CALLBACK_ENDS = {"callback_fulfilled", "callback_cancelled", "callback_rescheduled"}
_JOB_EVENTS = {"development_started", "delivered", "revision_requested", "revision_started",
               "revision_delivered", "on_hold", "closed"}
REQUIREMENT_FIELDS = ("Rules", "Timeframe", "Symbols", "Inputs the client can change", "Alerts", "Deadline")
_REQUIREMENT_TAG = re.compile(
    r"^(rules|timeframe|symbols|inputs(?: the client can change)?|alerts)(?:\s*/\s*([^:]+))?\s*:\s*(.+)$", re.I
)


def _work_type(text):
    label = text.replace("_", " ")
    return next((work for work, pattern in _WORK if re.search(pattern, label, re.I)), None)


@dataclass
class Job:
    work_type: WorkType | None = None
    money: list[MoneyEvidence] = field(default_factory=list)
    event: str = ""
    facts: list[tuple[Call, dict]] = field(default_factory=list)


@dataclass(frozen=True)
class ResolvedLead:
    lead: Lead
    row: dict
    job: Job
    other_work_types: tuple[WorkType, ...]
    has_missing_extraction: bool


def requirement_fields(job: Job) -> dict[str, dict[str, str]]:
    fields: dict[str, dict[str, str]] = {name: {} for name in REQUIREMENT_FIELDS}
    titles = {name.casefold(): name for name in fields}
    titles["inputs"] = "Inputs the client can change"
    for _, fact in job.facts:
        detail = " ".join(fact["detail"].split())
        if fact["kind"] == "requirement":
            tag = _REQUIREMENT_TAG.fullmatch(detail)
            if tag:
                heading, topic, value = tag.groups()
                fields[titles[heading.casefold()]][(topic or value).strip().casefold()] = value
            else:
                fields["Rules"][detail.casefold()] = detail
        elif fact["kind"] in {"deadline", "delivery_promised"}:
            fields["Deadline"][detail.casefold()] = detail
    return fields


def material_open_questions(job: Job, fields: dict[str, dict[str, str]]) -> list[tuple[str, str]]:
    """Return developer questions that also need a lead-sheet review reason."""
    rules = fields["Rules"]
    inputs = fields["Inputs the client can change"]
    questions = []
    if job.work_type is WorkType.STRATEGY:
        source = next((call for call, fact in job.facts if fact["kind"] in {"scope_change", "job_scope"}), None)
        context = f"Call {source.call_id}" if source else "Strategy scope"
        if "position size" not in rules and "position size" not in inputs:
            questions.append(("What position size should trades use?",
                              f"{context}: position size is unspecified and affects backtest results"))
        if "backtest period" not in rules and "backtest period" not in inputs:
            questions.append(("What date range should the backtest cover?",
                              f"{context}: backtest period is unspecified and affects validation"))
        demos = [(call, fact["detail"]) for call, fact in job.facts
                 if fact["kind"] in {"callback_scheduled", "callback_rescheduled"}
                 and re.search(r"\b(?:first[ -]version|demo)\b", fact["detail"], re.I)]
        if demos and "demo contact method" not in rules:
            call, detail = demos[-1]
            if not re.search(r"\b(?:zoom|whatsapp|google meet|teams|phone|in[ -]person|email|video call)\b", detail, re.I):
                questions.append(("How will the developer show the scheduled first version to the client?",
                                  f"Call {call.call_id}: first-version demo contact method is unspecified"))
    elif job.work_type is WorkType.SCREENER and "lookback inclusion" not in rules:
        source = next((call for call, fact in reversed(job.facts) if fact["kind"] == "requirement"
                       and re.search(r"\b52[ -]week", fact["detail"], re.I)), None)
        if source:
            questions.append(("Does the 52-week high exclude today's bar?",
                              f"Call {source.call_id}: 52-week lookback boundary is unspecified; "
                              "including the current high would prevent a strict close-above-high signal"))
    return questions


@dataclass(frozen=True)
class PendingCallback:
    scope: str
    timestamp: str
    owner: NextStepOwner
    purpose: str


def _call_one(call, facts, reasons):
    scopes = [fact for fact in facts if fact["kind"] == "job_scope"]
    scope = scopes[0]["scope"] if scopes else None
    personal = [fact for fact in facts if not fact["scope"] or fact["scope"] == scope]
    budget = next((f for f in personal if f["kind"] == "budget"), None)
    excluded = [f["detail"].casefold() for f in personal if f["kind"] == "out_of_scope_request"]
    rules = any(f["kind"] == "requirement" for f in personal)
    work = _work_type((scope or "") + " " + (scopes[0]["detail"] if scopes else ""))
    if work is WorkType.CONVERSION and not rules:
        reasons.append(f"Call {call.call_id}: conversion rules only in referenced source or otherwise unstated")
    return rate_call_one(CallOneFacts(
        work_type=work, rules_clear=rules, budget_inr=budget["amount_inr"] if budget else None,
        budget_is_ceiling=bool(budget and re.search(r"\b(?:max(?:imum)?|ceiling|up to|tak)\b", budget["detail"], re.I)),
        deadline_given=any(f["kind"] == "deadline" for f in personal), out_of_scope=bool(excluded),
    ))


def _apply_callback(pending, call, fact, scope, reasons):
    kind, detail = fact["kind"], fact["detail"]
    if kind in _CALLBACK_ENDS:
        matching = [item for item in pending if item.scope == scope]
        if len(matching) > 1:
            exact = [item for item in matching if item.purpose.casefold() in detail.casefold()]
            if exact:
                matching = exact
        if len(matching) == 1:
            pending.remove(matching[0])
        elif len(matching) > 1:
            reasons.append(f"Call {call.call_id}: cannot identify which pending callback was {kind.removeprefix('callback_')}")
            return
        if kind != "callback_rescheduled":
            return
    result = calculate_callback(call.date_time, detail, agreed_live_review=bool(
        kind == "callback_scheduled" and re.search(r"\b(?:review|demo|first version dikhayega)\b", detail, re.I)
    ))
    if result.review_reason:
        reasons.append(f"Call {call.call_id}: {result.review_reason}")
    if result.callback_at:
        owner = NextStepOwner.DEVELOPER if re.search(r"\b(?:nikhil|developer)\b", detail, re.I) else NextStepOwner.SALES
        callback = PendingCallback(scope, result.next_callback, owner, detail)
        if not any((item.scope, item.timestamp, item.owner) == (scope, callback.timestamp, owner) for item in pending):
            pending.append(callback)


def _apply_money(job, call, fact, reasons):
    kind, amount = _MONEY[fact["kind"]], fact["amount_inr"]
    if amount is None:
        if kind in {MoneyEvidenceKind.ACCEPTED_PRICE, MoneyEvidenceKind.CONFIRMED_RECEIPT, MoneyEvidenceKind.CONFIRMED_TOTAL}:
            reasons.append(f"Call {call.call_id}: amount missing for {fact['kind']}")
        return
    receipt = None
    if kind is MoneyEvidenceKind.CONFIRMED_RECEIPT:
        # Only explicit installment labels distinguish two same-value payments.
        label = re.search(r"\b(?:advance|balance)\b", fact["detail"], re.I)
        receipt = label.group().casefold() if label else f"unlabelled-{amount}"
        prior = [item for item in job.money if item.kind is kind and item.amount_inr == amount]
        if prior and (not label or any(item.receipt_id.startswith("unlabelled-") for item in prior)):
            if not any(item.call_id == call.call_id for item in prior):
                reasons.append(f"Call {call.call_id}: cannot distinguish the receipt from an earlier payment of {amount}")
            return
        if any(item.kind is MoneyEvidenceKind.CONFIRMED_TOTAL for item in job.money):
            if not prior and not re.search(r"\b(?:new|additional|another|second|remaining)\b", fact["detail"], re.I):
                reasons.append(f"Call {call.call_id}: receipt may already be included in a confirmed total")
                return
    job.money.append(MoneyEvidence(kind, amount, call.call_id, receipt))


def _status(job, money, quality, callback):
    fully_paid = money.price_agreed_inr is not None and money.amount_paid_inr >= money.price_agreed_inr
    status = {
        "delivered": LeadStatus.DELIVERED, "revision_delivered": LeadStatus.DELIVERED,
        "revision_requested": LeadStatus.DELIVERED,
        "revision_started": LeadStatus.REVISION_IN_PROGRESS, "on_hold": LeadStatus.ON_HOLD,
        "development_started": LeadStatus.PAID_IN_DEVELOPMENT if fully_paid else (
            LeadStatus.ADVANCE_PAID if money.has_required_advance else LeadStatus.ON_HOLD
        ),
        "closed": LeadStatus.CLOSED_JUNK if quality == LeadQuality.JUNK else LeadStatus.CLOSED_LOST,
    }.get(job.event)
    if status:
        return status
    if money.has_required_advance:
        return LeadStatus.ADVANCE_PAID
    if money.price_agreed_inr is not None:
        return LeadStatus.WAITING_PAYMENT
    if any(item.kind is MoneyEvidenceKind.QUOTE for item in job.money):
        return LeadStatus.QUOTED
    return LeadStatus.CALL_BACK if callback else LeadStatus.NEW


def resolve_leads(batch: Batch, run: ExtractionRun) -> list[ResolvedLead]:
    resolved = []
    for lead_id, lead in batch.leads.items():
        calls = batch.calls_by_lead[lead_id]
        reasons = [f"{issue.path.name}: {issue.reason}" for issue in batch.issues if issue.lead_id == lead_id]
        jobs = {"": Job()}
        superseded = set()
        active = ""
        quality, objection = "", ""
        pending, summaries = [], []
        has_missing_extraction = False
        for index, call in enumerate(calls):
            response = run.facts_by_call.get(call.call_id)
            if response is None:
                has_missing_extraction = True
                reasons.append(f"Call {call.call_id}: extraction unavailable ({run.failures.get(call.call_id, 'no validated facts')})")
                summaries.append(f"{call.call_id}: Summary unavailable")
                continue
            summaries.append(f"{call.call_id}: {' '.join(response['summary']['text'].split())}")
            facts = sorted(response["facts"], key=lambda item: min(e["line_number"] for e in item["evidence"]))
            if index == 0 and call.is_asha and not (len(calls) > 1 and calls[1].date_time == call.date_time):
                quality = _call_one(call, facts, reasons)
            for fact in facts:
                kind, detail = fact["kind"], fact["detail"]
                declared = (fact["scope"] or "").strip().casefold()
                inferred = _work_type(declared)
                scope = str(inferred or declared) if declared else active
                if kind in {"job_scope", "scope_change"}:
                    work = _work_type(detail.rsplit(" to ", 1)[-1]) if kind == "scope_change" else inferred or _work_type(detail)
                    if kind == "scope_change" and work is None:
                        reasons.append(f"Call {call.call_id}: cannot classify the revised scope")
                        continue
                    scope = str(work or scope)
                    jobs.setdefault(scope, Job(work))
                    if not active or kind == "scope_change":
                        if active != scope and kind == "scope_change" and resolve_job_money(jobs[active].money).amount_paid_inr:
                            reasons.append(f"Call {call.call_id}: payment from earlier scope may need reconciliation")
                        if active != scope and kind == "scope_change":
                            superseded.add(active)
                        active = scope
                job = jobs.setdefault(scope, Job(inferred))
                job.facts.append((call, fact))
                if kind in _MONEY:
                    if kind in _CONFIRMED_MONEY and not declared and sum(bool(key) for key in jobs) > 1:
                        reasons.append(f"Call {call.call_id}: {kind} does not identify which job it covers")
                        continue
                    _apply_money(job, call, fact, reasons)
                elif kind in _JOB_EVENTS:
                    if kind != "revision_requested" or job.event != "revision_started":
                        job.event = kind
                elif kind.startswith("callback_"):
                    _apply_callback(pending, call, fact, scope, reasons)
                elif kind == "objection":
                    objection = detail
                elif kind == "uncertainty":
                    reasons.append(f"Call {call.call_id}: {detail}")
        if calls and not quality:
            reasons.append("Call 1 quality could not be established from an unambiguous Asha extraction")
        callback = pending[-1] if pending else None
        job = jobs[active]
        money = resolve_job_money(job.money)
        reasons.extend(money.review_reasons)
        status = _status(job, money, quality, callback)
        closed = status in {LeadStatus.CLOSED_JUNK, LeadStatus.CLOSED_LOST}
        if not closed and (money.price_agreed_inr is not None or job.event):
            reasons.extend(reason for _, reason in material_open_questions(job, requirement_fields(job)))
        if not closed and not job.work_type and (money.price_agreed_inr is not None or job.event):
            reasons.append("Work type is unresolved for the evidenced job")
        if closed:
            owner = NextStepOwner.NONE
        elif callback:
            owner = callback.owner
        elif status in {LeadStatus.PAID_IN_DEVELOPMENT, LeadStatus.ADVANCE_PAID, LeadStatus.REVISION_IN_PROGRESS} or job.event == "revision_requested":
            owner = NextStepOwner.DEVELOPER
        elif status in {LeadStatus.NEW, LeadStatus.QUOTED, LeadStatus.WAITING_PAYMENT, LeadStatus.ON_HOLD}:
            owner = NextStepOwner.SALES
        else:
            owner = NextStepOwner.NONE
        row = {
            "lead_id": lead_id,
            "name": lead.name,
            "phone": lead.phone,
            "quality_after_call1": quality,
            "work_type": "" if status == LeadStatus.CLOSED_JUNK else job.work_type,
            "latest_status": status,
            "call_summaries": "\n".join(summaries),
            "main_objection": objection,
            "next_callback": callback.timestamp if callback and not closed else "",
            "next_step_owner": owner,
            "price_agreed_inr": money.price_agreed_inr,
            "amount_paid_inr": money.amount_paid_inr,
            "needs_human": "yes" if reasons else "no",
            "needs_human_reason": "; ".join(dict.fromkeys(reasons)),
        }
        others = tuple(dict.fromkeys(
            candidate.work_type for key, candidate in jobs.items()
            if key != active and key not in superseded and candidate.work_type and candidate.event != "closed"
            and any(fact["kind"] == "job_scope" for _, fact in candidate.facts)
            and any(fact["kind"] == "callback_requested" for _, fact in candidate.facts)
        ))
        resolved.append(ResolvedLead(lead, row, job, others, has_missing_extraction))
    return resolved


def build_lead_rows(batch: Batch, run: ExtractionRun) -> list[dict]:
    return [item.row for item in resolve_leads(batch, run)]


def write_lead_sheet(batch: Batch, run: ExtractionRun, template: Path, output: Path) -> None:
    with template.open(encoding="utf-8-sig", newline="") as file:
        if tuple(next(csv.reader(file), ())) != COLUMNS:
            raise ValueError("Unexpected lead-sheet template columns")
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(build_lead_rows(batch, run))
    write_report(output, buffer.getvalue())


def write_report(output: Path, text: str) -> None:
    content = text.encode("utf-8")
    if output.exists() and output.read_bytes() == content:
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(content)
        temporary.replace(output)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-dir", type=Path, default=Path("data/batch-afternoon"))
    parser.add_argument("--cache-dir", type=Path, default=Path("cache/gemini"))
    parser.add_argument("--output", type=Path, default=Path("out/lead_sheet.csv"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    try:
        batch = load_batch(args.batch_dir)
        calls = (call for history in batch.calls_by_lead.values() for call in history)
        run = extract_calls(calls, args.cache_dir)
        run = apply_review(batch, run, args.batch_dir / "fact_review.json")
        write_lead_sheet(batch, run, args.batch_dir / "lead_sheet_template.csv", args.output)
    except (OSError, ValueError, MissingGeminiKey) as error:
        logging.error("%s", error)
        return 1
    return int(bool(run.failures))


if __name__ == "__main__":
    raise SystemExit(main())
