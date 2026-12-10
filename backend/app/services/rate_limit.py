"""Database-backed fixed-window request limits shared across API workers."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.app.db.models import RateLimitCounter

GLOBAL_IP_REQUESTS_PER_MINUTE = 120
API_KEY_REQUESTS_PER_MINUTE = 60
API_KEY_SCORE_REQUESTS_PER_MINUTE = 30
API_KEY_BATCH_REQUESTS_PER_MINUTE = 10


def _identifier_hash(scope: str, identifier: str) -> str:
    value = f"{scope}:{identifier}".encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def _increment_counter(
    session: Session,
    *,
    scope: str,
    identifier: str,
    limit: int,
    now: datetime,
) -> int:
    dialect = session.get_bind().dialect.name
    values = {
        "scope": scope,
        "identifier_hash": _identifier_hash(scope, identifier),
        "window_start": now.replace(second=0, microsecond=0),
        "request_count": 1,
    }
    if dialect == "sqlite":
        statement = sqlite_insert(RateLimitCounter).values(**values)
    elif dialect == "postgresql":
        statement = postgresql_insert(RateLimitCounter).values(**values)
    else:
        raise RuntimeError(
            f"Database dialect {dialect!r} does not support atomic rate limits."
        )

    same_window = RateLimitCounter.window_start == values["window_start"]
    older_window = RateLimitCounter.window_start < values["window_start"]
    incremented_count = case(
        (
            RateLimitCounter.request_count <= limit,
            RateLimitCounter.request_count + 1,
        ),
        else_=limit + 1,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[
            RateLimitCounter.scope,
            RateLimitCounter.identifier_hash,
        ],
        set_={
            "window_start": case(
                (older_window, values["window_start"]),
                else_=RateLimitCounter.window_start,
            ),
            "request_count": case(
                (same_window, incremented_count),
                (older_window, 1),
                else_=RateLimitCounter.request_count,
            ),
        },
    ).returning(RateLimitCounter.request_count)
    return int(session.scalar(statement))


def _retry_after(now: datetime) -> int:
    next_window = now.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return max(1, int((next_window - now).total_seconds()))


def consume_ip_limit(
    session: Session,
    ip_address: str | None,
    *,
    now: datetime | None = None,
) -> int | None:
    current_time = now or datetime.now(timezone.utc)
    count = _increment_counter(
        session,
        scope="ip",
        identifier=ip_address or "unknown",
        limit=GLOBAL_IP_REQUESTS_PER_MINUTE,
        now=current_time,
    )
    return (
        _retry_after(current_time)
        if count > GLOBAL_IP_REQUESTS_PER_MINUTE
        else None
    )


def consume_api_key_limits(
    session: Session,
    api_key_id: str,
    endpoint: str | None,
    *,
    now: datetime | None = None,
) -> int | None:
    current_time = now or datetime.now(timezone.utc)
    limits = [
        ("api_key", API_KEY_REQUESTS_PER_MINUTE),
    ]
    if endpoint == "score":
        limits.append(("api_key_score", API_KEY_SCORE_REQUESTS_PER_MINUTE))
    elif endpoint == "batch":
        limits.append(("api_key_batch", API_KEY_BATCH_REQUESTS_PER_MINUTE))

    exceeded = False
    for scope, limit in limits:
        count = _increment_counter(
            session,
            scope=scope,
            identifier=api_key_id,
            limit=limit,
            now=current_time,
        )
        exceeded = exceeded or count > limit
    return _retry_after(current_time) if exceeded else None
