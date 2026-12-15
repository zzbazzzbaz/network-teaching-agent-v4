from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infra.repositories.conversations import ConversationRepository
from app.infra.repositories.course import CourseRepository
from app.infra.repositories.files import FileRepository
from app.infra.repositories.submissions import SubmissionRepository
from app.infra.repositories.tasks import TaskRepository
from app.infra.repositories.users import UserRepository


@dataclass(slots=True)
class RepoBundle:
    users: UserRepository
    files: FileRepository
    course: CourseRepository
    tasks: TaskRepository
    submissions: SubmissionRepository
    conversations: ConversationRepository


class UnitOfWork:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[RepoBundle]:
        async with self._session_factory.begin() as session:
            yield RepoBundle(
                users=UserRepository(session),
                files=FileRepository(session),
                course=CourseRepository(session),
                tasks=TaskRepository(session),
                submissions=SubmissionRepository(session),
                conversations=ConversationRepository(session),
            )
