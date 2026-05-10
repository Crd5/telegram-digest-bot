from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JobState:
    kind: str
    attempts: int
    max_attempts: int


NON_RETRYABLE_ERRORS = (ValueError, FileNotFoundError)


def should_retry(state: JobState, error: Exception) -> bool:
    if isinstance(error, NON_RETRYABLE_ERRORS):
        return False
    return state.attempts < state.max_attempts
