import re
from pathlib import Path

from app.schemas.textbook import (
    Exam408QuestionHit,
    TextbookChapter,
    TextbookSearchHit,
    TextbookSectionDetail,
    TextbookSectionMeta,
)
from app.services.exceptions import BadRequestError, NotFoundError

MATERIALS_DIR = Path(__file__).resolve().parents[1] / "resources" / "materials"
TEXTBOOK_DIR = MATERIALS_DIR / "computer-networks-8e"
EXAM408_DIR = MATERIALS_DIR / "exam-408" / "计算机网络"

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_FIGURE_LINK_RE = re.compile(r"(!\[[^\]]*\]\()(?:\.\./)+figures/([^)]+)\)")


def _natural_section_key(path: Path) -> tuple[int, list[int], str]:
    rel = path.relative_to(TEXTBOOK_DIR)
    chapter_part = rel.parts[0]
    chap_match = re.match(r"^(\d+)", chapter_part)
    chap_num = int(chap_match.group(1)) if chap_match else 999
    sec_match = re.match(r"^(\d+(?:\.\d+)*)", path.stem)
    nums = [int(x) for x in sec_match.group(1).split(".")] if sec_match else [999]
    return (chap_num, nums, path.name)


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    match = _FRONTMATTER_RE.match(raw)
    if not match:
        return {}, raw
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, raw[match.end() :]


def _parse_pages(raw_pages: str | None) -> list[int]:
    if not raw_pages:
        return []
    return [int(x) for x in re.findall(r"\d+", raw_pages)]


def _rewrite_textbook_images(markdown: str) -> str:
    return _FIGURE_LINK_RE.sub(
        r"\1/api/textbook/figures/computer-networks-8e/figures/\2)",
        markdown,
    )


def _rewrite_exam408_images(markdown: str) -> str:
    return _FIGURE_LINK_RE.sub(
        r"\1/api/textbook/figures/figures/\2)",
        markdown,
    )


class TextbookService:
    def _section_files(self) -> list[Path]:
        if not TEXTBOOK_DIR.is_dir():
            return []
        files = [
            p
            for p in TEXTBOOK_DIR.rglob("*.md")
            if p.parent != TEXTBOOK_DIR and p.name != "00-toc.md"
        ]
        files.sort(key=_natural_section_key)
        return files

    def _build_meta(self, path: Path) -> TextbookSectionMeta:
        raw = path.read_text(encoding="utf-8")
        meta, _ = _parse_frontmatter(raw)
        rel = path.relative_to(TEXTBOOK_DIR).as_posix()
        stem = path.stem
        fallback_code, _, fallback_title = stem.partition("-")
        section_code = meta.get("section") or fallback_code
        title = meta.get("title") or (fallback_title or stem)
        chapter = path.parent.name
        return TextbookSectionMeta(
            section_id=rel,
            section_code=section_code,
            title=title,
            chapter=chapter,
            book_pages=_parse_pages(meta.get("book_pages")),
        )

    def get_toc(self) -> list[TextbookChapter]:
        grouped: dict[str, list[TextbookSectionMeta]] = {}
        for path in self._section_files():
            item = self._build_meta(path)
            grouped.setdefault(item.chapter, []).append(item)
        return [
            TextbookChapter(chapter=chapter, sections=sections)
            for chapter, sections in grouped.items()
        ]

    def get_section(self, section_id: str) -> TextbookSectionDetail:
        cleaned = section_id.strip().lstrip("/")
        if not cleaned.endswith(".md"):
            cleaned = f"{cleaned}.md"
        candidate = (TEXTBOOK_DIR / cleaned).resolve()
        root = TEXTBOOK_DIR.resolve()
        if not candidate.is_relative_to(root) or not candidate.is_file():
            matches = [
                p
                for p in self._section_files()
                if p.relative_to(TEXTBOOK_DIR).as_posix().startswith(section_id.strip())
                or p.stem.startswith(section_id.strip())
            ]
            if not matches:
                raise NotFoundError(f"教材小节不存在: {section_id}")
            candidate = matches[0].resolve()

        raw = candidate.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        info = self._build_meta(candidate)
        return TextbookSectionDetail(
            section_id=info.section_id,
            section_code=info.section_code or meta.get("section", ""),
            title=info.title,
            chapter=info.chapter,
            book_pages=info.book_pages,
            content_markdown=_rewrite_textbook_images(body).strip(),
        )

    def search_textbook(self, query: str, limit: int = 8) -> list[TextbookSearchHit]:
        terms = [t.lower() for t in re.split(r"\s+", query.strip()) if t]
        if not terms:
            return []
        scored: list[tuple[int, TextbookSearchHit]] = []
        for path in self._section_files():
            raw = path.read_text(encoding="utf-8")
            _, body = _parse_frontmatter(raw)
            lowered = body.lower()
            score = sum(lowered.count(t) for t in terms)
            if path.stem.lower() in lowered or any(t in path.stem.lower() for t in terms):
                score += 5
            if score <= 0:
                continue
            info = self._build_meta(path)
            first_idx = min(
                (lowered.find(t) for t in terms if lowered.find(t) >= 0),
                default=0,
            )
            start = max(0, first_idx - 80)
            snippet = body[start : start + 260].replace("\n", " ").strip()
            scored.append(
                (
                    score,
                    TextbookSearchHit(
                        section_id=info.section_id,
                        title=f"{info.section_code} {info.title}".strip(),
                        chapter=info.chapter,
                        snippet=snippet,
                    ),
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [hit for _, hit in scored[:limit]]

    def search_exam408(
        self,
        query: str,
        *,
        chapter_filter: str | None = None,
        limit: int = 5,
    ) -> list[Exam408QuestionHit]:
        if not EXAM408_DIR.is_dir():
            return []
        terms = [t.lower() for t in re.split(r"\s+", query.strip()) if t]
        scored: list[tuple[int, Exam408QuestionHit]] = []
        for path in sorted(EXAM408_DIR.rglob("*.md")):
            chapter = path.parent.name
            if chapter_filter and chapter_filter.lower() not in chapter.lower():
                continue
            raw = path.read_text(encoding="utf-8")
            lowered = raw.lower()
            score = sum(lowered.count(t) for t in terms) if terms else 1
            if any(t in path.stem.lower() for t in terms):
                score += 5
            if score <= 0:
                continue
            parts = path.stem.split("-", 2)
            year = int(parts[0]) if parts and parts[0].isdigit() else 0
            q_no = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
            title = parts[2] if len(parts) > 2 else path.stem
            scored.append(
                (
                    score,
                    Exam408QuestionHit(
                        question_id=path.relative_to(EXAM408_DIR).as_posix(),
                        chapter=chapter,
                        year=year,
                        question_no=q_no,
                        title=title,
                        content_markdown=_rewrite_exam408_images(raw).strip(),
                    ),
                )
            )
        scored.sort(key=lambda item: (item[0], item[1].year), reverse=True)
        return [hit for _, hit in scored[:limit]]

    def resolve_figure_path(self, figure_path: str) -> Path:
        cleaned = figure_path.strip().lstrip("/")
        if not cleaned:
            raise BadRequestError("图片路径不能为空")
        candidate = (MATERIALS_DIR / cleaned).resolve()
        root = MATERIALS_DIR.resolve()
        if not candidate.is_relative_to(root) or not candidate.is_file():
            raise NotFoundError("教材插图不存在")
        return candidate
