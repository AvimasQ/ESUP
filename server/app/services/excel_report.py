"""Формирование Excel-отчёта по посещаемости."""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from ..constants import status_label
from ..models import Attendance, Group, ScheduleEntry, User
from .rating import compute_stats

HEADER_FILL = PatternFill("solid", fgColor="1D4ED8")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
TITLE_FONT = Font(bold=True, size=15, color="0F172A")
SUBTLE_FONT = Font(color="64748B", size=10)
BORDER = Border(
    left=Side(style="thin", color="E2E8F0"),
    right=Side(style="thin", color="E2E8F0"),
    top=Side(style="thin", color="E2E8F0"),
    bottom=Side(style="thin", color="E2E8F0"),
)


def _style_header(sheet, row: int, columns: int) -> None:
    for col in range(1, columns + 1):
        cell = sheet.cell(row=row, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER


def _autosize(sheet, widths: list[int]) -> None:
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def _filters_text(
    group: Group | None,
    teacher: User | None,
    discipline_name: str | None,
    date_from: date | None,
    date_to: date | None,
    stream: str | None,
    course: int | None,
) -> str:
    parts = []
    if group:
        parts.append(f"группа: {group.name}")
    if stream:
        parts.append(f"поток: {stream}")
    if course:
        parts.append(f"курс: {course}")
    if discipline_name:
        parts.append(f"предмет: {discipline_name}")
    if teacher:
        parts.append(f"преподаватель: {teacher.full_name}")
    if date_from:
        parts.append(f"с {date_from.strftime('%d.%m.%Y')}")
    if date_to:
        parts.append(f"по {date_to.strftime('%d.%m.%Y')}")
    return "; ".join(parts) if parts else "все данные"


def build_attendance_report(
    db: Session,
    actor: User,
    group_id: int | None = None,
    stream: str | None = None,
    course: int | None = None,
    teacher_id: int | None = None,
    discipline_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[BytesIO, str]:
    if actor.role == "teacher":
        teacher_id = actor.id
    elif actor.role not in {"admin", "tech"}:
        raise PermissionError("Отчёт доступен преподавателям и администрации")

    query = db.query(ScheduleEntry).filter(ScheduleEntry.is_cancelled.is_(False))
    if group_id:
        query = query.filter(ScheduleEntry.group_id == group_id)
    if stream or course:
        query = query.join(Group, Group.id == ScheduleEntry.group_id)
        if stream:
            query = query.filter(Group.stream == stream)
        if course:
            query = query.filter(Group.course == course)
    if teacher_id:
        query = query.filter(ScheduleEntry.teacher_id == teacher_id)
    if discipline_id:
        query = query.filter(ScheduleEntry.discipline_id == discipline_id)
    if date_from:
        query = query.filter(ScheduleEntry.date >= date_from)
    if date_to:
        query = query.filter(ScheduleEntry.date <= date_to)
    now = datetime.now()
    lessons = [
        entry
        for entry in query.order_by(
            ScheduleEntry.date, ScheduleEntry.start_time
        ).all()
        if datetime.combine(entry.date, entry.end_time) <= now
    ]

    group_ids = sorted({entry.group_id for entry in lessons})
    groups = {
        group.id: group
        for group in db.query(Group).filter(Group.id.in_(group_ids)).all()
    } if group_ids else {}
    students_by_group: dict[int, list[User]] = {gid: [] for gid in group_ids}
    if group_ids:
        for student in (
            db.query(User)
            .filter(
                User.role == "student",
                User.is_active.is_(True),
                User.group_id.in_(group_ids),
            )
            .order_by(User.full_name)
            .all()
        ):
            students_by_group.setdefault(student.group_id, []).append(student)

    lesson_ids = [entry.id for entry in lessons]
    attendance_rows = (
        db.query(Attendance).filter(Attendance.lesson_id.in_(lesson_ids)).all()
        if lesson_ids
        else []
    )
    att_map = {(row.lesson_id, row.student_id): row for row in attendance_rows}

    def relevant_students(entry: ScheduleEntry) -> list[User]:
        students = students_by_group.get(entry.group_id, [])
        if not entry.subgroup:
            return students
        return [
            student
            for student in students
            if not student.subgroup or student.subgroup == entry.subgroup
        ]

    # Сводка по студентам
    summary_rows = []
    for group_id_value in group_ids:
        group = groups.get(group_id_value)
        group_lessons = [e for e in lessons if e.group_id == group_id_value]
        for student in students_by_group.get(group_id_value, []):
            student_lessons = [
                entry
                for entry in group_lessons
                if not entry.subgroup
                or not student.subgroup
                or entry.subgroup == student.subgroup
            ]
            stats = compute_stats(student, student_lessons, att_map)
            summary_rows.append((group, student, stats))

    wb = Workbook()
    ws = wb.active
    ws.title = "Сводка"

    teacher = db.get(User, teacher_id) if teacher_id else None
    group_obj = db.get(Group, group_id) if group_id else None
    discipline_name = None
    if discipline_id:
        from ..models import Discipline

        discipline = db.get(Discipline, discipline_id)
        discipline_name = discipline.name if discipline else None

    ws.merge_cells("A1:H1")
    ws["A1"] = "Отчёт по посещаемости"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A2:H2")
    ws["A2"] = _filters_text(
        group_obj, teacher, discipline_name, date_from, date_to, stream, course
    )
    ws["A2"].font = SUBTLE_FONT
    ws.merge_cells("A3:H3")
    ws["A3"] = f"Сформирован: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    ws["A3"].font = SUBTLE_FONT

    headers = [
        "Группа",
        "Студент",
        "Подгруппа",
        "Всего пар",
        "Посещено",
        "Пропущено",
        "Уважительных",
        "Посещаемость, %",
        "Стрик",
    ]
    header_row = 5
    for index, title in enumerate(headers, start=1):
        ws.cell(row=header_row, column=index, value=title)
    _style_header(ws, header_row, len(headers))

    for row_index, (group, student, stats) in enumerate(summary_rows, start=header_row + 1):
        values = [
            group.name if group else "—",
            student.full_name,
            student.subgroup or "—",
            stats["total"],
            stats["attended"],
            stats["absent"],
            stats["excused"],
            stats["percentage"],
            stats["current_streak"],
        ]
        for col_index, value in enumerate(values, start=1):
            cell = ws.cell(row=row_index, column=col_index, value=value)
            cell.border = BORDER
            if col_index == 8:
                cell.number_format = "0.0"
        if student.id == actor.id:
            for col_index in range(1, len(headers) + 1):
                ws.cell(row=row_index, column=col_index).fill = PatternFill(
                    "solid", fgColor="DBEAFE"
                )

    if not summary_rows:
        ws.merge_cells(
            start_row=header_row + 1,
            start_column=1,
            end_row=header_row + 1,
            end_column=len(headers),
        )
        ws.cell(row=header_row + 1, column=1, value="Нет данных за выбранный период")
        ws.cell(row=header_row + 1, column=1).font = SUBTLE_FONT

    ws.freeze_panes = f"A{header_row + 1}"
    ws.auto_filter.ref = f"A{header_row}:I{max(header_row, header_row + len(summary_rows))}"
    _autosize(ws, [16, 34, 11, 12, 12, 12, 14, 16, 10])

    # Детализация
    detail = wb.create_sheet("Детализация")
    detail_headers = [
        "Дата",
        "День",
        "Пара",
        "Время",
        "Группа",
        "Предмет",
        "Тип",
        "Преподаватель",
        "Аудитория",
        "Подгруппа",
        "Студент",
        "Статус",
        "Комментарий",
        "Отметил",
        "Когда",
    ]
    detail.merge_cells("A1:O1")
    detail["A1"] = "Детализация посещаемости"
    detail["A1"].font = TITLE_FONT
    detail.merge_cells("A2:O2")
    detail["A2"] = _filters_text(
        group_obj, teacher, discipline_name, date_from, date_to, stream, course
    )
    detail["A2"].font = SUBTLE_FONT
    for index, title in enumerate(detail_headers, start=1):
        detail.cell(row=4, column=index, value=title)
    _style_header(detail, 4, len(detail_headers))

    detail_row = 5
    weekday_names = [
        "Понедельник",
        "Вторник",
        "Среда",
        "Четверг",
        "Пятница",
        "Суббота",
        "Воскресенье",
    ]
    for entry in lessons:
        for student in relevant_students(entry):
            record = att_map.get((entry.id, student.id))
            values = [
                entry.date.strftime("%d.%m.%Y"),
                weekday_names[entry.date.weekday()],
                entry.pair_number,
                f"{entry.start_time.strftime('%H:%M')}–{entry.end_time.strftime('%H:%M')}",
                entry.group.name,
                entry.discipline.name,
                entry.lesson_type,
                entry.teacher.full_name if entry.teacher else "—",
                entry.room or "—",
                entry.subgroup or "—",
                student.full_name,
                status_label(record.status) if record else "Не отмечено",
                record.comment if record and record.comment else "",
                record.marked_by.full_name
                if record and record.marked_by
                else "—",
                record.marked_at.strftime("%d.%m.%Y %H:%M")
                if record and record.marked_at
                else "",
            ]
            for col_index, value in enumerate(values, start=1):
                cell = detail.cell(row=detail_row, column=col_index, value=value)
                cell.border = BORDER
                cell.alignment = Alignment(vertical="top", wrap_text=False)
            detail_row += 1

    if detail_row == 5:
        detail.merge_cells("A5:O5")
        detail.cell(row=5, column=1, value="Нет данных за выбранный период")
        detail.cell(row=5, column=1).font = SUBTLE_FONT

    detail.freeze_panes = "A5"
    detail.auto_filter.ref = f"A4:O{max(4, detail_row - 1)}"
    _autosize(
        detail,
        [12, 12, 7, 13, 15, 28, 14, 24, 15, 10, 30, 18, 28, 24, 17],
    )

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    suffix = datetime.now().strftime("%Y%m%d_%H%M")
    return output, f"attendance_report_{suffix}.xlsx"
