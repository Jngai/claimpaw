"""Demo owner sessions. Local runs stay in memory; Lambda uses DynamoDB."""

from __future__ import annotations

import os
from dataclasses import dataclass
from secrets import token_urlsafe


DEMO_OWNERS = {
    "owner-alex-rivera": {
        "owner_id": "owner-alex-rivera",
        "display_name": "Alex Rivera",
        "pets": ["Maple", "Pixel"],
    },
    "owner-jordan-lee": {
        "owner_id": "owner-jordan-lee",
        "display_name": "Jordan Lee",
        "pets": ["Nori"],
    },
}

SESSION_COOKIE = "claimpaw_session"


@dataclass
class SessionRecord:
    token: str
    owner_id: str


class SessionStore:
    def __init__(self, table_name: str | None = None) -> None:
        self._sessions: dict[str, SessionRecord] = {}
        self.table_name = table_name if table_name is not None else os.getenv("CLAIMPAW_SESSIONS_TABLE")
        self._table = None
        if self.table_name:
            import boto3

            self._table = boto3.resource("dynamodb").Table(self.table_name)

    def create(self, owner_id: str) -> SessionRecord:
        if owner_id not in DEMO_OWNERS:
            raise KeyError(owner_id)
        token = token_urlsafe(32)
        record = SessionRecord(token=token, owner_id=owner_id)
        if self._table is not None:
            self._table.put_item(Item={"session_token": token, "owner_id": owner_id})
        else:
            self._sessions[token] = record
        return record

    def get(self, token: str | None) -> SessionRecord | None:
        if not token:
            return None
        if self._table is not None:
            item = self._table.get_item(Key={"session_token": token}).get("Item")
            if not item:
                return None
            return SessionRecord(token=token, owner_id=item["owner_id"])
        return self._sessions.get(token)

    def delete(self, token: str | None) -> None:
        if not token:
            return
        if self._table is not None:
            self._table.delete_item(Key={"session_token": token})
            return
        self._sessions.pop(token, None)


def cookie_secure() -> bool:
    return os.getenv("CLAIMPAW_COOKIE_SECURE", "").lower() in {"1", "true", "yes"}
