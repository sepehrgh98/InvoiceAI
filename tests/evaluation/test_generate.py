"""Tests for evaluation/dataset/generate.py and cases.py, with a fake OpenAI client. No API calls."""

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest
from test_validate import GOOD, content

from evaluation.dataset.cases import CASES, PLANTED, Case
from evaluation.dataset.generate import MAX_ATTEMPTS, GenerationFailed, case_message, generate_spec, run
from evaluation.dataset.spec import Spec
from invoiceai.models import Status


def reply(text: str, status: str = "completed"):
    return SimpleNamespace(output_text=text, status=status, usage=SimpleNamespace(input_tokens=3000, output_tokens=2000))


class FakeOpenAI:
    """Stands in for openai.OpenAI: returns the prepared replies in order and records each request."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests: list[dict] = []
        self.responses = self

    def create(self, **request):
        self.requests.append(json.loads(json.dumps(request)))  # a copy, as sent at that moment
        return self.replies.pop(0)


GOOD_JSON = json.dumps(GOOD)
BAD_JSON = json.dumps(content(total="489.21"))
CASE = Case("T01", "test")


# --- generate_spec ------------------------------------------------------------


def test_valid_reply_gives_a_spec():
    client = FakeOpenAI(reply(GOOD_JSON))

    spec = generate_spec(CASE, 0, client)

    assert isinstance(spec, Spec)
    assert spec.case_id == "T01" and spec.kind == "A" and spec.expected_status is Status.APPROVED
    assert spec.content.total == "488.21"
    assert len(client.requests) == 1


def test_request_uses_strict_json_schema_and_the_prompt():
    client = FakeOpenAI(reply(GOOD_JSON))

    generate_spec(CASE, 0, client, model="some-model")

    request = client.requests[0]
    assert request["model"] == "some-model"
    assert "Fictional only" in request["instructions"]
    assert request["text"]["format"]["type"] == "json_schema"
    assert request["text"]["format"]["strict"] is True
    assert "temperature" not in request


def test_invalid_reply_is_retried_with_the_errors():
    client = FakeOpenAI(reply(BAD_JSON), reply(GOOD_JSON))

    spec = generate_spec(CASE, 0, client)

    assert spec.content.total == "488.21"
    retry = client.requests[1]["input"]
    assert retry[1] == {"role": "assistant", "content": BAD_JSON}
    assert "subtotal plus taxes is 488.21, not the total 489.21" in retry[2]["content"]


def test_gives_up_after_max_attempts():
    client = FakeOpenAI(*[reply(BAD_JSON)] * MAX_ATTEMPTS)

    with pytest.raises(GenerationFailed) as caught:
        generate_spec(CASE, 0, client)

    assert len(client.requests) == MAX_ATTEMPTS
    assert caught.value.errors == ["subtotal plus taxes is 488.21, not the total 489.21"]


def test_reply_that_is_not_the_schema_is_retried():
    client = FakeOpenAI(reply("not json"), reply(GOOD_JSON))

    generate_spec(CASE, 0, client)

    assert "does not match the schema" in client.requests[1]["input"][2]["content"]


def test_cut_off_reply_is_retried():
    client = FakeOpenAI(reply("{", status="incomplete"), reply(GOOD_JSON))

    generate_spec(CASE, 0, client)

    assert "not completed (status: incomplete)" in client.requests[1]["input"][2]["content"]


def test_every_attempt_is_logged_with_its_cost():
    entries = []
    client = FakeOpenAI(reply(BAD_JSON), reply(GOOD_JSON))

    generate_spec(CASE, 0, client, model="gpt-6.2-sol", log=entries.append)

    assert [(e["attempt"], e["ok"]) for e in entries] == [(1, False), (2, True)]
    assert Decimal(entries[0]["cost_usd"]) == Decimal("0.026")  # 3,000 x $2/M + 2,000 x $10/M


def test_planted_case_message_includes_the_mistake():
    case = Case("B90", "bad total", planted="bad_total")

    message = case_message(case, case.build_presentation(0), "coffee roasting")

    assert PLANTED["bad_total"].instruction in message
    assert "The vendor's business: coffee roasting." in message
    assert "Currency: USD." in message


# --- run ----------------------------------------------------------------------


def test_run_saves_specs_and_skips_existing(tmp_path):
    first, second = CASES[0], CASES[1]  # A01 CAD, A02 EUR
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / f"{second.case_id}.json").write_text("{}", encoding="utf-8")
    client = FakeOpenAI(reply(GOOD_JSON))

    summary = run([first, second], client, silver=tmp_path)

    assert summary["generated"] == 1 and summary["skipped"] == 1 and summary["failed"] == []
    saved = Spec.model_validate_json((tmp_path / "specs" / "A01.json").read_text(encoding="utf-8"))
    assert saved.currency == "CAD"
    log = (tmp_path / "generation.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(log) == 1 and json.loads(log[0])["case"] == "A01"


def test_run_reports_a_failed_case_and_goes_on(tmp_path):
    client = FakeOpenAI(*[reply(BAD_JSON)] * MAX_ATTEMPTS, reply(GOOD_JSON))

    summary = run([CASES[0], CASES[1]], client, silver=tmp_path)

    assert summary["generated"] == 1
    assert len(summary["failed"]) == 1 and summary["failed"][0].startswith("A01")
    assert summary["attempts"] == MAX_ATTEMPTS + 1


# --- the case list --------------------------------------------------------------


def test_case_list_has_25_clean_and_15_broken_cases():
    assert len(CASES) == 40
    assert sum(case.kind == "A" for case in CASES) == 25
    assert sum(case.kind == "B" for case in CASES) == 15
    assert len({case.case_id for case in CASES}) == 40
    assert all(case.planted in PLANTED for case in CASES if case.planted)


def test_presentation_follows_the_case_and_the_planted_mistake():
    by_id = {case.case_id: case for case in CASES}

    jpy = by_id["A05"].build_presentation(4)
    clash = by_id["B13"].build_presentation(0)
    bare = by_id["B06"].build_presentation(0)

    assert (jpy.currency_label, jpy.amount_symbol) == ("JPY", "¥")
    assert (clash.currency_label, clash.amount_symbol) == ("USD", "€")
    assert (bare.currency_label, bare.amount_symbol) == (None, "$")
    assert by_id["B05"].build_presentation(0).date_format == "03/04/2026"
