"""Unit tests for circuit breaker behavior (open / half-open / reset)."""

import unittest
from unittest.mock import patch

from app.circuit_breaker import CircuitBreaker


class TestCircuitBreaker(unittest.TestCase):
    def test_opens_after_failure_threshold(self):
        breaker = CircuitBreaker(failure_threshold=2, recovery_timeout_seconds=10)

        with patch("app.circuit_breaker.time.monotonic", return_value=100.0):
            breaker.record_failure()
            self.assertTrue(breaker.allow_request())
            breaker.record_failure()
            self.assertFalse(breaker.allow_request())
            self.assertTrue(breaker.is_open)

    def test_half_open_allows_after_timeout(self):
        breaker = CircuitBreaker(failure_threshold=1, recovery_timeout_seconds=10)

        with patch("app.circuit_breaker.time.monotonic", return_value=50.0):
            breaker.record_failure()
            self.assertFalse(breaker.allow_request())

        with patch("app.circuit_breaker.time.monotonic", return_value=59.9):
            self.assertFalse(breaker.allow_request())

        with patch("app.circuit_breaker.time.monotonic", return_value=60.0):
            self.assertTrue(breaker.allow_request())
            self.assertFalse(breaker.is_open)

    def test_record_success_resets_state(self):
        breaker = CircuitBreaker(failure_threshold=1, recovery_timeout_seconds=30)

        with patch("app.circuit_breaker.time.monotonic", return_value=10.0):
            breaker.record_failure()
            self.assertTrue(breaker.is_open)

        breaker.record_success()

        with patch("app.circuit_breaker.time.monotonic", return_value=10.0):
            self.assertTrue(breaker.allow_request())
            self.assertFalse(breaker.is_open)
            self.assertEqual(breaker._state.failure_count, 0)


if __name__ == "__main__":
    unittest.main()
