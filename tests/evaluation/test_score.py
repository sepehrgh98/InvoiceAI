"""Tests for evaluation/score.py, with hand-built invoices. No API calls."""

from datetime import date
from decimal import Decimal

from fakes import atlas_reply, found

from evaluation.answer_key import AnswerKey, LineItemKey, TaxKey
from evaluation.score import Outcome, score_document, score_field, score_reading
from invoiceai.core.decide import decide
from invoiceai.core.normalize import normalize_invoice
from invoiceai.models import Confidence, Field, Invoice, Issue, State, Status

MISSING = {"raw": None, "state": "missing"}
UNREADABLE = {"raw": None, "state": "unreadable"}


def atlas_key(**changes) -> AnswerKey:
    """The correct answer for the Atlas fake reply (tests/fakes.py)."""
    data = dict(
        file="atlas.png",
        expected_status=Status.APPROVED,
        vendor_name="Atlas Office Supply Co.",
        invoice_number="AOS-77109",
        invoice_date=date(2026, 7, 22),
        due_date=None,
        currency="USD",
        subtotal=Decimal("1450.00"),
        taxes=[TaxKey(label="Sales tax", rate=Decimal("8.25"), amount=Decimal("119.63"))],
        total=Decimal("1569.63"),
        line_items=[
            LineItemKey(item_code="ST-240", description="Ergonomic task chair", quantity=Decimal("5"),
                        unit_price=Decimal("180.00"), amount=Decimal("900.00")),
            LineItemKey(item_code="DS-118", description="Height-adjustable desk stand", quantity=Decimal("2"),
                        unit_price=Decimal("210.00"), amount=Decimal("420.00")),
            LineItemKey(item_code="CB-025", description="USB-C cable bundle", quantity=Decimal("5"),
                        unit_price=Decimal("26.00"), amount=Decimal("130.00")),
        ],
    )
    data.update(changes)
    return AnswerKey(**data)


def output(reply: dict, issues: list[Issue] | None = None) -> Invoice:
    """A pipeline output: the reply normalized, then decided (approved if there are no issues)."""
    return decide(normalize_invoice(Invoice.model_validate(reply)), issues or [])


def outcomes(score) -> dict[str, Outcome]:
    return {field.path: field.outcome for field in score.fields}


# --- score_field -------------------------------------------------------------


def field(value=None, state=State.FOUND, confidence=Confidence.HIGH, raw="x") -> Field:
    return Field(raw=raw, state=state, value=value, confidence=confidence)


def test_same_value_is_right():
    assert score_field(field(Decimal("1450.00")), Decimal("1450")) is Outcome.RIGHT


def test_text_ignores_case_spaces_and_punctuation():
    assert score_field(field("ATLAS  OFFICE SUPPLY CO"), "Atlas Office Supply Co.") is Outcome.RIGHT


def test_different_value_is_wrong():
    assert score_field(field(Decimal("1579.63")), Decimal("1569.63")) is Outcome.WRONG


def test_value_the_invoice_does_not_have_is_wrong():
    assert score_field(field(date(2026, 8, 21)), None) is Outcome.WRONG


def test_missing_on_both_sides_is_right():
    assert score_field(field(state=State.MISSING, raw=None), None) is Outcome.RIGHT


def test_missing_a_value_that_is_printed_is_wrong():
    assert score_field(field(state=State.MISSING, raw=None), date(2026, 8, 21)) is Outcome.WRONG


def test_low_confidence_missing_is_sent_to_human():
    low = field(state=State.MISSING, raw=None, confidence=Confidence.LOW)
    assert score_field(low, date(2026, 8, 21)) is Outcome.SENT_TO_HUMAN


def test_unclear_value_is_sent_to_human():
    # "03/04/2026" is found but cannot be converted, so the value stays empty.
    assert score_field(field(None, raw="03/04/2026"), date(2026, 4, 3)) is Outcome.SENT_TO_HUMAN


