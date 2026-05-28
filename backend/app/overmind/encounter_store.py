"""In-memory encounter trace ring buffer."""

from __future__ import annotations

from collections import deque
from datetime import datetime
from uuid import uuid4

from app.models.schemas import EncounterRecord


class EncounterStore:
    def __init__(self, capacity: int = 200) -> None:
        self._records: deque[EncounterRecord] = deque(maxlen=capacity)
        self._encounter_count = 0

    @property
    def encounter_count(self) -> int:
        return self._encounter_count

    def add(self, **kwargs) -> EncounterRecord:
        self._encounter_count += 1
        record = EncounterRecord(
            id=str(uuid4()),
            created_at=datetime.utcnow(),
            **kwargs,
        )
        self._records.append(record)
        return record

    def recent(self, n: int = 20) -> list[EncounterRecord]:
        return list(self._records)[-n:]

    def last_n_for_meta(self, n: int = 5) -> list[EncounterRecord]:
        return self.recent(n)
