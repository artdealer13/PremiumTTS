"""Simple circuit breaker for external API resilience."""

import time
from dataclasses import dataclass


@dataclass
class CircuitState:
    failure_count: int = 0
    opened_until: float = 0.0


class CircuitBreaker:
    """Stateful circuit breaker with CLOSED/OPEN/HALF-OPEN behavior."""

    def __init__(self, failure_threshold: int = 5, recovery_timeout_seconds: int = 30):
        self.failure_threshold = max(1, int(failure_threshold))
        self.recovery_timeout_seconds = max(1, int(recovery_timeout_seconds))
        self._state = CircuitState()

    def allow_request(self) -> bool:
        now = time.monotonic()
        return now >= self._state.opened_until

    def record_success(self) -> None:
        self._state = CircuitState()

    def record_failure(self) -> None:
        self._state.failure_count += 1
        if self._state.failure_count >= self.failure_threshold:
            self._state.opened_until = time.monotonic() + self.recovery_timeout_seconds

    @property
    def is_open(self) -> bool:
        return not self.allow_request()