def test_unreadable_is_sent_to_human():
    assert score_field(field(state=State.UNREADABLE, raw=None), Decimal("1")) is Outcome.SENT_TO_HUMAN


# --- score_document ----------------------------------------------------------


def test_perfect_output_is_all_right_and_not_positive():
    score = score_document(output(atlas_reply()), atlas_key())

    assert set(outcomes(score).values()) == {Outcome.RIGHT}
    assert len(score.fields) == 7 + 3 + 3 * 5
    assert (score.key_rows, score.output_rows, score.correct_rows) == (3, 3, 3)
    assert not score.positive
    assert not score.flagged
    assert not score.approved_but_wrong


def test_wrong_value_approved_is_approved_but_wrong():
    score = score_document(output(atlas_reply(invoice_number=found("AOS-77190"))), atlas_key())

    assert outcomes(score)["invoice_number"] is Outcome.WRONG
    assert score.count(Outcome.WRONG) == 1
    assert score.positive
    assert score.approved_but_wrong


def test_wrong_value_flagged_is_caught():
    wrong = output(atlas_reply(total=found("$1,579.63")), [Issue(field="total", reason="does not add up")])

    score = score_document(wrong, atlas_key())

    assert score.positive and score.flagged
    assert not score.approved_but_wrong


def test_broken_invoice_approved_is_approved_but_wrong_even_if_read_right():
    score = score_document(output(atlas_reply()), atlas_key(expected_status=Status.NEEDS_REVIEW))

    assert score.count(Outcome.WRONG) == 0
    assert score.positive
    assert score.approved_but_wrong


def test_clean_invoice_flagged_is_a_false_alarm():
    score = score_document(output(atlas_reply(), [Issue(field="file", reason="test")]), atlas_key())

    assert score.flagged and not score.positive


def test_extra_row_is_wrong():
    key = atlas_key(line_items=atlas_key().line_items[:2])

    score = score_document(output(atlas_reply()), key)

    assert {outcomes(score)[f"line_items[2].{name}"] for name in ("description", "amount")} == {Outcome.WRONG}
    assert (score.key_rows, score.output_rows, score.correct_rows) == (2, 3, 2)


def test_missing_row_is_wrong():
    reply = atlas_reply()
    reply["line_items"] = {"state": "found", "items": reply["line_items"]["items"][:2]}

    score = score_document(output(reply), atlas_key())

    assert outcomes(score)["line_items[2].amount"] is Outcome.WRONG
    assert score.fields[-1].actual is None
    assert (score.key_rows, score.output_rows, score.correct_rows) == (3, 2, 2)


def test_one_wrong_field_makes_the_row_not_correct():
    reply = atlas_reply()
    reply["line_items"]["items"][0]["quantity"] = found("6")

    score = score_document(output(reply), atlas_key())

    assert score.correct_rows == 2


def test_unreadable_list_is_sent_to_human():
    reply = atlas_reply(line_items={"state": "unreadable", "items": []})

    score = score_document(output(reply), atlas_key())

    rows = [f for f in score.fields if f.path.startswith("line_items")]
    assert len(rows) == 15 and {f.outcome for f in rows} == {Outcome.SENT_TO_HUMAN}


def test_no_taxes_on_both_sides_has_no_tax_fields():
    reply = atlas_reply(taxes={"state": "missing", "items": []})

    score = score_document(output(reply), atlas_key(taxes=[]))

    assert not any(f.path.startswith("taxes") for f in score.fields)


# --- score_reading -----------------------------------------------------------


def test_reading_is_normalized_before_scoring():
    reading = Invoice.model_validate(atlas_reply())  # raw only, values not filled yet

    score = score_reading(reading, atlas_key())

    assert set(outcomes(score).values()) == {Outcome.RIGHT}
    assert score.status is None


def test_reading_missing_counts_as_an_answer():
    reading = Invoice.model_validate(atlas_reply(due_date=MISSING))

    score = score_reading(reading, atlas_key(due_date=date(2026, 8, 21)))

    assert outcomes(score)["due_date"] is Outcome.WRONG
