import pytest

from app.services.exceptions import NotFoundError
from app.services.textbook_service import TextbookService


def test_toc_and_section_figure_rewrite() -> None:
    service = TextbookService()
    toc = service.get_toc()
    assert len(toc) >= 6

    detail = service.get_section("03-数据链路层/3.2.2-PPP协议的帧格式.md")
    assert detail.section_code == "3.2.2"
    assert "/api/textbook/figures/computer-networks-8e/figures/" in detail.content_markdown
    assert "../figures/" not in detail.content_markdown


def test_search_textbook_and_exam408() -> None:
    service = TextbookService()
    tb_hits = service.search_textbook("CSMA/CD", limit=5)
    assert len(tb_hits) > 0

    exam_hits = service.search_exam408("CSMA", limit=5)
    assert len(exam_hits) > 0


def test_figure_path_traversal_rejected() -> None:
    service = TextbookService()
    with pytest.raises(NotFoundError):
        service.resolve_figure_path("../../core/config.py")
