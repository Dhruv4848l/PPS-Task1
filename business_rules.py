"""Deterministic rules for the Task 1 afternoon batch."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class WorkType(StrEnum):
    INDICATOR = "Indicator"
    STRATEGY = "Strategy/backtest"
    SCREENER = "Screener/scanner"
    CONVERSION = "Conversion"
    FIX = "Fix or change to existing code"


PRICE_RANGES_INR = {
    WorkType.INDICATOR: (5000, 8000),
    WorkType.STRATEGY: (8000, 12000),
    WorkType.SCREENER: (6000, 10000),
    WorkType.CONVERSION: (3000, 6000),
    WorkType.FIX: (1500, 3000),
}
MINIMUM_JOB_PRICE_INR = 1500
ADVANCE_PERCENT = 50
FREE_REVISION_COUNT = 2
FREE_REVISION_DAYS = 7
LATER_REVISION_PRICE_INR = 500


class LeadStatus(StrEnum):
    NEW = "new"
    CALL_BACK = "call_back"
    QUOTED = "quoted"
    WAITING_PAYMENT = "waiting_payment"
    ADVANCE_PAID = "advance_paid"
    PAID_IN_DEVELOPMENT = "paid_in_development"
    DELIVERED = "delivered"
    REVISION_IN_PROGRESS = "revision_in_progress"
    ON_HOLD = "on_hold"
    CLOSED_JUNK = "closed_junk"
    CLOSED_LOST = "closed_lost"


class NextStepOwner(StrEnum):
    SALES = "sales"
    DEVELOPER = "developer"
    NONE = "none"


class LeadQuality(StrEnum):
    HOT = "Hot"
    WARM = "Warm"
    COLD = "Cold"
    JUNK = "Junk"


def classify_work_type(
    *,
    chart_indicator: bool = False,
    backtest: bool = False,
    multi_symbol_scan: bool = False,
    conversion_to_pine: bool = False,
    fix_existing_code: bool = False,
) -> WorkType | None:
    """Classify one job from scope facts. Conflicting primary scopes need review."""
    primary_scopes = [
        work_type
        for present, work_type in (
            (multi_symbol_scan, WorkType.SCREENER),
            (conversion_to_pine, WorkType.CONVERSION),
            (fix_existing_code, WorkType.FIX),
        )
        if present
    ]
    if len(primary_scopes) > 1:
        return None
    if primary_scopes:
        return primary_scopes[0]
    if backtest:
        return WorkType.STRATEGY
    if chart_indicator:
        return WorkType.INDICATOR
    return None


def require_whole_inr(amount: int) -> None:
    if type(amount) is not int or amount < 0:
        raise ValueError("INR amount must be a non-negative whole number")


@dataclass(frozen=True)
class CallOneFacts:
    """Quality evidence from the first transcript, after separating job scopes."""

    work_type: WorkType | None = None
    rules_clear: bool = False
    budget_inr: int | None = None
    budget_is_ceiling: bool = False
    deadline_given: bool = False
    wants_guaranteed_profit: bool = False
    wants_tips: bool = False
    out_of_scope: bool = False

    def __post_init__(self) -> None:
        if self.budget_inr is not None:
            require_whole_inr(self.budget_inr)


def budget_fits_price_list(facts: CallOneFacts) -> bool:
    if facts.work_type is None or facts.budget_inr is None:
        return False
    low, high = PRICE_RANGES_INR[facts.work_type]
    if facts.budget_is_ceiling:
        return low <= facts.budget_inr
    return low <= facts.budget_inr <= high


def rate_call_one(facts: CallOneFacts) -> LeadQuality:
    below_minimum = (
        facts.budget_inr is not None and facts.budget_inr < MINIMUM_JOB_PRICE_INR
    )
    if facts.wants_guaranteed_profit or facts.wants_tips or facts.out_of_scope or below_minimum:
        return LeadQuality.JUNK
    criteria_met = sum((facts.rules_clear, budget_fits_price_list(facts), facts.deadline_given))
    if criteria_met == 3:
        return LeadQuality.HOT
    if criteria_met == 2:
        return LeadQuality.WARM
    return LeadQuality.COLD


class MoneyEvidenceKind(StrEnum):
    BUDGET = "budget"
    QUOTE = "quote"
    COUNTEROFFER = "counteroffer"
    ACCEPTED_PRICE = "accepted_price"
    PAYMENT_PROMISE = "payment_promise"
    CUSTOMER_SENT_CLAIM = "customer_sent_claim"
    CONFIRMED_RECEIPT = "confirmed_receipt"
    CONFIRMED_TOTAL = "confirmed_total"


@dataclass(frozen=True)
class MoneyEvidence:
    kind: MoneyEvidenceKind
    amount_inr: int
    call_id: str
    receipt_id: str | None = None

    def __post_init__(self) -> None:
        require_whole_inr(self.amount_inr)
        if not self.call_id.strip():
            raise ValueError("Money evidence must identify its source call")
        if self.kind is MoneyEvidenceKind.CONFIRMED_RECEIPT and not self.receipt_id:
            raise ValueError("A confirmed installment must have a stable receipt ID")


@dataclass(frozen=True)
class JobMoney:
    price_agreed_inr: int | None
    amount_paid_inr: int
    review_reasons: tuple[str, ...]

    @property
    def has_required_advance(self) -> bool:
        return (
            self.price_agreed_inr is not None
            and self.amount_paid_inr * 100 >= self.price_agreed_inr * ADVANCE_PERCENT
        )


def resolve_job_money(evidence: Iterable[MoneyEvidence]) -> JobMoney:
    """Reduce chronological evidence for one job and its current scope.

    An accepted price records mutual agreement. Receipt and total evidence must
    come from staff confirmation. A confirmed total includes earlier receipts;
    repeated mentions of an installment use the same receipt ID.
    """
    price_agreed = None
    amount_paid = 0
    receipts: dict[str, MoneyEvidence] = {}
    review_reasons = []

    for item in evidence:
        if item.kind is MoneyEvidenceKind.ACCEPTED_PRICE:
            price_agreed = item.amount_inr
        elif item.kind is MoneyEvidenceKind.CONFIRMED_RECEIPT:
            previous = receipts.get(item.receipt_id)
            if previous is None:
                receipts[item.receipt_id] = item
                amount_paid += item.amount_inr
            elif previous.amount_inr != item.amount_inr:
                review_reasons.append(
                    f"Calls {previous.call_id} and {item.call_id} disagree on receipt {item.receipt_id}"
                )
        elif item.kind is MoneyEvidenceKind.CONFIRMED_TOTAL:
            if item.amount_inr < amount_paid:
                review_reasons.append(
                    f"Call {item.call_id} confirms a total below earlier confirmed payments"
                )
            else:
                amount_paid = item.amount_inr

    return JobMoney(price_agreed, amount_paid, tuple(review_reasons))
