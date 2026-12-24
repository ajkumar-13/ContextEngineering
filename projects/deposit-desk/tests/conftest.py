import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from deposit_desk.desk import Desk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


class Clock:
    def __init__(self) -> None:
        self.time = datetime(2027, 3, 1, 9, 0)

    def __call__(self) -> datetime:
        return self.time

    def sleep(self, days: int) -> None:
        self.time += timedelta(days=days)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def desk(tmp_path: Path, clock: Clock) -> Desk:
    return Desk.create(tmp_path / "desk.sqlite3", clock)
