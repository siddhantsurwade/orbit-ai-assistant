from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from orbit.commands import Assistant
from orbit.store import Store


@pytest.fixture
def now():
    return datetime(2026, 12, 16, 9, tzinfo=ZoneInfo("Asia/Kolkata"))


@pytest.fixture
def bot(now):
    return Assistant(Store(), lambda: now)
