import asyncio
import base64
import json
import logging
import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from pydantic_ai import Agent, AgentRunResult
from pydantic_ai.exceptions import UserError
from pydantic_ai.messages import (
    BinaryContent,
    ModelMessage,
    ModelMessagesTypeAdapter,
    ModelRequest,
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from pydantic_ai.usage import UsageLimits

from app.core.config import Settings
from app.core.constants import (
    AGENT_REQUEST_LIMIT,
    AGENT_TEACHER,
    AGENT_TUTOR,
    ALLOWED_IMAGE_EXTENSIONS,
    AUTO_TITLE_MAX_LEN,
    ROLE_TEACHER,
    SCENE_MISTAKE_FIX,
    SCENE_WORKBENCH,
    UNTITLED_CONVERSATION_TITLES,
    VERCEL_AI_SDK_VERSION,
)
from app.db.models import Conversation, User
from app.infra.clients.observability import flush_observability, trace_agent_run
from app.infra.clients.oss_client import OssClient
from app.infra.unit_of_work import UnitOfWork
from app.schemas.conversations import (
    ConversationDetailRead,
    ConversationSummaryRead,
    CreateConversationRequest,
)
from app.services.agents.teacher_agent import TeacherAgentDeps, create_teacher_agent
from app.services.agents.tutor_agent import StudentTutorDeps, create_tutor_agent
from app.services.exceptions import (
    BadRequestError,
    ForbiddenError,
    NotFoundError,
    UnprocessableError,
)
from app.services.textbook_service import TextbookService

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PreparedChatStream:
    media_type: str
    headers: dict[str, str]
    body_stream: AsyncIterator[str]


def repair_dangling_tool_calls(messages: Sequence[ModelMessage]) -> list[ModelMessage]:
    returned_ids = {
        part.tool_call_id
        for msg in messages
        if isinstance(msg, ModelRequest)
        for part in msg.parts
        if isinstance(part, ToolReturnPart)
    }
    repaired: list[ModelMessage] = []
    i = 0
    msg_list = list(messages)
    while i < len(msg_list):
        msg = msg_list[i]
        repaired.append(msg)
        if isinstance(msg, ModelResponse):
            missing = [
                part
                for part in msg.parts
                if isinstance(part, ToolCallPart) and part.tool_call_id not in returned_ids
            ]
            if missing:
                synthetic = [
                    ToolReturnPart(
                        tool_name=tc.tool_name,
                        content="工具执行已中断",
                        tool_call_id=tc.tool_call_id,
                        tool_kind=tc.tool_kind,
                        outcome="interrupted",
                    )
                    for tc in missing
                ]
                for tc in missing:
                    returned_ids.add(tc.tool_call_id)
                if i + 1 < len(msg_list) and isinstance(msg_list[i + 1], ModelRequest):
                    next_req = msg_list[i + 1]
                    repaired.append(replace(next_req, parts=[*synthetic, *next_req.parts]))
                    i += 1
                else:
                    repaired.append(ModelRequest(parts=synthetic))
        i += 1
    return repaired


def sanitize_messages_for_storage(messages: Sequence[ModelMessage]) -> list[ModelMessage]:
    cleaned: list[ModelMessage] = []
    for msg in messages:
        if not isinstance(msg, ModelRequest):
            cleaned.append(msg)
            continue
        new_parts = []
        changed = False
        for part in msg.parts:
            if isinstance(part, UserPromptPart) and not isinstance(part.content, str):
                items: list[Any] = []
                for sub in part.content:
                    if isinstance(sub, BinaryContent):
                        label = sub.identifier or sub.media_type
                        items.append(f"[已上传图片附件: {label}]")
                        changed = True
                    else:
                        items.append(sub)
                new_parts.append(replace(part, content=items))
            else:
                new_parts.append(part)
        cleaned.append(replace(msg, parts=new_parts) if changed else msg)
    return cleaned


class ChatService:
    def __init__(
        self,
        settings: Settings,
        uow: UnitOfWork,
        oss: OssClient,
        textbook: TextbookService,
    ) -> None:
        self._settings = settings
        self._uow = uow
        self._oss = oss
        self._textbook = textbook
        self._teacher_agent: Agent[TeacherAgentDeps, str] | None = None
        self._tutor_agent: Agent[StudentTutorDeps, str] | None = None

    def _get_teacher_agent(self) -> Agent[TeacherAgentDeps, str]:
        if self._teacher_agent is None:
            self._teacher_agent = create_teacher_agent(self._settings)
        return self._teacher_agent

    def _get_tutor_agent(self) -> Agent[StudentTutorDeps, str]:
        if self._tutor_agent is None:
            self._tutor_agent = create_tutor_agent(self._settings)
        return self._tutor_agent

    @staticmethod
    def _expected_agent_kind(user: User) -> str:
        return AGENT_TEACHER if user.role == ROLE_TEACHER else AGENT_TUTOR

    async def list_conversations(
        self,
        user: User,
        *,
        scene: str | None = None,
    ) -> list[ConversationSummaryRead]:
        expected = self._expected_agent_kind(user)
        async with self._uow.begin() as repos:
            rows = await repos.conversations.list_by_user(
                user.id,
                agent_kind=expected,
                scene=scene,
            )
            return [ConversationSummaryRead.model_validate(c) for c in rows]

    async def create_conversation(
        self,
        user: User,
        payload: CreateConversationRequest,
    ) -> ConversationDetailRead:
        expected = self._expected_agent_kind(user)
        if payload.agent_kind != expected:
            raise ForbiddenError("当前角色无权创建该类型智能体会话")
        if payload.agent_kind == AGENT_TEACHER and payload.scene != SCENE_WORKBENCH:
            raise BadRequestError("教师端会话仅支持 workbench 场景")

        async with self._uow.begin() as repos:
            if payload.bound_attempt_id is not None:
                att = await repos.submissions.get_attempt(payload.bound_attempt_id)
                if att is None or att.student_id != user.id:
                    raise NotFoundError("关联错题记录不存在")
                existing = await repos.conversations.get_by_bound_attempt(
                    user.id, payload.bound_attempt_id
                )
                if existing is not None:
                    return ConversationDetailRead.model_validate(existing)

            title = (payload.title or "").strip()
            if not title:
                if payload.scene == SCENE_WORKBENCH:
                    title = "教研助教对话"
                elif payload.scene == SCENE_MISTAKE_FIX:
                    title = "错题订正辅导"
                else:
                    title = "新对话"

            conv = await repos.conversations.add(
                Conversation(
                    user_id=user.id,
                    agent_kind=payload.agent_kind,
                    scene=payload.scene,
                    bound_attempt_id=payload.bound_attempt_id,
                    bound_lesson_id=payload.bound_lesson_id,
                    title=title[:120],
                    messages=[],
                    ui_messages=[],
                )
            )
            return ConversationDetailRead.model_validate(conv)

    async def get_conversation(
        self,
        user: User,
        conversation_id: uuid.UUID,
    ) -> ConversationDetailRead:
        async with self._uow.begin() as repos:
            conv = await repos.conversations.get(conversation_id)
            if conv is None or conv.user_id != user.id:
                raise NotFoundError("会话不存在")
            return ConversationDetailRead.model_validate(conv)

    async def delete_conversation(
        self,
        user: User,
        conversation_id: uuid.UUID,
    ) -> None:
        async with self._uow.begin() as repos:
            conv = await repos.conversations.get(conversation_id)
            if conv is None or conv.user_id != user.id:
                raise NotFoundError("会话不存在")
            await repos.conversations.delete(conv)

    @staticmethod
    def parse_json_body(raw_body: bytes) -> dict[str, Any]:
        try:
            data = json.loads(raw_body)
        except (ValueError, UnicodeDecodeError) as err:
            raise BadRequestError("非法 JSON 请求体") from err
        if not isinstance(data, dict):
            raise BadRequestError("请求体必须为 JSON 对象")
        return data

    @staticmethod
    def extract_latest_user_text(body: dict[str, Any]) -> str | None:
        msgs = body.get("messages")
        if not isinstance(msgs, list):
            return None
        for msg in reversed(msgs):
            if not isinstance(msg, dict) or msg.get("role") != "user":
                continue
            for part in msg.get("parts") or []:
                if isinstance(part, dict) and part.get("type") == "text":
                    txt = str(part.get("text") or "").strip()
                    if txt:
                        return txt
        return None

    async def _enrich_last_user_message(
        self,
        user: User,
        body: dict[str, Any],
    ) -> tuple[bytes, str | None]:
        msgs = body.get("messages")
        if not isinstance(msgs, list) or not msgs:
            raise UnprocessableError("缺少对话消息")
        last_msg = msgs[-1]
        if not isinstance(last_msg, dict) or last_msg.get("role") != "user":
            raise UnprocessableError("最后一条消息必须是 user")

        parts: list[dict[str, Any]] = [
            p
            for p in (last_msg.get("parts") or [])
            if isinstance(p, dict) and p.get("type") != "file"
        ]

        sel = body.get("selection_context")
        if isinstance(sel, str) and sel.strip():
            parts.append(
                {
                    "type": "text",
                    "text": f"\n\n【教材划词摘录参考】\n{sel.strip()}",
                }
            )

        raw_file_ids = body.get("attached_file_ids")
        file_uuids: list[uuid.UUID] = []
        if isinstance(raw_file_ids, list):
            for raw_fid in raw_file_ids[:6]:
                try:
                    file_uuids.append(uuid.UUID(str(raw_fid)))
                except ValueError:
                    continue

        if file_uuids:
            async with self._uow.begin() as repos:
                recs = await repos.files.list_by_ids(file_uuids)
            rec_map = {r.id: r for r in recs}
            image_recs = []
            for fid in file_uuids:
                rec = rec_map.get(fid)
                if rec is None:
                    raise NotFoundError(f"附件文件不存在: {fid}")
                if user.role != ROLE_TEACHER and rec.uploader_id != user.id:
                    raise ForbiddenError("无权使用他人上传的附件")
                ext = Path(rec.original_name).suffix.lower()
                if ext in ALLOWED_IMAGE_EXTENSIONS:
                    image_recs.append(rec)
                else:
                    parts.append(
                        {
                            "type": "text",
                            "text": (
                                f"\n[已上传教学文档 file_id={rec.id} "
                                f"purpose={rec.purpose} filename={rec.original_name}]"
                            ),
                        }
                    )

            if image_recs:
                raw_images = await asyncio.gather(
                    *(self._oss.get_bytes(rec.oss_key) for rec in image_recs)
                )
                for rec, img_bytes in zip(image_recs, raw_images, strict=True):
                    b64 = base64.b64encode(img_bytes).decode("ascii")
                    parts.append({"type": "text", "text": f"\n[附图: {rec.original_name}]"})
                    parts.append(
                        {
                            "type": "file",
                            "mediaType": rec.mime_type,
                            "filename": rec.original_name,
                            "url": f"data:{rec.mime_type};base64,{b64}",
                        }
                    )

        last_msg["parts"] = parts
        clean_payload: dict[str, Any] = {
            "id": body.get("id"),
            "messages": msgs,
            "trigger": body.get("trigger") or "submit-message",
        }
        if body.get("messageId") is not None:
            clean_payload["messageId"] = body["messageId"]
        latest_text = self.extract_latest_user_text(clean_payload)
        return json.dumps(clean_payload, ensure_ascii=False).encode("utf-8"), latest_text

    async def persist_messages(
        self,
        conversation_id: uuid.UUID,
        all_messages: Sequence[ModelMessage],
    ) -> None:
        repaired = repair_dangling_tool_calls(sanitize_messages_for_storage(all_messages))
        raw_msgs = ModelMessagesTypeAdapter.dump_python(repaired, mode="json")
        ui_objs = VercelAIAdapter.dump_messages(repaired, sdk_version=VERCEL_AI_SDK_VERSION)
        ui_msgs = [m.model_dump(mode="json", by_alias=True, exclude_none=True) for m in ui_objs]
        async with self._uow.begin() as repos:
            conv = await repos.conversations.get(conversation_id)
            if conv is not None:
                conv.messages = raw_msgs
                conv.ui_messages = ui_msgs

    async def prepare_chat_stream(
        self,
        user: User,
        raw_body: bytes,
        accept: str | None,
    ) -> PreparedChatStream:
        body = self.parse_json_body(raw_body)
        try:
            conversation_id = uuid.UUID(str(body.get("id")))
        except (ValueError, TypeError) as err:
            raise BadRequestError("缺少合法会话 ID") from err

        enriched_raw, latest_text = await self._enrich_last_user_message(user, body)

        async with self._uow.begin() as repos:
            conv = await repos.conversations.get(conversation_id)
            if conv is None or conv.user_id != user.id:
                raise NotFoundError("会话不存在")
            expected = self._expected_agent_kind(user)
            if conv.agent_kind != expected:
                raise ForbiddenError("无权使用该智能体")
            if conv.title in UNTITLED_CONVERSATION_TITLES and not conv.messages and latest_text:
                conv.title = latest_text.splitlines()[0][:AUTO_TITLE_MAX_LEN]
            history = repair_dangling_tool_calls(
                ModelMessagesTypeAdapter.validate_python(conv.messages or [])
            )
            conv_scene = conv.scene
            conv_agent_kind = conv.agent_kind
            bound_attempt_id = conv.bound_attempt_id
            bound_lesson_id = conv.bound_lesson_id

        if latest_text:
            await self.persist_messages(
                conversation_id,
                [*history, ModelRequest(parts=[UserPromptPart(content=latest_text)])],
            )

        persist_cb = partial(self.persist_messages, conversation_id)

        try:
            run_input = VercelAIAdapter.build_run_input(enriched_raw)
        except (ValidationError, UserError) as err:
            raise UnprocessableError(str(err)) from err

        if conv_agent_kind == AGENT_TEACHER:
            adapter: VercelAIAdapter[Any, str] = VercelAIAdapter(
                agent=self._get_teacher_agent(),
                run_input=run_input,
                accept=accept,
                manage_system_prompt="server",
                manage_message_history="server",
                sdk_version=VERCEL_AI_SDK_VERSION,
                allowed_file_url_schemes=frozenset({"data"}),
            )
            deps: Any = TeacherAgentDeps(
                user=user,
                conversation_id=conversation_id,
                uow=self._uow,
                oss=self._oss,
                textbook=self._textbook,
                settings=self._settings,
                persist_step=persist_cb,
            )
        else:
            adapter = VercelAIAdapter(
                agent=self._get_tutor_agent(),
                run_input=run_input,
                accept=accept,
                manage_system_prompt="server",
                manage_message_history="server",
                sdk_version=VERCEL_AI_SDK_VERSION,
                allowed_file_url_schemes=frozenset({"data"}),
            )
            deps = StudentTutorDeps(
                user=user,
                conversation_id=conversation_id,
                scene=conv_scene,
                bound_attempt_id=bound_attempt_id,
                bound_lesson_id=bound_lesson_id,
                uow=self._uow,
                oss=self._oss,
                textbook=self._textbook,
                settings=self._settings,
                persist_step=persist_cb,
            )

        event_stream_meta = adapter.build_event_stream()
        headers = dict(event_stream_meta.response_headers or {})

        async def _sse_generator() -> AsyncIterator[str]:
            try:
                with trace_agent_run(
                    name=conv_agent_kind,
                    user_id=str(user.id),
                    session_id=str(conversation_id),
                    tags=[conv_agent_kind, conv_scene],
                    user_input=latest_text,
                ) as trace_run:

                    async def _on_complete(result: AgentRunResult[Any]) -> None:
                        trace_run.set_output(result.output)
                        await persist_cb(list(result.all_messages()))

                    event_iter = adapter.run_stream(
                        message_history=history,
                        conversation_id=str(conversation_id),
                        deps=deps,
                        usage_limits=UsageLimits(request_limit=AGENT_REQUEST_LIMIT),
                        on_complete=_on_complete,
                    )
                    async for chunk in adapter.encode_stream(event_iter):
                        yield chunk
            except Exception:
                logger.exception(
                    "chat stream error",
                    extra={"conv_id": str(conversation_id), "agent_kind": conv_agent_kind},
                )
                raise
            finally:
                await flush_observability()

        return PreparedChatStream(
            media_type=event_stream_meta.content_type,
            headers=headers,
            body_stream=_sse_generator(),
        )
