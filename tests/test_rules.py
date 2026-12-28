import pytest

from app.rules import can_change


@pytest.mark.parametrize("current, new, expected", [
    ("open", "in_progress", True),
    ("open", "closed", False),
    ("in_progress", "closed", True),
    ("closed", "open", False),
])
def test_can_change(current, new, expected):
    assert can_change(current, new) == expected