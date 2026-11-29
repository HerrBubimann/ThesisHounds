from datetime import UTC, datetime, timedelta

import pytest

from frontend.retention import retention_notice

NOW = datetime(2026, 11, 29, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    "seconds,level,part",
    [
        (3600, "caption", "60 Minuten"),
        (301, "caption", "6 Minuten"),
        (300, "warning", "5 Minute"),
        (1, "warning", "1 Minute"),
        (0, "warning", "abgelaufen"),
        (-1, "warning", "abgelaufen"),
    ],
)
def test_countdown_and_warning_boundaries_use_the_backend_deadline(seconds, level, part):
    expires_at = (NOW + timedelta(seconds=seconds)).isoformat()
    actual_level, message = retention_notice(expires_at, current_time=NOW)
    assert actual_level == level and part in message


def test_deadline_is_displayed_in_the_users_berlin_timezone():
    _, message = retention_notice((NOW + timedelta(hours=1)).isoformat(), current_time=NOW)
    assert "29.11.2026 14:00 CET" in message
