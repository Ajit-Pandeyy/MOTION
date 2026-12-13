from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

import httpx

from app.core.config import Settings
from app.core.errors import MotionError

GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"
MESSAGE_SELECT = "id,internetMessageId,subject,from,receivedDateTime,bodyPreview,body"


@dataclass(frozen=True)
class GraphMessage:
    external_message_id: str
    internet_message_id: str | None
    sender_email: str
    sender_name: str | None
    subject: str
    received_at: datetime
    body_text: str


@dataclass(frozen=True)
class GraphDeltaPage:
    messages: list[GraphMessage]
    next_link: str | None
    delta_link: str | None


class GraphClientProtocol(Protocol):
    def get_mailbox_profile(self, access_token: str) -> dict: ...
    def list_messages_delta(
        self,
        access_token: str,
        delta_link: str | None = None,
        top: int = 25,
    ) -> GraphDeltaPage: ...


def _parse_graph_message(raw: dict) -> GraphMessage:
    from_obj = (raw.get("from") or {}).get("emailAddress") or {}
    body_obj = raw.get("body") or {}
    received_raw = raw.get("receivedDateTime")
    received_at = (
        datetime.fromisoformat(received_raw.replace("Z", "+00:00"))
        if received_raw
        else datetime.now(UTC)
    )
    return GraphMessage(
        external_message_id=raw["id"],
        internet_message_id=raw.get("internetMessageId"),
        sender_email=(from_obj.get("address") or "unknown@unknown").lower(),
        sender_name=from_obj.get("name"),
        subject=raw.get("subject") or "(No subject)",
        received_at=received_at,
        body_text=body_obj.get("content") or raw.get("bodyPreview") or "",
    )


class HttpMicrosoftGraphClient:
    """Real Microsoft Graph API client using HTTPX (delegated Mail.Read only)."""

    def __init__(self, timeout_seconds: float = 15.0) -> None:
        self._timeout = timeout_seconds

    def _headers(self, access_token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
            "Prefer": 'outlook.body-content-type="text"',
        }

    def get_mailbox_profile(self, access_token: str) -> dict:
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.get(
                f"{GRAPH_BASE_URL}/me",
                params={"$select": "id,displayName,mail,userPrincipalName"},
                headers=self._headers(access_token),
            )
            if resp.status_code >= 400:
                raise MotionError(
                    f"Graph /me failed with status {resp.status_code}",
                    code="graph_api_error",
                    status_code=502,
                )
            return resp.json()

    def list_messages_delta(
        self,
        access_token: str,
        delta_link: str | None = None,
        top: int = 25,
    ) -> GraphDeltaPage:
        url = delta_link or f"{GRAPH_BASE_URL}/me/mailFolders/inbox/messages/delta"
        params = None if delta_link else {"$select": MESSAGE_SELECT, "$top": str(top)}

        with httpx.Client(timeout=self._timeout) as client:
            resp = client.get(url, params=params, headers=self._headers(access_token))
            if resp.status_code == 410:
                raise MotionError(
                    "Graph delta cursor expired; full resync required.",
                    code="graph_delta_expired",
                    status_code=410,
                )
            if resp.status_code >= 400:
                raise MotionError(
                    f"Graph delta query failed with status {resp.status_code}",
                    code="graph_api_error",
                    status_code=502,
                )
            data = resp.json()

        messages = [_parse_graph_message(item) for item in data.get("value", []) if "@removed" not in item]
        return GraphDeltaPage(
            messages=messages,
            next_link=data.get("@odata.nextLink"),
            delta_link=data.get("@odata.deltaLink"),
        )


class MockMicrosoftGraphClient:
    """Deterministic mock Graph client with realistic college announcement fixtures."""

    DEFAULT_INITIAL_MESSAGES = [
        GraphMessage(
            external_message_id="mock-msg-001",
            internet_message_id="<001@college.edu>",
            sender_email="tpo@college.edu",
            sender_name="Training & Placement Office",
            subject="Summer Internship Drive 2027 — B.Tech CSE/ECE",
            received_at=datetime(2026, 12, 10, 9, 30, tzinfo=UTC),
            body_text=(
                "Applications are open for the 2027 Summer Internship program. "
                "Eligible: B.Tech CSE & ECE (6th semester). Deadline: 2026-12-22. "
                "Register at https://placements.college.edu/drives/summer-2027"
            ),
        ),
        GraphMessage(
            external_message_id="mock-msg-002",
            internet_message_id="<002@college.edu>",
            sender_email="hackathon-club@college.edu",
            sender_name="ACM Student Chapter",
            subject="Winter Hack 2026: 24-Hour Campus Hackathon",
            received_at=datetime(2026, 12, 11, 14, 0, tzinfo=UTC),
            body_text=(
                "Join Winter Hack 2026 in Main Auditorium (Offline). "
                "Team size 2-4. Registration closes 2026-12-20: https://acm.college.edu/winterhack"
            ),
        ),
        GraphMessage(
            external_message_id="mock-msg-003",
            internet_message_id="<003@college.edu>",
            sender_email="academics@college.edu",
            sender_name="Academic Office",
            subject="Personal Notice: Library Book Due Reminder",
            received_at=datetime(2026, 12, 12, 11, 15, tzinfo=UTC),
            body_text="Your borrowed textbook 'Operating System Concepts' is due on 2026-12-18.",
        ),
    ]

    def __init__(self, initial_messages: list[GraphMessage] | None = None) -> None:
        self._initial = initial_messages if initial_messages is not None else list(self.DEFAULT_INITIAL_MESSAGES)
        self._incremental: list[GraphMessage] = []

    def push_incremental_message(self, msg: GraphMessage) -> None:
        """Test helper to simulate new mail arriving after initial sync."""
        self._incremental.append(msg)

    def get_mailbox_profile(self, access_token: str) -> dict:
        return {
            "id": "mock-oid-student-001",
            "displayName": "Pilot Student",
            "mail": "student@college.edu",
            "userPrincipalName": "student@college.edu",
        }

    def list_messages_delta(
        self,
        access_token: str,
        delta_link: str | None = None,
        top: int = 25,
    ) -> GraphDeltaPage:
        if delta_link is None:
            return GraphDeltaPage(
                messages=self._initial[:top],
                next_link=None,
                delta_link="https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages/delta?$deltatoken=mock-1",
            )
        new_msgs = list(self._incremental)
        self._incremental.clear()
        return GraphDeltaPage(
            messages=new_msgs,
            next_link=None,
            delta_link="https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages/delta?$deltatoken=mock-next",
        )


def get_graph_client(settings: Settings) -> GraphClientProtocol:
    if settings.microsoft_use_mock:
        return MockMicrosoftGraphClient()
    return HttpMicrosoftGraphClient()
