from __future__ import annotations

import os
from typing import Any

import httpx


class MetaAPIError(RuntimeError):
    pass


class MetaAPI:
    def __init__(self) -> None:
        self._graph_version = os.getenv("META_GRAPH_VERSION", "v20.0")
        self._access_token = os.getenv("META_ACCESS_TOKEN", "").strip()
        if not self._access_token:
            raise MetaAPIError("META_ACCESS_TOKEN is required")
        self._base_url = f"https://graph.facebook.com/{self._graph_version}"

    def reply_to_comment(self, comment_id: str, message: str) -> dict[str, Any]:
        if not comment_id:
            raise MetaAPIError("comment_id is required")
        if not message:
            raise MetaAPIError("reply message is required")
        return self._post(f"/{comment_id}/replies", {"message": message})

    def send_private_reply(self, comment_id: str, message: str) -> dict[str, Any]:
        if not comment_id:
            raise MetaAPIError("comment_id is required")
        if not message:
            raise MetaAPIError("dm message is required")
        return self._post(f"/{comment_id}/private_replies", {"message": message})

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        request_payload = {**payload, "access_token": self._access_token}
        try:
            response = httpx.post(url, data=request_payload, timeout=20.0)
        except httpx.HTTPError as exc:
            raise MetaAPIError(f"meta request failed: {exc}") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise MetaAPIError(
                f"meta returned non-json response with status {response.status_code}"
            ) from exc

        if response.status_code >= 400:
            raise MetaAPIError(f"meta error {response.status_code}: {data}")
        if not isinstance(data, dict):
            raise MetaAPIError("meta response must be a json object")
        return data
