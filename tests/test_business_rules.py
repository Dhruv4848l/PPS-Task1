import pytest

from business_rules import (
    PRICE_RANGES_INR,
    CallOneFacts,
    LeadQuality,
    LeadStatus,
    MoneyEvidence,
    MoneyEvidenceKind,
    NextStepOwner,
    WorkType,
    budget_fits_price_list,
    classify_work_type,
    rate_call_one,
    resolve_job_money,
)


@pytest.mark.parametrize(
    ("work_type", "bounds"),
    [
        (WorkType.INDICATOR, (5000, 8000)),
        (WorkType.STRATEGY, (8000, 12000)),
        (WorkType.SCREENER, (6000, 10000)),
        (WorkType.CONVERSION, (3000, 6000)),
        (WorkType.FIX, (1500, 3000)),
    ],
)
def test_price_ranges_and_inclusive_budget_bounds(work_type, bounds):
    assert PRICE_RANGES_INR[work_type] == bounds
    low, high = bounds
    assert budget_fits_price_list(CallOneFacts(work_type=work_type, budget_inr=low))
    assert budget_fits_price_list(CallOneFacts(work_type=work_type, budget_inr=high))
    assert not budget_fits_price_list(CallOneFacts(work_type=work_type, budget_inr=low - 1))
    assert not budget_fits_price_list(CallOneFacts(work_type=work_type, budget_inr=high + 1))
    assert budget_fits_price_list(
        CallOneFacts(work_type=work_type, budget_inr=high + 1, budget_is_ceiling=True)
    )


@pytest.mark.parametrize(
    ("scope", "expected"),
    [
        ({"chart_indicator": True}, WorkType.INDICATOR),
        ({"chart_indicator": True, "backtest": True}, WorkType.STRATEGY),
        ({"chart_indicator": True, "multi_symbol_scan": True}, WorkType.SCREENER),
        ({"conversion_to_pine": True, "backtest": True}, WorkType.CONVERSION),
        ({"fix_existing_code": True}, WorkType.FIX),
        ({"conversion_to_pine": True, "multi_symbol_scan": True}, None),
        ({}, None),
    ],
)
def test_work_type_from_one_job_scope(scope, expected):
    assert classify_work_type(**scope) == expected


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        pytest.param(
            CallOneFacts(wants_guaranteed_profit=True, wants_tips=True, budget_inr=800),
            LeadQuality.JUNK,
            id="lucky",
        ),
        pytest.param(
            CallOneFacts(
                work_type=WorkType.INDICATOR, rules_clear=True, budget_inr=5500,
                budget_is_ceiling=True,
            ),
            LeadQuality.WARM,
            id="kavya",
        ),
        pytest.param(
            CallOneFacts(work_type=WorkType.CONVERSION, budget_inr=4500, deadline_given=True),
            LeadQuality.WARM,
            id="rahul-source-file-only",
        ),
        pytest.param(CallOneFacts(work_type=WorkType.FIX), LeadQuality.COLD, id="meera"),
        pytest.param(
            CallOneFacts(
                work_type=WorkType.INDICATOR, rules_clear=True, budget_inr=6500,
                deadline_given=True,
            ),
            LeadQuality.HOT,
            id="vikram",
        ),
        pytest.param(
            CallOneFacts(
                work_type=WorkType.SCREENER, rules_clear=True, budget_inr=7500,
                budget_is_ceiling=True, deadline_given=True,
            ),
            LeadQuality.HOT,
            id="faisal",
        ),
    ],
)
def test_batch_call_one_quality_from_transcript_facts(facts, expected):
    assert rate_call_one(facts) == expected


@pytest.mark.parametrize(
    "disqualifier", ["wants_guaranteed_profit", "wants_tips", "out_of_scope"]
)
def test_each_junk_disqualifier_overrides_hot_criteria(disqualifier):
    facts = CallOneFacts(
        work_type=WorkType.INDICATOR, rules_clear=True, budget_inr=6500,
        deadline_given=True, **{disqualifier: True},
    )
    assert rate_call_one(facts) == LeadQuality.JUNK


def test_low_budget_distinguishes_global_minimum_from_work_type_minimum():
    assert rate_call_one(CallOneFacts(budget_inr=1499)) == LeadQuality.JUNK
    assert rate_call_one(CallOneFacts(work_type=WorkType.INDICATOR, budget_inr=1500)) == LeadQuality.COLD


