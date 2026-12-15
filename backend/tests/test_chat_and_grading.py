from pydantic_ai.messages import (
    BinaryContent,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)

from app.core.config import Settings
from app.db.models import TaskQuestion
from app.services.agents.tutor_agent import create_tutor_agent
from app.services.chat_service import repair_dangling_tool_calls, sanitize_messages_for_storage
from app.services.grading_service import GradingService, normalize_objective_answer


def _dummy_settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://u:p@127.0.0.1:5432/db",
        cors_origins=["http://localhost:5173"],
        jwt_secret_key="secret",
        llm_base_url="https://api.example.com/v1",
        llm_api_key="key",
        llm_model="deepseek/deepseek-v4.1-flash",
        llm_vision_model="deepseek/deepseek-v4.1-flash",
        oss_endpoint="https://oss-cn-beijing.aliyuncs.com",
        oss_bucket="b",
        oss_access_key_id="ak",
        oss_access_key_secret="sk",
        langfuse_base_url="https://jp.cloud.langfuse.com",
        langfuse_public_key="pk",
        langfuse_secret_key="sk",
    )


def test_repair_dangling_tool_calls_inserts_interrupted_return() -> None:
    msgs = [
        ModelRequest(parts=[UserPromptPart(content="hi")]),
        ModelResponse(parts=[ToolCallPart(tool_name="read_section", args={}, tool_call_id="tc1")]),
    ]
    repaired = repair_dangling_tool_calls(msgs)
    assert len(repaired) == 3
    last = repaired[-1]
    assert isinstance(last, ModelRequest)
    assert isinstance(last.parts[0], ToolReturnPart)
    assert last.parts[0].tool_call_id == "tc1"
    assert last.parts[0].outcome == "interrupted"


def test_sanitize_messages_replaces_binary_images() -> None:
    msgs = [
        ModelRequest(
            parts=[
                UserPromptPart(
                    content=[
                        "请看这道题",
                        BinaryContent(
                            data=b"pngbytes", media_type="image/png", identifier="q1.png"
                        ),
                    ]
                )
            ]
        ),
        ModelResponse(parts=[TextPart(content="好的")]),
    ]
    sanitized = sanitize_messages_for_storage(msgs)
    req = sanitized[0]
    assert isinstance(req, ModelRequest)
    part = req.parts[0]
    assert isinstance(part, UserPromptPart)
    assert part.content == ["请看这道题", "[已上传图片附件: q1.png]"]


def test_quiz_student_tool_never_accepts_correct_answer() -> None:
    agent = create_tutor_agent(_dummy_settings())
    tool = agent._function_toolset.tools["quiz_student"]
    props = tool.tool_def.parameters_json_schema.get("properties", {})
    assert "correct_answer" not in props
    assert {"chapter_code", "knowledge_tag", "question_type", "stem", "options"} <= set(props)


def test_objective_grading_normalization() -> None:
    assert normalize_objective_answer("single_choice", "a. 160m") == "A"
    assert normalize_objective_answer("single_choice", "B") == "B"
    assert normalize_objective_answer("true_false", "对") == "TRUE"
    assert normalize_objective_answer("true_false", "错误") == "FALSE"

    q = TaskQuestion(
        question_type="single_choice",
        chapter_code="03",
        knowledge_tag="CSMA/CD",
        stem="test",
        options=["A. 1", "B. 2"],
        correct_answer="A",
        explanation="原因",
    )
    verdict, score, _, mistake_status = GradingService.grade_objective(q, "A. 1")
    assert verdict == "correct"
    assert score == 1.0
    assert mistake_status == "none"
