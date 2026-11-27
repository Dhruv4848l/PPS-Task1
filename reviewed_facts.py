"""Apply transcript-bound audit corrections without modifying the live cache."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

from call_parser import Batch
from gemini_extraction import ExtractionRun, _validate


def apply_review(batch: Batch, run: ExtractionRun, path: Path) -> ExtractionRun:
    if not path.is_file():
        return run
    review = json.loads(path.read_text(encoding="utf-8"))
    responses = dict(run.facts_by_call)
    for calls in batch.calls_by_lead.values():
        for call in calls:
            entry = review.get(call.call_id)
            if entry is None or call.call_id not in responses:
                continue
            lines = call.transcript.splitlines()
            digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
            if digest != entry["transcript_sha256"]:
                raise ValueError(f"Call {call.call_id}: transcript changed since fact review")

            aliases = {name.casefold().replace("_", " "): value for name, value in entry.get("aliases", {}).items()}

            def scope_for(fact):
                scope = fact["scope"]
                default = entry.get("scope", scope)
                if not scope or not aliases:
                    return default
                # A reviewed call can mention multiple jobs. Leave unrecognized explicit
                # labels for the reducer rather than charging them to the default job.
                return aliases.get(scope.casefold().replace("_", " "), scope)

            original = responses[call.call_id]
            facts = [{**fact, "scope": scope_for(fact)} for fact in original["facts"]
                     if fact["kind"] not in entry.get("replace", ())]
            for correction in entry.get("facts", ()):
                indexes = correction["lines"]
                if not indexes or any(type(n) is not int or not 1 <= n <= len(lines) for n in indexes):
                    raise ValueError(f"Call {call.call_id}: invalid reviewed evidence line number")
                facts.append({
                    "kind": correction["kind"], "detail": correction["detail"],
                    "scope": correction.get("scope", entry.get("scope")),
                    "amount_inr": correction.get("amount_inr"),
                    "evidence": [{"call_id": call.call_id, "line_number": n, "line": lines[n - 1]} for n in indexes],
                })
            responses[call.call_id] = _validate(call, {**original, "facts": facts})
    return replace(run, facts_by_call=responses)