def test_output_status_and_owner_vocabularies():
    assert {item.value for item in LeadStatus} == {
        "new", "call_back", "quoted", "waiting_payment", "advance_paid",
        "paid_in_development", "delivered", "revision_in_progress", "on_hold",
        "closed_junk", "closed_lost",
    }
    assert {item.value for item in NextStepOwner} == {"sales", "developer", "none"}
    with pytest.raises(ValueError):
        LeadStatus("paid")
    with pytest.raises(ValueError):
        NextStepOwner("client")


def test_budgets_quotes_and_counteroffers_do_not_establish_an_agreed_price():
    money = resolve_job_money([
        MoneyEvidence(MoneyEvidenceKind.BUDGET, 5500, "8403"),
        MoneyEvidence(MoneyEvidenceKind.QUOTE, 7000, "6010"),
        MoneyEvidence(MoneyEvidenceKind.COUNTEROFFER, 3500, "6010"),
    ])
    assert money.price_agreed_inr is None
    assert money.amount_paid_inr == 0
    assert not money.has_required_advance


def test_customer_promise_and_sent_claim_do_not_count_as_paid():
    money = resolve_job_money([
        MoneyEvidence(MoneyEvidenceKind.ACCEPTED_PRICE, 2500, "3820"),
        MoneyEvidence(MoneyEvidenceKind.PAYMENT_PROMISE, 2500, "3820"),
        MoneyEvidence(MoneyEvidenceKind.CUSTOMER_SENT_CLAIM, 2500, "example-follow-up"),
    ])
    assert money.price_agreed_inr == 2500
    assert money.amount_paid_inr == 0
    assert not money.has_required_advance


def test_confirmed_advance_and_later_quotes_preserve_accepted_amount():
    money = resolve_job_money([
        MoneyEvidence(MoneyEvidenceKind.QUOTE, 11000, "8716"),
        MoneyEvidence(MoneyEvidenceKind.ACCEPTED_PRICE, 10000, "8716"),
        MoneyEvidence(MoneyEvidenceKind.CUSTOMER_SENT_CLAIM, 5000, "8716"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_RECEIPT, 5000, "8716", "advance"),
        MoneyEvidence(MoneyEvidenceKind.QUOTE, 11000, "example-follow-up"),
    ])
    assert money.price_agreed_inr == 10000
    assert money.amount_paid_inr == 5000
    assert money.has_required_advance
    assert not money.review_reasons


def test_repeat_receipt_and_cumulative_total_are_deduplicated():
    money = resolve_job_money([
        MoneyEvidence(MoneyEvidenceKind.ACCEPTED_PRICE, 10000, "1"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_RECEIPT, 5000, "2", "advance"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_TOTAL, 10000, "3"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_RECEIPT, 5000, "4", "advance"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_TOTAL, 10000, "4"),
    ])
    assert money.amount_paid_inr == 10000
    assert not money.review_reasons


def test_later_accepted_price_and_distinct_equal_installments():
    money = resolve_job_money([
        MoneyEvidence(MoneyEvidenceKind.ACCEPTED_PRICE, 6000, "1"),
        MoneyEvidence(MoneyEvidenceKind.ACCEPTED_PRICE, 5000, "2"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_RECEIPT, 2500, "2", "advance"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_RECEIPT, 2500, "3", "balance"),
    ])
    assert money.price_agreed_inr == 5000
    assert money.amount_paid_inr == 5000


def test_conflicting_receipt_and_lower_cumulative_total_require_review():
    money = resolve_job_money([
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_RECEIPT, 5000, "1", "advance"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_RECEIPT, 5100, "2", "advance"),
        MoneyEvidence(MoneyEvidenceKind.CONFIRMED_TOTAL, 4500, "3"),
    ])
    assert money.amount_paid_inr == 5000
    assert len(money.review_reasons) == 2
    assert "Calls 1 and 2" in money.review_reasons[0]
    assert "Call 3" in money.review_reasons[1]


@pytest.mark.parametrize("invalid", [-1, 5000.0, True, "5000"])
def test_money_requires_whole_inr(invalid):
    with pytest.raises(ValueError, match="whole number"):
        MoneyEvidence(MoneyEvidenceKind.QUOTE, invalid, "1")
