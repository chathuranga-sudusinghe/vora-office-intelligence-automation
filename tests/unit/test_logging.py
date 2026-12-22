"""Tests for the structured JSON log formatter."""

from __future__ import annotations

import json
import logging
import sys
from typing import Literal

import pytest

from vora_oiap.core.logging import JsonFormatter


def _record(exc_info: Literal[False] | None) -> logging.LogRecord:
    record = logging.LogRecord("oiap.test", logging.INFO, __file__, 1, "message", None, None)
    record.exc_info = exc_info
    return record


@pytest.mark.parametrize("exc_info", [False, None])
def test_a_record_without_an_exception_has_no_exception_field(
    exc_info: Literal[False] | None,
) -> None:
    payload = json.loads(JsonFormatter().format(_record(exc_info)))

    assert payload["message"] == "message"
    assert "exception" not in payload


def test_a_record_with_an_exception_includes_its_traceback() -> None:
    record = _record(None)
    try:
        raise ValueError("synthetic failure")
    except ValueError:
        record.exc_info = sys.exc_info()

    payload = json.loads(JsonFormatter().format(record))

    assert "Traceback" in payload["exception"]
    assert "ValueError: synthetic failure" in payload["exception"]
