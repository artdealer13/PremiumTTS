"""Unit tests for circuit breaker behavior (open / half-open / reset)."""

import unittest
from unittest.mock import patch

from app.yandex_client import _SimpleCircuitBreaker


class TestCircuitBreaker(unittest.TestCase):
    def test_opens_after_failure_threshold(self):
        breaker = _SimpleCircuitBreaker(failure_threshold=2, recovery_timeout_seconds=10)

        with patch("app.yandex_client.time.monotonic", return_value=100.0):
            breaker.record_failure()
            self.assertTrue(breaker.allow_request())
            breaker.record_failure()
            self.assertFalse(breaker.allow_request())
            self.assertGreaterEqual(breaker._failure_count, 2)
            self.assertEqual(breaker._opened_at_monotonic, 100.0)

    def test_half_open_allows_after_timeout(self):
        breaker = _SimpleCircuitBreaker(failure_threshold=1, recovery_timeout_seconds=10)

        with patch("app.yandex_client.time.monotonic", return_value=50.0):
            breaker.record_failure()
            self.assertFalse(breaker.allow_request())

        with patch("app.yandex_client.time.monotonic", return_value=59.9):
            self.assertFalse(breaker.allow_request())

        with patch("app.yandex_client.time.monotonic", return_value=60.0):
            self.assertTrue(breaker.allow_request())
            self.assertEqual(breaker._opened_at_monotonic, 50.0)

    def test_record_success_resets_state(self):
        breaker = _SimpleCircuitBreaker(failure_threshold=1, recovery_timeout_seconds=30)

        with patch("app.yandex_client.time.monotonic", return_value=10.0):
            breaker.record_failure()
            self.assertEqual(breaker._failure_count, 1)

        breaker.record_success()

        with patch("app.yandex_client.time.monotonic", return_value=10.0):
            self.assertTrue(breaker.allow_request())
            self.assertEqual(breaker._failure_count, 0)
            self.assertEqual(breaker._opened_at_monotonic, 0.0)


if __name__ == "__main__":
    unittest.main()
