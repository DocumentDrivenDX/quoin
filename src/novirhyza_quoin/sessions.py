"""The page's route that starts a session about one engagement, on every host.

Only the host may say what a session is about, when it starts it, and nothing changes that
afterwards. Batten then compares each call of the session with it. A session that a browser starts on
batten's own agent route is about nothing, and is offered no document tool.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Mapping, Sequence
from typing import Protocol

from batten.contracts import OperationOutcome
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from tether.client import ExecutionDenied

from .records import Refused, ident
from .workflows import AGENT_ID, KIND

PATH = "/api/engagement-sessions"
MAX_BODY = 1024


class Starts(Protocol):
    """The part of `EmbeddedHost` this uses. Both act as the person who sent the request."""

    def start_session(
        self,
        request: Request,
        agent: str,
        held: Mapping[str, Sequence[str]],
        *,
        ref: str | None = None,
    ) -> Awaitable[str]: ...

    def invoke(
        self,
        request: Request,
        operation: str,
        inputs: dict[str, object],
        *,
        key: str | None = None,
    ) -> Awaitable[OperationOutcome]: ...


async def _asked(request: Request) -> tuple[str, str]:
    """The engagement, and the request's own id in one spelling."""
    raw = b""
    async for part in request.stream():
        raw += part
        if len(raw) > MAX_BODY:
            raise ValueError("too long")
    body = json.loads(raw)
    if not isinstance(body, dict) or set(body) != {"request_id", "engagement_id"}:
        raise ValueError("unexpected body")
    return ident(body["engagement_id"]), uuid.UUID(str(body["request_id"])).hex


def route(host: Starts) -> Route:
    async def start(request: Request) -> Response:
        """Start the session, then keep a record of its engagement for the page and the audit
        record. The same request again gives the same session, and finishes one that stopped
        half way."""
        try:
            engagement, ref = await _asked(request)
        except (ValueError, RecursionError, Refused):
            return JSONResponse({"status": "invalid"}, status_code=400)
        try:
            session = await host.start_session(
                request, AGENT_ID, {KIND: [engagement]}, ref=ref
            )
        except ExecutionDenied as error:
            return _refused(error.reason)
        except ValueError:  # the id was used for another engagement
            return JSONResponse({"status": "invalid"}, status_code=400)
        except (TimeoutError, RuntimeError):
            return _refused("unavailable")
        kept = await host.invoke(
            request,
            "hold_engagement",
            {"session_id": session, "engagement_id": engagement},
            key=ref,
        )
        if kept.status != "succeeded":
            return _refused(kept.status)
        return JSONResponse({"id": session}, status_code=201)

    return Route(PATH, start, methods=["POST"])


def _refused(reason: str) -> Response:
    """`unavailable`, unless it is known that the person may not."""
    status, code = {
        "unauthenticated": ("denied", 401),
        "actor_changed": ("denied", 409),
        "policy_denied": ("denied", 403),
        "denied": ("denied", 403),
    }.get(reason, ("unavailable", 503))
    return JSONResponse({"status": status}, status_code=code)
