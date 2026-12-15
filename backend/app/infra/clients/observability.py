import asyncio
import logging
import os
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from langfuse import Langfuse, get_client, propagate_attributes
from pydantic_ai import Agent

from app.core.config import Settings

logger = logging.getLogger(__name__)

_client: Langfuse | None = None
_instrumented = False


def init_observability(settings: Settings) -> Langfuse | None:
    global _client, _instrumented
    os.environ["LANGFUSE_PUBLIC_KEY"] = settings.langfuse_public_key
    os.environ["LANGFUSE_SECRET_KEY"] = settings.langfuse_secret_key
    os.environ["LANGFUSE_BASE_URL"] = settings.langfuse_base_url

    try:
        client = get_client()
        if not _instrumented:
            Agent.instrument_all()
            _instrumented = True
        if client.auth_check():
            logger.info("langfuse observability initialized")
        else:
            logger.warning("langfuse auth_check failed")
        _client = client
        return client
    except Exception:
        logger.warning("langfuse initialization failed", exc_info=True)
        return None


def shutdown_observability() -> None:
    global _client
    if _client is None:
        return
    try:
        _client.shutdown()
    except Exception:
        logger.debug("langfuse shutdown error", exc_info=True)
    finally:
        _client = None


async def flush_observability() -> None:
    if _client is None:
        return
    try:
        await asyncio.to_thread(_client.flush)
    except Exception:
        logger.warning("langfuse flush error", exc_info=True)


class TraceRunHandle:
    def __init__(self, span: Any | None = None) -> None:
        self._span = span

    def set_output(self, output: Any) -> None:
        if self._span is not None and output is not None:
            self._span.update(output=output)


@contextmanager
def trace_agent_run(
    *,
    name: str,
    user_id: str,
    session_id: str,
    tags: list[str],
    metadata: dict[str, Any] | None = None,
    user_input: str | None = None,
) -> Generator[TraceRunHandle]:
    if _client is None:
        yield TraceRunHandle()
        return

    meta = metadata or {}
    with (
        _client.start_as_current_observation(
            as_type="agent",
            name=name,
            input=user_input,
            metadata=meta,
        ) as span,
        propagate_attributes(
            trace_name=name,
            user_id=user_id,
            session_id=session_id,
            metadata={k: str(v) for k, v in meta.items()},
            tags=tags,
        ),
    ):
        yield TraceRunHandle(span)
