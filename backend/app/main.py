import logging
import time
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    analytics,
    auth,
    conversations,
    files,
    health,
    mistakes,
    schedule,
    tasks,
    textbook,
)
from app.api.errors import register_error_handlers
from app.core.config import get_settings
from app.core.constants import REQUEST_ID_HEADER
from app.core.logging import configure_logging, request_id_var, user_id_var
from app.infra.clients.observability import init_observability, shutdown_observability

configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    settings = get_settings()
    init_observability(settings)
    yield
    shutdown_observability()


settings = get_settings()
app = FastAPI(title="计算机网络教学智能体 V4", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    req_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())
    req_token = request_id_var.set(req_id)
    uid_token = user_id_var.set(None)
    start = time.perf_counter()
    try:
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "http_request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response
    except Exception:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.exception(
            "http_request_error",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": 500,
                "duration_ms": duration_ms,
            },
        )
        raise
    finally:
        user_id_var.reset(uid_token)
        request_id_var.reset(req_token)


register_error_handlers(app)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(files.router)
app.include_router(textbook.router)
app.include_router(schedule.router)
app.include_router(tasks.router)
app.include_router(mistakes.router)
app.include_router(analytics.router)
app.include_router(conversations.router)
