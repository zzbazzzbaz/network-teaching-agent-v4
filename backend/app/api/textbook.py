from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from app.schemas.textbook import (
    Exam408QuestionHit,
    TextbookChapter,
    TextbookSearchHit,
    TextbookSectionDetail,
)
from app.services.textbook_service import TextbookService

router = APIRouter(prefix="/api/textbook", tags=["textbook"])
_service = TextbookService()


@router.get("/toc")
async def list_toc() -> list[TextbookChapter]:
    return _service.get_toc()


@router.get("/search")
async def search_textbook(q: str = Query(min_length=1, max_length=100)) -> list[TextbookSearchHit]:
    return _service.search_textbook(q)


@router.get("/exam408")
async def search_exam408(
    q: str = Query(default="", max_length=100),
    chapter: str | None = Query(default=None),
) -> list[Exam408QuestionHit]:
    return _service.search_exam408(q, chapter_filter=chapter)


@router.get("/sections/{section_id:path}")
async def read_section(section_id: str) -> TextbookSectionDetail:
    return _service.get_section(section_id)


@router.get("/figures/{figure_path:path}")
async def read_figure(figure_path: str) -> FileResponse:
    return FileResponse(_service.resolve_figure_path(figure_path))
