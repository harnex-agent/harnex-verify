"""JSONL event writing."""

from __future__ import annotations

import json
from pathlib import Path

from harnex_verify.models import VerifyEvent


class EventRecorder:
    def __init__(self, output_path: Path | None = None) -> None:
        self.output_path = output_path
        if output_path is not None:
            output_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, event_type: str, step: str, message: str) -> VerifyEvent:
        event = VerifyEvent(type=event_type, step=step, message=message)
        if self.output_path is not None:
            with self.output_path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(event.model_dump(mode="json"), ensure_ascii=False))
                file.write("\n")
        return event
