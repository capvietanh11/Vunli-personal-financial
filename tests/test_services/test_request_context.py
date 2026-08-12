import logging

from src.services.request_context import RequestIdLogFilter, new_request_id, request_id_var


def test_new_request_id_is_short_and_unique():
    a, b = new_request_id(), new_request_id()
    assert a != b
    assert len(a) == 16


def test_default_request_id_is_dash_outside_a_request():
    assert request_id_var.get() == "-"


def test_filter_injects_current_request_id_into_log_record():
    token = request_id_var.set("test-trace-id")
    try:
        record = logging.LogRecord("x", logging.INFO, __file__, 1, "msg", None, None)
        RequestIdLogFilter().filter(record)
        assert record.request_id == "test-trace-id"
    finally:
        request_id_var.reset(token)
