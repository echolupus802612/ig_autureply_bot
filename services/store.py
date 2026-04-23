from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
from threading import RLock
from typing import Any


@dataclass(frozen=True)
class ProcessRecord:
    comment_id: str
    keyword: str
    dm_sent: bool
    reply_sent: bool
    status: str
    payload: dict[str, Any]


class ProcessStore:
    def __init__(self, file_path: str) -> None:
        self._path = Path(file_path)
        self._lock = RLock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            self._write_json({})

    def has_comment(self, comment_id: str) -> bool:
        if not comment_id:
            raise ValueError("comment_id is required")
        data = self._read_json()
        return comment_id in data

    def save(self, record: ProcessRecord) -> None:
        if not record.comment_id:
            raise ValueError("comment_id is required")
        with self._lock:
            data = self._read_json()
            data[record.comment_id] = {
                "keyword": record.keyword,
                "dm_sent": record.dm_sent,
                "reply_sent": record.reply_sent,
                "status": record.status,
                "payload": record.payload,
            }
            self._write_json(data)

    def _read_json(self) -> dict[str, Any]:
        with self._lock:
            raw = self._path.read_text(encoding="utf-8")
        try:
            loaded = json.loads(raw or "{}")
        except json.JSONDecodeError as exc:
            raise RuntimeError("store file is invalid json") from exc
        if not isinstance(loaded, dict):
            raise RuntimeError("store file must contain a json object")
        return loaded

    def _write_json(self, payload: dict[str, Any]) -> None:
        self._path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
