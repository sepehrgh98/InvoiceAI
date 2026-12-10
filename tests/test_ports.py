"""Tests for invoiceai/ports.py. No API calls."""

import pytest

from invoiceai.ports import ReaderError


def test_reader_error_keeps_message_and_raw_reply():
    with pytest.raises(ReaderError) as caught:
        raise ReaderError("reply does not match the schema", raw_reply='{"total": 5}')

    assert str(caught.value) == "reply does not match the schema"
    assert caught.value.raw_reply == '{"total": 5}'


def test_reader_error_raw_reply_is_optional():
    error = ReaderError("timeout after 3 retries")

    assert error.raw_reply is None
