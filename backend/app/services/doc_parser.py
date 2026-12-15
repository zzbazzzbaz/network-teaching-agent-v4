import io
import re
from typing import Any

import openpyxl
from docx import Document

from app.schemas.schedule import (
    ParsedSyllabusRow,
    ParsedSyllabusSection,
    ParsedTimetableOffering,
    ParsedTimetableSession,
)
from app.services.exceptions import BadRequestError

_WEEKDAY_MAP = {
    "一": 1,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "日": 7,
    "天": 7,
}


def _cell_str(value: Any) -> str:
    if value is None:
        return ""
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def _parse_int(value: Any, default: int = 0) -> int:
    text = _cell_str(value)
    match = re.search(r"\d+", text)
    return int(match.group()) if match else default


def _parse_weekday(value: Any) -> int:
    text = _cell_str(value)
    match = re.search(r"[1-7]", text)
    if match:
        return int(match.group())
    for ch, num in _WEEKDAY_MAP.items():
        if ch in text:
            return num
    return 1


def parse_timetable_xlsx(data: bytes) -> list[ParsedTimetableOffering]:
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as err:
        raise BadRequestError("无法读取 .xlsx 课表文件，请确认文件未损坏") from err

    ws = wb.active
    if ws is None:
        raise BadRequestError("课表工作簿中没有活动工作表")

    rows_iter = ws.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration as err:
        raise BadRequestError("课表文件为空") from err

    headers = [_cell_str(col) for col in header_row]
    col_idx = {name: i for i, name in enumerate(headers) if name}
    required_cols = ("开课编号", "课程名称", "星期", "节次", "上课地点", "周次", "教学环节", "日期")
    missing = [name for name in required_cols if name not in col_idx]
    if missing:
        raise BadRequestError(f"课表缺少必要列: {', '.join(missing)}")

    def pick(row: tuple[Any, ...], name: str) -> str:
        idx = col_idx.get(name)
        if idx is None or idx >= len(row):
            return ""
        return _cell_str(row[idx])

    grouped: dict[str, dict[str, Any]] = {}
    for row in rows_iter:
        if not row or pick(row, "教学环节") != "理论":
            continue
        code = pick(row, "开课编号")
        if not code:
            continue
        entry = grouped.setdefault(
            code,
            {
                "course_code": code,
                "academic_term": pick(row, "学年学期") or "未知学期",
                "course_name": pick(row, "课程名称") or "计算机网络原理",
                "cohort_label": pick(row, "教学班名称") or code,
                "teacher_name": pick(row, "授课教师") or "任课教师",
                "raw_sessions": [],
            },
        )
        entry["raw_sessions"].append(
            (
                pick(row, "日期"),
                pick(row, "节次"),
                _parse_int(pick(row, "课序"), 999),
                {
                    "week_no": max(1, _parse_int(pick(row, "周次"), 1)),
                    "lesson_date": pick(row, "日期"),
                    "weekday": _parse_weekday(pick(row, "星期")),
                    "period_code": pick(row, "节次") or "0102",
                    "classroom": pick(row, "上课地点") or "待定",
                    "content_brief": pick(row, "授课内容简介") or None,
                },
            )
        )

    offerings: list[ParsedTimetableOffering] = []
    for entry in grouped.values():
        sorted_raw = sorted(entry["raw_sessions"], key=lambda item: (item[0], item[1], item[2]))
        sessions = [
            ParsedTimetableSession(lesson_no=i, **payload)
            for i, (_, _, _, payload) in enumerate(sorted_raw, start=1)
        ]
        offerings.append(
            ParsedTimetableOffering(
                course_code=entry["course_code"],
                academic_term=entry["academic_term"],
                course_name=entry["course_name"],
                cohort_label=entry["cohort_label"],
                teacher_name=entry["teacher_name"],
                theory_session_count=len(sessions),
                total_credit_hours=len(sessions) * 2,
                sessions=sessions,
            )
        )
    offerings.sort(key=lambda o: o.course_code)
    return offerings


def parse_syllabus_docx(data: bytes) -> tuple[list[ParsedSyllabusSection], list[str]]:
    try:
        doc = Document(io.BytesIO(data))
    except Exception as err:
        raise BadRequestError("无法读取 .docx 授课计划，请确认文件为标准 .docx 格式") from err

    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    sections: list[ParsedSyllabusSection] = []

    for tbl_idx, table in enumerate(doc.tables):
        parsed_rows: list[ParsedSyllabusRow] = []
        for r_idx, row in enumerate(table.rows):
            cells: list[str] = []
            prev: str | None = None
            for cell in row.cells:
                txt = re.sub(r"\s+", " ", cell.text).strip()
                if txt != prev:
                    cells.append(txt)
                    prev = txt
            if not any(cells):
                continue
            joined_head = "".join(cells[:3])
            if r_idx == 0 and any(k in joined_head for k in ("周次", "章节", "教学要求", "摘要")):
                continue
            week_hint = cells[0] if len(cells) > 0 else ""
            summary = cells[1] if len(cells) > 1 else ""
            req = cells[2] if len(cells) > 2 else ""
            hours = cells[3] if len(cells) > 3 else ""
            if not summary and not req:
                continue
            parsed_rows.append(
                ParsedSyllabusRow(
                    week_hint=week_hint,
                    chapters_summary=summary,
                    teaching_requirements=req,
                    hours_text=hours,
                )
            )
        if parsed_rows:
            sections.append(
                ParsedSyllabusSection(
                    header_lines=[p for p in paragraphs if p][:5] if tbl_idx == 0 else [],
                    rows=parsed_rows,
                )
            )

    return sections, paragraphs[:120]
