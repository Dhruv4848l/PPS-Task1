"""Deterministic callback dates for a selected scheduling phrase or clause."""

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone


IST = timezone(timedelta(hours=5, minutes=30))
WORK_START = time(10)
WORK_END = time(19)
SUNDAY = 6
WEEKDAYS = {
    name: index for index, name in enumerate(
        "monday tuesday wednesday thursday friday saturday sunday".split()
    )
}
MONTHS = {
    name: index for index, name in enumerate(
        "january february march april may june july august september october november december".split(),
        start=1,
    )
}
DAY_PARTS = {
    "morning": time(11), "subah": time(11),
    "afternoon": time(15), "dopahar": time(15),
    "evening": time(18), "shaam": time(18),
}
RELATIVE_DAYS = {
    "today": 0, "aaj": 0, "tomorrow": 1, "kal": 1,
    "day after tomorrow": 2, "parso": 2,
}

_WEEKDAY = "|".join(WEEKDAYS)
_MONTH = "|".join(MONTHS)
_DAY_PART = "|".join(DAY_PARTS)
_DAY_NUMBER = r"\d{1,2}(?:st|nd|rd|th)?"
_DATE = re.compile(
    rf"\b(?:"
    rf"(?P<first_week>first week of (?:next month|(?:(?:the )?month of )?(?:{_MONTH})(?: \d{{4}})?)"
    rf"|(?:{_MONTH})(?: \d{{4}})? ke pehle hafte(?: mein)?)"
    rf"|(?P<iso>\d{{4}}-\d{{2}}-\d{{2}})"
    rf"|(?P<named>(?:{_DAY_NUMBER} (?:{_MONTH})|(?:{_MONTH}) {_DAY_NUMBER})(?:,? \d{{4}})?)"
    rf"|(?P<dated_weekday>(?:{_WEEKDAY}) {_DAY_NUMBER}(?![\d:]| (?:am|pm|baje)\b))"
    rf"|(?P<next_week>(?:next week|agle hafte)(?: (?:on )?(?:{_WEEKDAY}))?)"
    rf"|(?P<weekday>(?:(?:next|this) )?(?:{_WEEKDAY}))"
    rf"|(?P<relative>(?:the )?day after tomorrow|tomorrow|today|aaj|kal|parso|this(?= (?:{_DAY_PART})\b))"
    rf")\b"
)
_TIME = re.compile(
    r"\b(?:at )?(?P<hour>\d{1,2}):(?P<minute>\d{1,2})\s*(?P<meridiem>am|pm)?\b"
    r"|\b(?P<short_hour>\d{1,2})\s*(?P<suffix>am|pm|baje)\b"
    r"|\bat (?P<at_hour>\d{1,2})\b"
)
_CALL = re.compile(r"\b(?:call(?:[ -]?back)?|phone|ring|live (?:review|demo)|video meeting)\b")
_MILESTONE = re.compile(
    r"\b(?:deliver(?:y|ed|s)?|send|sent|bhej\w*|updated version|first version|pay(?:ment)?)\b"
)


@dataclass(frozen=True)
class CallbackResult:
    callback_at: datetime | None = None
    review_reason: str | None = None

    @property
    def next_callback(self) -> str:
        return self.callback_at.strftime("%Y-%m-%d %H:%M") if self.callback_at else ""


def _next_month(day: date) -> date:
    return date(day.year + (day.month == 12), day.month % 12 + 1, 1)


def _resolve_date(match: re.Match[str], reference: date) -> date:
    words = match.group().replace(",", "").split()
    numbers = [int(number) for number in re.findall(r"\d+", match.group())]
    monday = reference - timedelta(days=reference.weekday())
    kind = match.lastgroup

    if kind == "iso":
        return date.fromisoformat(match.group())
    if kind == "relative":
        relative = match.group().removeprefix("the ")
        return reference + timedelta(days=RELATIVE_DAYS.get(relative, 0))
    if kind == "next_week":
        return monday + timedelta(days=7 + WEEKDAYS.get(words[-1], 0))
    if kind == "weekday":
        weekday = WEEKDAYS[words[-1]]
        if words[0] == "next":
            return monday + timedelta(days=7 + weekday)
        if words[0] == "this":
            return monday + timedelta(days=weekday)
        return reference + timedelta(days=(weekday - reference.weekday()) % 7)
    if kind == "dated_weekday":
        month = reference.replace(day=1) if numbers[0] >= reference.day else _next_month(reference)
        candidate = month.replace(day=numbers[0])
        if candidate.weekday() != WEEKDAYS[words[0]]:
            raise ValueError("weekday and day of month disagree")
        return candidate

    if match.group().endswith("next month"):
        return _next_month(reference)
    month_number = next(MONTHS[word] for word in words if word in MONTHS)
    day_number = 1 if kind == "first_week" else numbers[0]
    explicit_year = len(numbers) == (1 if kind == "first_week" else 2)
    year = numbers[-1] if explicit_year else reference.year + (month_number < reference.month)
    return date(year, month_number, day_number)


