import time

import pytest

from src.config import get_settings
from src.services import circuit_breaker as cb


@pytest.fixture(autouse=True)
def reset_circuit_breaker():
    """Module-level state (single-process, same pattern as alerts.py's _active_alerts)
    — reset around every test so one test's trips can't leak into the next."""
    cb.reset()
    yield
    cb.reset()


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_starts_closed_and_allows_requests():
    assert cb.circuit_state() == cb.CircuitState.closed
    assert cb.should_allow_request() is True


def test_non_provider_failure_does_not_count(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "2")
    cb.record_failure(None)
    cb.record_failure(None)
    cb.record_failure(None)
    assert cb.circuit_state() == cb.CircuitState.closed


def test_opens_after_threshold_consecutive_provider_failures(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "3")
    cb.record_failure("timeout")
    cb.record_failure("rate_limit")
    assert cb.circuit_state() == cb.CircuitState.closed
    cb.record_failure("provider_unavailable")
    assert cb.circuit_state() == cb.CircuitState.open
    assert cb.should_allow_request() is False


def test_success_resets_failure_count(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "3")
    cb.record_failure("timeout")
    cb.record_failure("timeout")
    cb.record_success()
    cb.record_failure("timeout")
    cb.record_failure("timeout")
    # Only 2 consecutive since the reset — still under threshold of 3.
    assert cb.circuit_state() == cb.CircuitState.closed


def test_transitions_to_half_open_after_cooldown(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "1")
    monkeypatch.setenv("CIRCUIT_BREAKER_COOLDOWN_SECONDS", "0.05")
    cb.record_failure("timeout")
    assert cb.circuit_state() == cb.CircuitState.open
    assert cb.should_allow_request() is False

    time.sleep(0.1)
    assert cb.circuit_state() == cb.CircuitState.half_open


def test_half_open_allows_exactly_one_concurrent_probe(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "1")
    monkeypatch.setenv("CIRCUIT_BREAKER_COOLDOWN_SECONDS", "0.05")
    cb.record_failure("timeout")
    time.sleep(0.1)
    assert cb.circuit_state() == cb.CircuitState.half_open

    assert cb.should_allow_request() is True  # the one probe
    assert cb.should_allow_request() is False  # a concurrent request must not also probe


def test_half_open_success_closes_the_circuit(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "1")
    monkeypatch.setenv("CIRCUIT_BREAKER_COOLDOWN_SECONDS", "0.05")
    cb.record_failure("timeout")
    time.sleep(0.1)
    assert cb.circuit_state() == cb.CircuitState.half_open

    cb.should_allow_request()
    cb.record_success()
    assert cb.circuit_state() == cb.CircuitState.closed
    assert cb.should_allow_request() is True


def test_half_open_failure_reopens_for_another_cooldown(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "1")
    monkeypatch.setenv("CIRCUIT_BREAKER_COOLDOWN_SECONDS", "0.05")
    cb.record_failure("timeout")
    time.sleep(0.1)
    assert cb.circuit_state() == cb.CircuitState.half_open

    cb.should_allow_request()
    cb.record_failure("timeout")
    assert cb.circuit_state() == cb.CircuitState.open
    assert cb.should_allow_request() is False
