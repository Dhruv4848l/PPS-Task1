"""Load the lead roster and call history without altering transcript text."""

import csv
import hashlib
import logging
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


logger = logging.getLogger(__name__)
_CALL_FIELDS = {"call_id", "lead_id", "date_time", "caller"}
_LEAD_FIELDS = {"lead_id", "name", "phone"}
_NOTES_START = "=== VOICE AGENT AUTO NOTES ==="
_NOTES_END = "=== END NOTES ==="
_DATE_FORMAT = "%Y-%m-%d %H:%M"
_SPEAKER_LABEL = re.compile(r"^[^\W\d_][^:\r\n]{0,39}:\s+\S")


@dataclass(frozen=True)
class Lead:
    lead_id: str
    name: str
    phone: str


@dataclass(frozen=True)
class Call:
    call_id: str
    lead_id: str
    date_time: datetime
    caller: str
    transcript: str
    auto_notes: str | None
    path: Path = field(compare=False)
    source_sha256: str = field(compare=False)

    @property
    def is_asha(self) -> bool:
        return self.caller.partition("(")[0].strip().casefold() == "asha"


@dataclass(frozen=True)
class ParseIssue:
    path: Path
    reason: str
    lead_id: str | None = None


@dataclass(frozen=True)
class Batch:
    leads: dict[str, Lead]
    calls_by_lead: dict[str, tuple[Call, ...]]
    issues: tuple[ParseIssue, ...]


class CallFormatError(ValueError):
    def __init__(self, reason: str, lead_id: str | None = None):
        super().__init__(reason)
        self.lead_id = lead_id


def _report(issues: list[ParseIssue], path: Path, reason: str, lead_id: str | None = None) -> None:
    issues.append(ParseIssue(path, reason, lead_id))
    logger.warning("%s: %s", path.name, reason)


def _read_roster(path: Path, issues: list[ParseIssue]) -> dict[str, Lead]:
    leads = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        columns = reader.fieldnames or []
        if not _LEAD_FIELDS.issubset(columns) or len(columns) != len(set(columns)):
            raise ValueError(f"{path.name}: invalid roster header, expected unique lead_id, name and phone columns")

        for row in reader:
            lead_id = (row.get("lead_id") or "").strip()
            if None in row or None in row.values() or not all(row[key].strip() for key in _LEAD_FIELDS):
                _report(issues, path, f"line {reader.line_num}: malformed lead row", lead_id or None)
                continue
            if lead_id in leads:
                _report(issues, path, f"line {reader.line_num}: duplicate lead ID {lead_id}", lead_id)
                continue
            leads[lead_id] = Lead(lead_id, row["name"], row["phone"])
    return leads


