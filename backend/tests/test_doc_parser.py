from pathlib import Path

import pytest

from app.services.doc_parser import parse_syllabus_docx, parse_timetable_xlsx
from app.services.exceptions import BadRequestError

DOCS_DIR = Path(__file__).resolve().parents[2] / "docs"


def test_parse_real_timetable_xlsx() -> None:
    xlsx_path = DOCS_DIR / "全校课表导出.xlsx"
    offerings = parse_timetable_xlsx(xlsx_path.read_bytes())

    by_code = {o.course_code: o for o in offerings}
    assert set(by_code) == {"11183491", "11186825"}

    for code in ("11183491", "11186825"):
        offering = by_code[code]
        assert offering.theory_session_count == 16
        assert offering.total_credit_hours == 32
        assert [s.lesson_no for s in offering.sessions] == list(range(1, 17))
        dates = [s.lesson_date for s in offering.sessions]
        assert dates == sorted(dates)


def test_parse_real_syllabus_docx() -> None:
    docx_path = DOCS_DIR / "授课计划-计算机网络原理-计科.docx"
    sections, paragraphs = parse_syllabus_docx(docx_path.read_bytes())

    assert len(sections) == 2
    assert len(sections[0].rows) > 30
    assert any("计算机网络原理" in p for p in paragraphs)


def test_parse_corrupt_xlsx_raises_bad_request() -> None:
    with pytest.raises(BadRequestError):
        parse_timetable_xlsx(b"not-a-valid-xlsx")
