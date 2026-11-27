"""Render and verify developer handoffs from the same jobs as the lead sheet."""

import argparse
import logging
import re
from pathlib import Path

from business_rules import LeadStatus, WorkType
from call_parser import Batch, Call, load_batch
from gemini_extraction import ExtractionRun, MissingGeminiKey, extract_calls
from lead_sheet import REQUIREMENT_FIELDS, ResolvedLead, material_open_questions, requirement_fields, resolve_leads, write_report
from reviewed_facts import apply_review


HEADINGS = ("Client summary", "Work type", "Requirements", "Key lines from the calls", "Open questions")
FIELDS = (*REQUIREMENT_FIELDS, "Price agreed / paid")
_QUOTE = re.compile(r'^- "(.+)" \(([^()\s]+)\)$')
_ELIGIBLE = {
    LeadStatus.WAITING_PAYMENT, LeadStatus.ADVANCE_PAID, LeadStatus.PAID_IN_DEVELOPMENT,
    LeadStatus.DELIVERED, LeadStatus.REVISION_IN_PROGRESS,
}
_QUOTABLE = {
    "quote", "requirement", "deadline", "scope_change", "agreed_price", "receipt_confirmed",
    "paid_total_confirmed", "delivery_promised", "delivered", "revision_started",
    "revision_delivered", "development_started",
}


def verify_pack_quotes(pack: str, lead_id: str, calls_by_id: dict[str, Call]) -> None:
    """Reject changed, partial, misattributed, or cross-lead quotes before writing."""
    marker = f"\n## {HEADINGS[3]}\n"
    ending = f"\n## {HEADINGS[4]}\n"
    _, found, remainder = pack.partition(marker)
    section, end, _ = remainder.partition(ending)
    if not (found and end and section.strip()):
        raise ValueError(f"{lead_id}: missing key lines from the calls")
    for entry in section.strip("\n").splitlines():
        match = _QUOTE.fullmatch(entry)
        if not match:
            raise ValueError(f"{lead_id}: invalid quote format")
        line, call_id = match.groups()
        source = calls_by_id.get(call_id)
        if source is None or source.lead_id != lead_id:
            raise ValueError(f"{lead_id}: quote cites an unknown or different lead's call ({call_id})")
        if line not in source.transcript.splitlines() or not line.strip():
            raise ValueError(f"{lead_id}: quote is not a complete verbatim line from call {call_id}")


def _open_questions(item: ResolvedLead, fields: dict[str, dict[str, str]]) -> list[str]:
    work = item.job.work_type
    rules = fields["Rules"]
    questions = [question for question, _ in material_open_questions(item.job, fields)]
    if work is WorkType.STRATEGY:
        for topic, question in (
            ("profit target", "Is a separate take-profit target required?"),
            ("short entries", "Should the strategy also open short positions?"),
        ):
            if topic not in rules and topic not in fields[FIELDS[3]]:
                questions.append(question)
    elif work is WorkType.CONVERSION and any("trailing stop" in value.casefold() for value in rules.values()) and "trailing stop settings" not in rules:
        questions.append("What distance, activation threshold, and step should the trailing stop use?")
    elif work is WorkType.FIX:
        if "source file" not in rules:
            questions.append("Where is the client's current Pine script file?")
        if "affected alerts" not in fields["Alerts"]:
            questions.append("Which named alerts should get the candle-close and price-message changes?")
    elif work is WorkType.SCREENER:
        if "last group" not in rules:
            questions.append("How should the fourth group of 30 symbols be populated and displayed?")
    questions.extend(
        " ".join(fact["detail"].split())
        for _, fact in item.job.facts
        if fact["kind"] == "uncertainty" and fact["detail"].rstrip().endswith("?")
    )
    return list(dict.fromkeys(questions))


