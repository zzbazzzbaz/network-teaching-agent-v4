from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.constants import (
    DEFAULT_TEACHER_DISPLAY_NAME,
    DEFAULT_TEACHER_INITIAL_PASSWORD_HASH,
    DEFAULT_TEACHER_USERNAME,
    ROLE_TEACHER,
)

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "uploaded_files",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "uploader_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("purpose", sa.String(32), nullable=False),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(120), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("oss_key", sa.String(512), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("oss_key", name="uq_uploaded_files_oss_key"),
    )
    op.create_index("ix_uploaded_files_uploader_id", "uploaded_files", ["uploader_id"])

    op.create_table(
        "course_meta",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("academic_term", sa.String(64), nullable=False),
        sa.Column("course_code", sa.String(64), nullable=False),
        sa.Column("course_name", sa.String(128), nullable=False),
        sa.Column("cohort_label", sa.String(128), nullable=False),
        sa.Column("teacher_name", sa.String(64), nullable=False),
        sa.Column(
            "syllabus_file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("uploaded_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "timetable_file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("uploaded_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "lessons",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("lesson_no", sa.Integer(), nullable=False),
        sa.Column("week_no", sa.Integer(), nullable=False),
        sa.Column("lesson_date", sa.String(16), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("period_code", sa.String(16), nullable=False),
        sa.Column("classroom", sa.String(64), nullable=False),
        sa.Column("chapters_summary", sa.Text(), nullable=False),
        sa.Column("teaching_requirements", sa.Text(), nullable=False),
        sa.Column("credit_hours", sa.Integer(), nullable=False),
        sa.Column("preclass_briefing", postgresql.JSONB(), nullable=True),
    )
    op.create_index("ix_lessons_lesson_no", "lessons", ["lesson_no"], unique=True)

    op.create_table(
        "lesson_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "lesson_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("lessons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("guide_markdown", sa.Text(), nullable=True),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("lesson_id", "kind", name="uq_lesson_tasks_lesson_kind"),
    )
    op.create_index("ix_lesson_tasks_lesson_id", "lesson_tasks", ["lesson_id"])

    op.create_table(
        "task_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "task_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("lesson_tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("order_no", sa.Integer(), nullable=False),
        sa.Column("question_type", sa.String(24), nullable=False),
        sa.Column("chapter_code", sa.String(64), nullable=False),
        sa.Column("knowledge_tag", sa.String(128), nullable=False),
        sa.Column("stem", sa.Text(), nullable=False),
        sa.Column("options", postgresql.JSONB(), nullable=True),
        sa.Column("correct_answer", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("rubric", postgresql.JSONB(), nullable=True),
        sa.Column("source_ref", sa.String(255), nullable=True),
    )
    op.create_index("ix_task_questions_task_id", "task_questions", ["task_id"])

    op.create_table(
        "task_submissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "task_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("lesson_tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("preclass_question", sa.Text(), nullable=True),
        sa.Column("objective_score_rate", sa.Float(), nullable=False),
        sa.Column("total_score_rate", sa.Float(), nullable=False),
        sa.Column("pending_mistake_count", sa.Integer(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("task_id", "student_id", name="uq_task_submissions_task_student"),
    )
    op.create_index("ix_task_submissions_task_id", "task_submissions", ["task_id"])
    op.create_index("ix_task_submissions_student_id", "task_submissions", ["student_id"])

    op.create_table(
        "question_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_kind", sa.String(20), nullable=False),
        sa.Column(
            "submission_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("task_submissions.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "task_question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("task_questions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("chapter_code", sa.String(64), nullable=False),
        sa.Column("knowledge_tag", sa.String(128), nullable=False),
        sa.Column("question_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column("answer_image_file_ids", postgresql.JSONB(), nullable=False),
        sa.Column("verdict", sa.String(20), nullable=False),
        sa.Column("score_rate", sa.Float(), nullable=False),
        sa.Column("ai_feedback", sa.Text(), nullable=False),
        sa.Column("mistake_status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_question_attempts_student_id", "question_attempts", ["student_id"])
    op.create_index("ix_question_attempts_chapter_code", "question_attempts", ["chapter_code"])
    op.create_index("ix_question_attempts_mistake_status", "question_attempts", ["mistake_status"])

    op.create_table(
        "conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_kind", sa.String(32), nullable=False),
        sa.Column("scene", sa.String(32), nullable=False),
        sa.Column(
            "bound_attempt_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("question_attempts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "bound_lesson_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("lessons.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("messages", postgresql.JSONB(), nullable=False),
        sa.Column("ui_messages", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conversations_user_id", "conversations", ["user_id"])

    op.execute(
        sa.text(
            """
            INSERT INTO users (
                id, username, display_name, role, password_hash,
                must_change_password, is_active, created_at
            )
            VALUES (
                gen_random_uuid(), :username, :display_name, :role, :password_hash,
                false, true, NOW()
            )
            ON CONFLICT (username) DO NOTHING
            """
        ).bindparams(
            username=DEFAULT_TEACHER_USERNAME,
            display_name=DEFAULT_TEACHER_DISPLAY_NAME,
            role=ROLE_TEACHER,
            password_hash=DEFAULT_TEACHER_INITIAL_PASSWORD_HASH,
        )
    )


def downgrade() -> None:
    op.drop_table("conversations")
    op.drop_table("question_attempts")
    op.drop_table("task_submissions")
    op.drop_table("task_questions")
    op.drop_table("lesson_tasks")
    op.drop_table("lessons")
    op.drop_table("course_meta")
    op.drop_table("uploaded_files")
    op.drop_table("users")
    _: Any = None
