import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from pydantic_ai import RunContext
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models import ModelRequestContext

logger = logging.getLogger(__name__)


class PersistableDeps(Protocol):
    conversation_id: uuid.UUID
    persist_step: Callable[[list[ModelMessage]], Awaitable[None]] | None


class StepPersistenceCapability(AbstractCapability[Any]):
    async def before_model_request(
        self,
        ctx: RunContext[PersistableDeps],
        request_context: ModelRequestContext,
    ) -> ModelRequestContext:
        if ctx.run_step > 0 and ctx.deps.persist_step is not None and request_context.messages:
            try:
                await ctx.deps.persist_step(list(request_context.messages))
            except Exception:
                logger.warning(
                    "incremental step persistence failed",
                    extra={"conv_id": str(ctx.deps.conversation_id)},
                    exc_info=True,
                )
        return request_context
