from pydantic import BaseModel


class TextbookSectionMeta(BaseModel):
    section_id: str
    section_code: str
    title: str
    chapter: str
    book_pages: list[int]


class TextbookChapter(BaseModel):
    chapter: str
    sections: list[TextbookSectionMeta]


class TextbookSectionDetail(BaseModel):
    section_id: str
    section_code: str
    title: str
    chapter: str
    book_pages: list[int]
    content_markdown: str


class TextbookSearchHit(BaseModel):
    section_id: str
    title: str
    chapter: str
    snippet: str


class Exam408QuestionHit(BaseModel):
    question_id: str
    chapter: str
    year: int
    question_no: int
    title: str
    content_markdown: str