def _resolve_time(text: str) -> time:
    day_parts = {DAY_PARTS[word] for word in re.findall(rf"\b(?:{_DAY_PART})\b", text)}
    clocks = list(_TIME.finditer(text))
    named_clocks = re.findall(r"\b(?:noon|midnight)\b", text)
    if len(day_parts) > 1 or len(clocks) + len(named_clocks) > 1 or re.search(
        r"\d\s*(?:am|pm|baje)?\s*(?:-|–|or|to)\s*\d|\bbetween \d.*? and \d", text
    ):
        raise ValueError("multiple callback times were stated")
    day_part = next(iter(day_parts), None)
    if re.search(
        r"\b(?:around|about) (?:at )?\d|\b(?:sometime|later|half past|quarter past|quarter to)\b|\dish\b",
        text,
    ):
        raise ValueError("callback time is vague or unsupported")
    if named_clocks:
        if named_clocks[0] == "midnight":
            raise ValueError("callback time is outside working hours (10:00–19:00)")
        if day_part == time(11):
            raise ValueError("callback clock time conflicts with its stated time of day")
        return time(12)
    if not clocks:
        return day_part or time(11)

    clock = clocks[0]
    hour = int(clock["hour"] or clock["short_hour"] or clock["at_hour"])
    minute = int(clock["minute"] or 0)
    meridiem = clock["meridiem"] or clock["suffix"]
    if minute > 59 or hour > 23 or (meridiem in {"am", "pm"} and not 1 <= hour <= 12):
        raise ValueError("callback clock time is invalid")
    if meridiem in {"am", "pm"}:
        hours = [hour % 12 + (12 if meridiem == "pm" else 0)]
    elif hour == 0 or hour > 12 or (clock["hour"] and clock["hour"].startswith("0")):
        hours = [hour]
    else:
        hours = [hour % 12, hour % 12 + 12]

    working_times = [time(value, minute) for value in hours if WORK_START <= time(value, minute) <= WORK_END]
    if not working_times:
        raise ValueError("callback time is outside working hours (10:00–19:00)")
    if day_part is not None:
        working_times = [
            value for value in working_times
            if (value < time(12)) == (day_part == time(11))
        ]
    if len(working_times) != 1:
        raise ValueError("callback clock time conflicts with its stated time of day")
    return working_times[0]


def calculate_callback(
    call_timestamp: datetime, wording: str, *, agreed_live_review: bool = False
) -> CallbackResult:
    """Use batch-local IST and the original call as the only reference clock.

    Supply a selected callback clause or the time fragment from a callback
    exchange. Pass agreed_live_review when the transcript confirms a live review
    without explicit callback wording. An empty result with no review reason
    represents a delivery-only or payment-only milestone.
    """
    if call_timestamp.tzinfo is not None:
        call_timestamp = call_timestamp.astimezone(IST).replace(tzinfo=None)
    text = " ".join(wording.casefold().split())
    text = re.sub(r"\b([ap])\.?m\.?(?!\w)", r"\1m", text)
    if not agreed_live_review and not _CALL.search(text) and _MILESTONE.search(text):
        return CallbackResult()

    reference = call_timestamp.date()
    dates = list(_DATE.finditer(text))
    if not dates:
        return CallbackResult(review_reason="Callback date is missing or unsupported")
    if len(dates) > 1:
        return CallbackResult(review_reason="Multiple callback dates were stated")
    match = dates[0]
    before, after = text[:match.start()], text[match.end():]
    try:
        day = _resolve_date(match, reference)
    except ValueError as error:
        return CallbackResult(review_reason=f"Invalid callback date ({match.group()}): {error}")

    if re.search(r"\bafter\s*$", before) or re.match(r"\s+ke baad\b", after):
        day += timedelta(days=1)
    if day < reference:
        return CallbackResult(review_reason="Callback date is before the call date")
    if day.weekday() == SUNDAY:
        day += timedelta(days=1)
    try:
        clock_time = _resolve_time(f"{before} {after}")
    except ValueError as error:
        return CallbackResult(review_reason=str(error))
    callback_at = datetime.combine(day, clock_time)
    if callback_at < call_timestamp:
        return CallbackResult(review_reason="Callback time is earlier than the call timestamp")
    return CallbackResult(callback_at=callback_at)
