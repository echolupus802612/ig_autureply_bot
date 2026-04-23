from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import Flask, jsonify, request

from services.meta_api import MetaAPI, MetaAPIError
from services.store import ProcessRecord, ProcessStore


load_dotenv()

app = Flask(__name__)
store = ProcessStore(str(Path(__file__).parent / "data" / "processed_comments.json"))


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is required")
    return value


def _get_verify_token() -> str:
    return _require_env("META_VERIFY_TOKEN")


def _get_app_secret() -> str:
    return _require_env("META_APP_SECRET")


def _get_public_reply_message() -> str:
    return _require_env("META_COMMENT_PUBLIC_REPLY")


def _get_dm_message() -> str:
    return _require_env("META_DM_MESSAGE")


def _get_trigger_keywords() -> tuple[str, ...]:
    raw = _require_env("META_TRIGGER_KEYWORDS")
    keywords = tuple(part.strip().casefold() for part in raw.split(",") if part.strip())
    if not keywords:
        raise RuntimeError("META_TRIGGER_KEYWORDS must contain at least one keyword")
    return keywords


def _verify_signature(body: bytes) -> None:
    header = request.headers.get("X-Hub-Signature-256", "")
    if not header.startswith("sha256="):
        raise ValueError("missing X-Hub-Signature-256 header")
    expected = hmac.new(_get_app_secret().encode("utf-8"), body, hashlib.sha256).hexdigest()
    actual = header.split("=", 1)[1]
    if not hmac.compare_digest(actual, expected):
        raise ValueError("invalid webhook signature")


def _normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def _match_keyword(text: str) -> str | None:
    normalized = _normalize_text(text)
    for keyword in _get_trigger_keywords():
        if keyword in normalized:
            return keyword
    return None


def _iter_comment_events(payload: dict[str, Any]) -> list[dict[str, Any]]:
    entries = payload.get("entry")
    if not isinstance(entries, list):
        raise ValueError("payload.entry must be a list")

    events: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        changes = entry.get("changes", [])
        if not isinstance(changes, list):
            continue
        for change in changes:
            if not isinstance(change, dict):
                continue
            if change.get("field") not in {"comments", "instagram"}:
                continue
            value = change.get("value")
            if not isinstance(value, dict):
                continue
            if value.get("verb") and value.get("verb") != "add":
                continue
            comment_id = str(value.get("id", "")).strip()
            text = str(value.get("text", "")).strip()
            if not comment_id or not text:
                continue
            events.append(value)
    return events


def _process_comment_event(event: dict[str, Any]) -> dict[str, Any]:
    comment_id = str(event.get("id", "")).strip()
    if not comment_id:
        raise ValueError("comment id is missing")
    if store.has_comment(comment_id):
        return {"comment_id": comment_id, "status": "ignored_duplicate"}

    text = str(event.get("text", "")).strip()
    keyword = _match_keyword(text)
    if keyword is None:
        return {"comment_id": comment_id, "status": "ignored_no_keyword"}

    api = MetaAPI()
    dm_response = api.send_private_reply(comment_id, _get_dm_message())
    reply_response = api.reply_to_comment(comment_id, _get_public_reply_message())

    record = ProcessRecord(
        comment_id=comment_id,
        keyword=keyword,
        dm_sent=True,
        reply_sent=True,
        status="processed",
        payload={
            "event": event,
            "dm_response": dm_response,
            "reply_response": reply_response,
        },
    )
    store.save(record)
    return {"comment_id": comment_id, "status": "processed", "keyword": keyword}


@app.get("/health")
def healthcheck() -> Any:
    return jsonify({"status": "ok"})


@app.get("/webhooks/meta/instagram")
def verify_webhook() -> Any:
    mode = request.args.get("hub.mode", "")
    token = request.args.get("hub.verify_token", "")
    challenge = request.args.get("hub.challenge", "")

    try:
        verify_token = _get_verify_token()
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500

    if mode != "subscribe":
        return jsonify({"error": "invalid hub.mode"}), 400
    if token != verify_token:
        return jsonify({"error": "verify token mismatch"}), 403
    return challenge, 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.post("/webhooks/meta/instagram")
def receive_webhook() -> Any:
    raw_body = request.get_data(cache=False)
    try:
        _verify_signature(raw_body)
        payload = json.loads(raw_body.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("payload must be a json object")
        events = _iter_comment_events(payload)
        results = [_process_comment_event(event) for event in events]
        return jsonify({"status": "ok", "results": results})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except MetaAPIError as exc:
        return jsonify({"error": str(exc)}), 502
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
