from datetime import date

from app.core.constants import TASK_KIND_PREVIEW, TASK_KIND_REVIEW
from app.db.models import CourseMeta, Lesson, LessonTask
from app.infra.clients.oss_client import OssClient
from app.infra.repositories.course import CourseRepository
from app.infra.repositories.files import FileRepository
from app.infra.repositories.tasks import TaskRepository
from app.schemas.schedule import (
    ApplyScheduleRequest,
    CourseMetaRead,
    InspectCourseFilesRequest,
    InspectCourseFilesResponse,
    LessonScheduleRead,
    LessonUpdateRequest,
    ScheduleOverviewResponse,
)
from app.services.doc_parser import parse_syllabus_docx, parse_timetable_xlsx
from app.services.exceptions import BadRequestError, ExternalServiceError, NotFoundError


def compute_current_and_next_lesson(
    lessons: list[Lesson],
    today_iso: str | None = None,
) -> tuple[int | None, int | None]:
    if not lessons:
        return None, None
    today_str = today_iso or date.today().isoformat()
    passed = [ls.lesson_no for ls in lessons if ls.lesson_date <= today_str]
    upcoming = [ls.lesson_no for ls in lessons if ls.lesson_date >= today_str]
    current_no = passed[-1] if passed else None
    next_no = upcoming[0] if upcoming else lessons[-1].lesson_no
    return current_no, next_no


class ScheduleService:
    def __init__(
        self,
        course: CourseRepository,
        tasks: TaskRepository,
        files: FileRepository,
        oss: OssClient,
    ) -> None:
        self._course = course
        self._tasks = tasks
        self._files = files
        self._oss = oss

    async def inspect_files(
        self,
        payload: InspectCourseFilesRequest,
    ) -> InspectCourseFilesResponse:
        offerings = []
        syllabus_sections = []
        syllabus_paragraphs: list[str] = []

        if payload.timetable_file_id is not None:
            tf = await self._files.get(payload.timetable_file_id)
            if tf is None:
                raise NotFoundError("课表文件记录不存在")
            try:
                raw = await self._oss.get_bytes(tf.oss_key)
            except Exception as err:
                raise ExternalServiceError("从 OSS 读取课表文件失败") from err
            offerings = parse_timetable_xlsx(raw)

        if payload.syllabus_file_id is not None:
            sf = await self._files.get(payload.syllabus_file_id)
            if sf is None:
                raise NotFoundError("授课计划文件记录不存在")
            try:
                raw = await self._oss.get_bytes(sf.oss_key)
            except Exception as err:
                raise ExternalServiceError("从 OSS 读取授课计划失败") from err
            syllabus_sections, syllabus_paragraphs = parse_syllabus_docx(raw)

        return InspectCourseFilesResponse(
            offerings=offerings,
            syllabus_sections=syllabus_sections,
            syllabus_paragraphs=syllabus_paragraphs,
        )

    async def get_overview(self) -> ScheduleOverviewResponse:
        meta = await self._course.get_meta()
        lessons = await self._course.list_lessons()
        all_tasks = await self._tasks.list_all_tasks()

        task_map: dict[tuple[str, str], LessonTask] = {
            (str(t.lesson_id), t.kind): t for t in all_tasks
        }
        current_no, next_no = compute_current_and_next_lesson(lessons)

        items: list[LessonScheduleRead] = []
        for lesson in lessons:
            lid = str(lesson.id)
            preview = task_map.get((lid, TASK_KIND_PREVIEW))
            review = task_map.get((lid, TASK_KIND_REVIEW))
            items.append(
                LessonScheduleRead(
                    id=lesson.id,
                    lesson_no=lesson.lesson_no,
                    week_no=lesson.week_no,
                    lesson_date=lesson.lesson_date,
                    weekday=lesson.weekday,
                    period_code=lesson.period_code,
                    classroom=lesson.classroom,
                    chapters_summary=lesson.chapters_summary,
                    teaching_requirements=lesson.teaching_requirements,
                    credit_hours=lesson.credit_hours,
                    has_briefing=lesson.preclass_briefing is not None,
                    preclass_briefing=lesson.preclass_briefing,
                    preview_task_id=preview.id if preview else None,
                    preview_status=preview.status if preview else None,
                    review_task_id=review.id if review else None,
                    review_status=review.status if review else None,
                )
            )
        return ScheduleOverviewResponse(
            course_meta=CourseMetaRead.model_validate(meta) if meta else None,
            current_lesson_no=current_no,
            next_lesson_no=next_no,
            lessons=items,
        )

    async def apply_schedule(self, payload: ApplyScheduleRequest) -> ScheduleOverviewResponse:
        nos = [item.lesson_no for item in payload.lessons]
        if len(nos) != len(set(nos)):
            raise BadRequestError("课次编号 lesson_no 不能重复")

        meta = CourseMeta(
            id=1,
            academic_term=payload.academic_term,
            course_code=payload.course_code,
            course_name=payload.course_name,
            cohort_label=payload.cohort_label,
            teacher_name=payload.teacher_name,
            syllabus_file_id=payload.syllabus_file_id,
            timetable_file_id=payload.timetable_file_id,
        )
        await self._course.save_meta(meta)

        lessons = [
            Lesson(
                lesson_no=item.lesson_no,
                week_no=item.week_no,
                lesson_date=item.lesson_date,
                weekday=item.weekday,
                period_code=item.period_code,
                classroom=item.classroom,
                chapters_summary=item.chapters_summary,
                teaching_requirements=item.teaching_requirements,
                credit_hours=item.credit_hours,
            )
            for item in sorted(payload.lessons, key=lambda x: x.lesson_no)
        ]
        await self._course.replace_lessons(lessons)
        return await self.get_overview()

    async def update_lesson(
        self,
        lesson_no: int,
        payload: LessonUpdateRequest,
    ) -> LessonScheduleRead:
        lesson = await self._course.get_lesson_by_no(lesson_no)
        if lesson is None:
            raise NotFoundError(f"第 {lesson_no} 讲不存在")

        updates = payload.model_dump(exclude_none=True)
        for field, value in updates.items():
            setattr(lesson, field, value)

        preview = await self._tasks.get_task_by_lesson_kind(lesson.id, TASK_KIND_PREVIEW)
        review = await self._tasks.get_task_by_lesson_kind(lesson.id, TASK_KIND_REVIEW)
        return LessonScheduleRead(
            id=lesson.id,
            lesson_no=lesson.lesson_no,
            week_no=lesson.week_no,
            lesson_date=lesson.lesson_date,
            weekday=lesson.weekday,
            period_code=lesson.period_code,
            classroom=lesson.classroom,
            chapters_summary=lesson.chapters_summary,
            teaching_requirements=lesson.teaching_requirements,
            credit_hours=lesson.credit_hours,
            has_briefing=lesson.preclass_briefing is not None,
            preclass_briefing=lesson.preclass_briefing,
            preview_task_id=preview.id if preview else None,
            preview_status=preview.status if preview else None,
            review_task_id=review.id if review else None,
            review_status=review.status if review else None,
        )