def parse_call(path: Path) -> Call:
    """Read one call. The timestamp is local to the batch, and text retains its line endings."""
    source = path.read_bytes()
    lines = source.decode("utf-8-sig").splitlines(keepends=True)
    if not any(line.strip() for line in lines):
        raise CallFormatError("empty call file")

    separator = next((i for i, line in enumerate(lines) if line.strip() == "---"), None)
    header_lines = lines[:separator] if separator is not None else lines[:len(_CALL_FIELDS)]
    headers = {}
    errors = []
    for line in header_lines:
        key, colon, value = line.strip().partition(":")
        if not colon or key not in _CALL_FIELDS or not value.strip():
            errors.append(f"malformed header line {line.rstrip()!r}")
        elif key in headers:
            errors.append(f"duplicate header field {key}")
        else:
            headers[key] = value.strip()
    lead_id = headers.get("lead_id")
    if separator is None:
        errors.append("missing '---' transcript separator")
    missing = _CALL_FIELDS - headers.keys()
    if missing:
        errors.append(f"missing header fields: {', '.join(sorted(missing))}")
    if errors:
        raise CallFormatError("; ".join(errors), lead_id)

    date_text = headers["date_time"]
    try:
        date_time = datetime.strptime(date_text, _DATE_FORMAT)
    except ValueError as error:
        raise CallFormatError(f"invalid date_time {date_text!r}, expected YYYY-MM-DD HH:MM", lead_id) from error
    if date_time.strftime(_DATE_FORMAT) != date_text:
        raise CallFormatError(f"invalid date_time {date_text!r}, expected YYYY-MM-DD HH:MM", lead_id)

    body = lines[separator + 1:]
    markers = [
        (i, line.rstrip("\r\n")) for i, line in enumerate(body)
        if line.rstrip("\r\n") in {_NOTES_START, _NOTES_END}
    ]
    auto_notes = None
    if markers:
        if [label for _, label in markers] != [_NOTES_START, _NOTES_END]:
            raise CallFormatError("malformed voice-agent auto notes block", lead_id)
        start, end = (i for i, _ in markers)
        if any(line.strip() for line in body[end + 1:]):
            raise CallFormatError("unexpected text after voice-agent auto notes", lead_id)
        auto_notes = "".join(body[start + 1:end])
        body = body[:start]
    transcript = "".join(body)
    if not transcript.strip():
        raise CallFormatError("missing transcript text", lead_id)
    return Call(
        headers["call_id"], headers["lead_id"], date_time, headers["caller"], transcript,
        auto_notes, path, hashlib.sha256(source).hexdigest(),
    )


def load_batch(batch_dir: Path) -> Batch:
    """Group valid calls by roster lead and sort each history by local timestamp."""
    roster_path = batch_dir / "leads.csv"
    calls_dir = batch_dir / "calls"
    if not calls_dir.is_dir():
        raise FileNotFoundError(f"Call directory is missing: {calls_dir}")
    issues: list[ParseIssue] = []
    leads = _read_roster(roster_path, issues)

    candidates: dict[str, list[Call]] = defaultdict(list)
    for path in sorted(calls_dir.glob("*.txt")):
        try:
            call = parse_call(path)
        except CallFormatError as error:
            _report(issues, path, str(error), error.lead_id)
            continue
        except (UnicodeError, OSError) as error:
            _report(issues, path, f"cannot read call file: {error}")
            continue
        if call.lead_id not in leads:
            _report(issues, path, f"unknown lead ID {call.lead_id}", call.lead_id)
            continue
        candidates[call.call_id].append(call)

    grouped: dict[str, list[Call]] = {lead_id: [] for lead_id in leads}
    for call_id, copies in candidates.items():
        first = copies[0]
        if any(copy != first for copy in copies[1:]):
            for copy in copies:
                _report(issues, copy.path, f"conflicting duplicate call ID {call_id}", copy.lead_id)
            continue
        canonical = next((copy for copy in copies if copy.path.name == f"call_{call_id}.txt"), first)
        for copy in copies:
            if copy.path != canonical.path:
                _report(issues, copy.path, f"duplicate call ID {call_id}, matches {canonical.path.name}", copy.lead_id)
        if not any(_SPEAKER_LABEL.match(line) for line in canonical.transcript.splitlines()):
            _report(issues, canonical.path, "transcript has no speaker labels", canonical.lead_id)
        grouped[canonical.lead_id].append(canonical)

    ordered = {
        lead_id: tuple(sorted(calls, key=lambda call: (call.date_time, call.call_id)))
        for lead_id, calls in grouped.items()
    }
    for lead_id, calls in ordered.items():
        if not calls:
            _report(issues, roster_path, f"lead {lead_id} has no usable calls", lead_id)
        elif not calls[0].is_asha:
            _report(issues, calls[0].path, "earliest usable call is not Asha", lead_id)
        for previous, call in zip(calls, calls[1:]):
            if previous.date_time == call.date_time:
                _report(issues, call.path, f"timestamp tied with call {previous.call_id}", lead_id)
    return Batch(leads, ordered, tuple(issues))
