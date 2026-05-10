from tgbot_digest.worker.jobs import JobState, should_retry


def test_should_retry_transient_errors_until_limit() -> None:
    assert (
        should_retry(JobState(kind="media", attempts=1, max_attempts=3), RuntimeError("timeout"))
        is True
    )


def test_should_not_retry_bad_media_errors() -> None:
    assert (
        should_retry(
            JobState(kind="media", attempts=1, max_attempts=3), ValueError("unsupported media")
        )
        is False
    )


def test_should_not_retry_after_max_attempts() -> None:
    assert (
        should_retry(JobState(kind="digest", attempts=3, max_attempts=3), RuntimeError("timeout"))
        is False
    )