def _render(item: ResolvedLead, calls_by_id: dict[str, Call]) -> str:
    row, lead = item.row, item.lead
    requirements = requirement_fields(item.job)
    state = {
        LeadStatus.WAITING_PAYMENT: "The price is agreed and payment is pending. Begin work after the required advance is received.",
        LeadStatus.ADVANCE_PAID: "The required advance has been confirmed.",
        LeadStatus.PAID_IN_DEVELOPMENT: "Payment is confirmed and development is underway.",
        LeadStatus.DELIVERED: "Delivery is confirmed.",
        LeadStatus.REVISION_IN_PROGRESS: "A revision is in progress.",
    }.get(row["latest_status"], "A job is confirmed and needs follow-up.")
    scope = next((" ".join(fact["detail"].split()) for _, fact in reversed(item.job.facts)
                  if fact["kind"] in {"job_scope", "scope_change"}), str(item.job.work_type))
    summary = f"{lead.name} commissioned this work. {scope.rstrip('.')}. {state}"
    if item.other_work_types:
        summary += f" A separate {' and '.join(item.other_work_types)} opportunity remains for future discussion."
    if item.has_missing_extraction:
        summary += " Some calls are awaiting extraction. Check the lead sheet review reasons before relying on this pack."
    agreed = row["price_agreed_inr"]
    agreed_text = f"INR {agreed}" if agreed is not None else "Unconfirmed"
    quoted = set()
    for call, fact in item.job.facts:
        if fact["kind"] in _QUOTABLE:
            for evidence in fact["evidence"]:
                source = calls_by_id.get(evidence["call_id"])
                number = evidence["line_number"]
                lines = source.transcript.splitlines() if source else []
                if source != call or type(number) is not int or not 1 <= number <= len(lines) or lines[number - 1] != evidence["line"]:
                    raise ValueError(f"{lead.lead_id}: invalid quote evidence attached to call {call.call_id}")
                quoted.add((call.date_time, call.call_id, number, lines[number - 1]))
    questions = _open_questions(item, requirements)
    lines = [f"# Developer handoff: {lead.lead_id} {lead.name}", "",
             f"## {HEADINGS[0]}", summary, "", f"## {HEADINGS[1]}", str(item.job.work_type),
             "", f"## {HEADINGS[2]}"]
    for field, values in requirements.items():
        lines.append(f"- {field}: {'; '.join(values.values()) or 'Unspecified in the calls'}")
    lines.extend([f"- {FIELDS[-1]}: {agreed_text} / INR {row['amount_paid_inr']} confirmed", "", f"## {HEADINGS[3]}"])
    lines.extend(f'- "{line}" ({call_id})' for _, call_id, _, line in sorted(quoted))
    lines.extend(["", f"## {HEADINGS[4]}"])
    lines.extend(f"- {question}" for question in questions or ["No open questions recorded."])
    pack = "\n".join(lines) + "\n"
    verify_pack_quotes(pack, lead.lead_id, calls_by_id)
    return pack


def write_handoffs(batch: Batch, run: ExtractionRun, template: Path, output_dir: Path) -> tuple[Path, ...]:
    template_lines = template.read_text(encoding="utf-8-sig").splitlines()
    headings = tuple(line[3:] for line in template_lines if line.startswith("## "))
    fields = tuple(line[2:-1] for line in template_lines if line.startswith("- ") and line.endswith(":"))
    if not template_lines or template_lines[0] != "# Developer handoff: <lead_id> <name>" or headings != HEADINGS or fields != FIELDS:
        raise ValueError("Unexpected handoff template title, headings or fields")
    calls_by_id = {call.call_id: call for history in batch.calls_by_lead.values() for call in history}
    rendered = {}
    obsolete = []
    for item in resolve_leads(batch, run):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", item.lead.lead_id):
            raise ValueError("Lead ID is unsafe for a handoff filename")
        path = output_dir / f"{item.lead.lead_id}.md"
        status = item.row["latest_status"]
        has_committed_job = status in _ELIGIBLE or (
            status == LeadStatus.ON_HOLD and item.row["price_agreed_inr"] is not None
        )
        if item.job.work_type and has_committed_job and not (item.has_missing_extraction and path.exists()):
            rendered[path] = _render(item, calls_by_id)
        elif not has_committed_job and not item.has_missing_extraction and path.is_file():
            with path.open(encoding="utf-8") as existing:
                if existing.readline().rstrip("\n") == f"# Developer handoff: {item.lead.lead_id} {item.lead.name}":
                    obsolete.append(path)
    for path, pack in rendered.items():
        write_report(path, pack)
    for path in obsolete:
        path.unlink(missing_ok=True)
    return tuple(rendered)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-dir", type=Path, default=Path("data/batch-afternoon"))
    parser.add_argument("--cache-dir", type=Path, default=Path("cache/gemini"))
    parser.add_argument("--output-dir", type=Path, default=Path("out/handoff"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    try:
        batch = load_batch(args.batch_dir)
        run = extract_calls((call for calls in batch.calls_by_lead.values() for call in calls), args.cache_dir)
        run = apply_review(batch, run, args.batch_dir / "fact_review.json")
        written = write_handoffs(batch, run, args.batch_dir / "handoff_template.md", args.output_dir)
    except (OSError, ValueError, MissingGeminiKey) as error:
        logging.error("%s", error)
        return 1
    print(f"Prepared {len(written)} handoff packs")
    return int(bool(run.failures))


if __name__ == "__main__":
    raise SystemExit(main())
