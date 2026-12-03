"""Импорт расписания и списков студентов.

Поддерживаются:
- PDF с сеткой «дни × пары» (формат расписания СТАНКИНа);
- CSV/XLSX с построчным расписанием;
- CSV/XLSX со списком студентов.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy.orm import Session

from ..constants import DEFAULT_PASSWORDS, TIME_SLOTS
from ..models import Discipline, Group, ImportLog, ScheduleEntry, User
from ..security import hash_password, transliterate, unique_login

DAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота"]
COL_BOUNDS = [500, 2064, 3624, 5184, 6744, 8304, 9864, 11424, 13084]
DAY_BOUNDS = [1100, 2200, 3700, 5000, 6300, 7600, 8900]

TEACHER_RE = re.compile(
    r"([А-ЯЁ][а-яё-]+(?:\s+[А-ЯЁ][а-яё-]+)?\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.)"
)
TYPE_RE = re.compile(
    r"\b(Лекция|Семинар|Лабораторная|Практика|Экзамен|Зачёт|Консультация)\b"
)
DATE_SPEC_RE = re.compile(r"\[(.*?)\]", re.DOTALL)
GROUP_RE = re.compile(r"\b([А-ЯЁA-Z]{2,}-\d{2}-\d{2})\b")
LOWER_RE = re.compile(r"^[а-яё]")
UPPER_RE = re.compile(r"^[А-ЯЁA-Z]")
DIGIT_RE = re.compile(r"^\d")
DATE_TOKEN_RE = re.compile(r"^(\d{2})\.(\d{2})(?:-(\d{2})\.(\d{2}))?$")


@dataclass
class ParsedLesson:
    day: str
    pair: int
    start: str
    end: str
    subject: str
    teacher: str | None
    lesson_type: str
    room: str | None
    subgroup: str | None
    groups: list[str] = field(default_factory=list)
    dates: list[date] = field(default_factory=list)
    raw: str = ""

    def signature(self):
        return (
            self.day,
            self.subject,
            self.teacher,
            self.lesson_type,
            self.room,
            self.subgroup,
            tuple(self.groups),
            tuple(self.dates),
        )


@dataclass
class ParsedSchedule:
    kind: str  # "group" или "teacher"
    owner: str
    lessons: list[ParsedLesson] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _extract_title(items: list[tuple[float, float, str]]) -> str:
    parts: list[str] = []
    for y, x, text in sorted(items, key=lambda item: (item[0], item[1])):
        if not (200 < y < 1100 and 500 < x < 13084):
            continue
        if re.match(r"^\d{1,2}:\d{2}", text):
            continue
        if text.strip() in DAYS:
            continue
        parts.append(text.strip())
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def _detect_owner(title: str) -> tuple[str, str]:
    """Определяет, чьё расписание в PDF: группы или преподавателя."""
    text = re.sub(r"\s+", " ", title or "").strip()
    group_match = GROUP_RE.search(text)
    if group_match:
        return "group", group_match.group(1)

    teacher_match = TEACHER_RE.search(text)
    if teacher_match:
        return "teacher", teacher_match.group(1).strip()

    cleaned = re.sub(
        r"(?i)\bрасписание\b|\bпреподавател[ья]\b|\bзаняти[йя]\b|"
        r"\bна неделю\b|\bсеместр\w*\b|\bгрупп[аы]\b",
        " ",
        text,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,-—")
    if not cleaned or re.fullmatch(r"[\d.\s-]+", cleaned):
        return "teacher", ""
    return "teacher", cleaned


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def _extract_fragments(page) -> list[tuple[float, float, str]]:
    items: list[tuple[float, float, str]] = []

    def visitor(text, cm, tm, font_dict, font_size):
        value = text.strip()
        if value:
            items.append((tm[5], tm[4], value))

    page.extract_text(visitor_text=visitor)
    return items


def _group_cells(items):
    cells: dict[tuple[int, int], list[tuple[float, float, str]]] = {}
    for y, x, text in items:
        if not (500 < x < 13084 and 1100 < y < 8900):
            continue
        col = next(
            (i for i in range(8) if COL_BOUNDS[i] <= x < COL_BOUNDS[i + 1]), None
        )
        day = next(
            (i for i in range(6) if DAY_BOUNDS[i] <= y < DAY_BOUNDS[i + 1]), None
        )
        if col is None or day is None:
            continue
        cells.setdefault((day, col), []).append((y, x, text))
    return cells


def _is_date_continuation(line: str) -> bool:
    value = line.strip()
    return value.startswith(("[", "к.н", "ч.н")) or bool(
        re.match(r"^\d{2}\.\d{2}", value)
    )


def _split_blocks(lines) -> list[list[str]]:
    blocks: list[list[str]] = []
    current: list[str] | None = None
    # В этом PDF координата y растёт вниз, поэтому сортируем по возрастанию.
    for _, _, line in sorted(lines):
        value = line.strip()
        if not value:
            continue
        if current is None:
            current = [value]
            continue
        joined = " ".join(current)
        has_type = bool(TYPE_RE.search(joined))
        starts_new = False
        if LOWER_RE.match(value):
            starts_new = False
        elif _is_date_continuation(value):
            starts_new = False
        elif DIGIT_RE.match(value):
            starts_new = False
        elif TYPE_RE.search(value):
            starts_new = has_type
        elif TEACHER_RE.search(value):
            starts_new = has_type
        elif GROUP_RE.search(value):
            starts_new = has_type
        elif UPPER_RE.match(value):
            starts_new = True
        if starts_new:
            blocks.append(current)
            current = [value]
        else:
            current.append(value)
    if current:
        blocks.append(current)
    return blocks


def _parse_block(lines: list[str]) -> tuple[ParsedLesson | None, str, str | None]:
    raw = re.sub(r"\s+", " ", " ".join(lines)).strip()
    bracket = DATE_SPEC_RE.search(raw)
    spec = bracket.group(1) if bracket else ""
    text = DATE_SPEC_RE.sub(" ", raw)

    teacher_match = TEACHER_RE.search(text)
    teacher = teacher_match.group(1).strip() if teacher_match else None
    if teacher_match:
        text = text[: teacher_match.start()] + " " + text[teacher_match.end() :]

    type_match = TYPE_RE.search(text)
    lesson_type = type_match.group(1) if type_match else "Занятие"
    if type_match:
        text = text[: type_match.start()] + " " + text[type_match.end() :]

    subgroup = None
    subgroup_match = re.search(r"\(([А-ЯA-Z])\)", text)
    if subgroup_match:
        subgroup = subgroup_match.group(1)
        text = text[: subgroup_match.start()] + " " + text[subgroup_match.end() :]

    groups = list(dict.fromkeys(GROUP_RE.findall(raw)))

    subject_lines: list[str] = []
    for line in lines:
        if (
            TEACHER_RE.search(line)
            or TYPE_RE.search(line)
            or GROUP_RE.search(line)
            or _is_date_continuation(line)
        ):
            break
        subject_lines.append(line)
    subject = re.sub(r"\s+", " ", " ".join(subject_lines)).strip(" .;,")
    if not subject:
        subject = raw
        for value in (teacher, lesson_type):
            if value:
                subject = subject.split(value, 1)[0]
        for group_name in groups:
            subject = subject.replace(group_name, " ")
        subject = re.sub(r"\s+", " ", subject).strip(" .;,")

    remainder = raw
    if subject and subject in remainder:
        remainder = remainder.replace(subject, " ", 1)
    if teacher:
        remainder = remainder.replace(teacher, " ", 1)
    if lesson_type and lesson_type != "Занятие":
        remainder = remainder.replace(lesson_type, " ", 1)
    if subgroup:
        remainder = remainder.replace(f"({subgroup})", " ", 1)
    if bracket:
        remainder = remainder.replace(bracket.group(0), " ", 1)
    for group_name in groups:
        remainder = remainder.replace(group_name, " ")
    room = re.sub(r"\s+", " ", remainder).strip(" .;,-")
    if room.lower() in {"", ".", "-", "нет"}:
        room = None

    if not subject:
        return None, spec, "Не удалось определить предмет"
    return (
        ParsedLesson(
            day="",
            pair=0,
            start="",
            end="",
            subject=subject,
            teacher=teacher,
            lesson_type=lesson_type,
            room=room,
            subgroup=subgroup,
            groups=groups,
            raw=raw,
        ),
        spec,
        None,
    )


def _expand_date_spec(spec: str, weekday: int, year: int) -> tuple[list[date], list[str]]:
    """Разворачивает строку вида «14.09-30.11 к.н., 29.09» в даты.

    к.н. — каждая неделя, ч.н. — через неделю.
    """
    result: set[date] = set()
    warnings: list[str] = []
    if not spec:
        return [], ["Пустая спецификация дат"]

    for token in [t.strip() for t in spec.split(",") if t.strip()]:
        biweekly = False
        if token.endswith("к.н."):
            token = token[:-4].strip()
        elif token.endswith("ч.н."):
            token = token[:-4].strip()
            biweekly = True
        token = token.strip(" .")
        match = DATE_TOKEN_RE.match(token)
        if not match:
            warnings.append(f"Не разобрана дата: {token}")
            continue
        start_day, start_month, end_day, end_month = match.groups()
        if end_day is None:
            try:
                value = date(year, int(start_month), int(start_day))
            except ValueError:
                warnings.append(f"Некорректная дата: {token}")
                continue
            if value.weekday() == weekday:
                result.add(value)
            else:
                warnings.append(
                    f"Дата {token} не совпадает с днём {DAYS[weekday]}"
                )
            continue

        try:
            start = date(year, int(start_month), int(start_day))
            end = date(year, int(end_month), int(end_day))
        except ValueError:
            warnings.append(f"Некорректный диапазон: {token}")
            continue
        if end < start:
            end = date(year + 1, int(end_month), int(end_day))
        values: list[date] = []
        cursor = start
        while cursor <= end:
            if cursor.weekday() == weekday:
                values.append(cursor)
            cursor += timedelta(days=1)
        if biweekly:
            values = values[::2]
        result.update(values)

    return sorted(result), warnings


def parse_pdf_schedule(
    path: str | Path, year: int | None = None
) -> ParsedSchedule:
    """Читает PDF-расписание группы или преподавателя.

    Тип определяется по заголовку PDF: код группы (например, ИДБ-25-12)
    означает расписание группы, ФИО преподавателя — расписание преподавателя.
    """
    year = year or date.today().year
    reader = PdfReader(str(path))
    if not reader.pages:
        raise ValueError("PDF не содержит страниц")
    warnings: list[str] = []
    lessons: list[ParsedLesson] = []

    first_page = reader.pages[0]
    first_items = _extract_fragments(first_page)
    title_text = _extract_title(first_items)
    if not title_text:
        full_text = first_page.extract_text() or ""
        title_text = next(
            (line.strip() for line in full_text.splitlines() if line.strip()),
            "",
        )
    kind, owner = _detect_owner(title_text)
    if not owner:
        warnings.append(
            "Не удалось определить группу или преподавателя из заголовка PDF"
        )

    for index, page in enumerate(reader.pages):
        items = first_items if index == 0 else _extract_fragments(page)
        cells = _group_cells(items)
        for (day_index, col_index), lines in cells.items():
            pair, start, end = TIME_SLOTS[col_index]
            for block in _split_blocks(lines):
                lesson, spec, error = _parse_block(block)
                if error:
                    warnings.append(error)
                    continue
                lesson.day = DAYS[day_index]
                lesson.pair = pair
                lesson.start = start
                lesson.end = end
                dates, date_warnings = _expand_date_spec(spec, day_index, year)
                warnings.extend(date_warnings)
                lesson.dates = dates
                if dates:
                    lessons.append(lesson)

    # В PDF встречаются объединённые ячейки, из-за которых весь набор
    # занятий повторяется в соседней паре. Сравниваем наборы по паре:
    # если занятие из пары N уже есть в паре N-1, это дубликат merged-ячейки.
    signatures_by_pair: dict[tuple[str, int], set] = {}
    for lesson in lessons:
        signatures_by_pair.setdefault((lesson.day, lesson.pair), set()).add(
            lesson.signature()[1:]
        )

    deduped: list[ParsedLesson] = []
    for lesson in sorted(lessons, key=lambda item: (DAYS.index(item.day), item.pair)):
        signature = lesson.signature()[1:]
        previous_pair = (lesson.day, lesson.pair - 1)
        if signature in signatures_by_pair.get(previous_pair, set()):
            warnings.append(
                f"Дубликат объединённой ячейки: {lesson.day}, {lesson.subject}"
            )
            continue
        deduped.append(lesson)

    return ParsedSchedule(
        kind=kind, owner=owner, lessons=deduped, warnings=warnings
    )


# ---------------------------------------------------------------------------
# Импорт в БД
# ---------------------------------------------------------------------------

def group_course(group_name: str, year: int) -> int:
    match = re.search(r"-(\d{2})-", group_name)
    if not match:
        return 1
    admission = 2000 + int(match.group(1))
    course = year - admission + 1
    return min(6, max(1, course))


def _get_or_create_group(db: Session, name: str, year: int) -> Group:
    group = db.query(Group).filter(Group.name == name).first()
    stream = name.split("-")[0]
    if group:
        group.course = group_course(name, year)
        group.stream = stream
        return group
    group = Group(name=name, course=group_course(name, year), stream=stream)
    db.add(group)
    db.flush()
    return group


def _get_or_create_discipline(db: Session, name: str) -> Discipline:
    discipline = db.query(Discipline).filter(Discipline.name == name).first()
    if discipline:
        return discipline
    discipline = Discipline(name=name, short_name=name[:40])
    db.add(discipline)
    db.flush()
    return discipline


def _get_or_create_teacher(db: Session, full_name: str | None) -> User | None:
    if not full_name:
        return None
    full_name = re.sub(r"\s+", " ", full_name).strip(" .")
    teacher = db.query(User).filter(
        User.role == "teacher", User.full_name == full_name
    ).first()
    if teacher:
        return teacher

    # Сопоставляем «Тестов П.П.» и «Тестов Пётр Петрович» по фамилии
    # и первой букве имени.
    parts = full_name.split()
    if len(parts) >= 2:
        surname = parts[0].strip(".,").lower()
        initial = parts[1].strip(".")[:1].lower()
        if surname and initial:
            for candidate in (
                db.query(User).filter(User.role == "teacher").all()
            ):
                candidate_parts = candidate.full_name.split()
                if len(candidate_parts) < 2:
                    continue
                candidate_surname = (
                    candidate_parts[0].strip(".,").lower()
                )
                candidate_initial = (
                    candidate_parts[1].strip(".")[:1].lower()
                )
                if (
                    candidate_surname == surname
                    and candidate_initial == initial
                ):
                    return candidate

    login = unique_login(db, full_name, prefix="t")
    teacher = User(
        login=login,
        password_hash=hash_password(DEFAULT_PASSWORDS["teacher"]),
        role="teacher",
        full_name=full_name,
    )
    db.add(teacher)
    db.flush()
    return teacher


def _external_key(
    entry_date: date,
    group: Group,
    pair: int,
    subject: str,
    teacher: str | None,
    lesson_type: str,
    subgroup: str | None,
    room: str | None,
) -> str:
    raw = "|".join(
        [
            entry_date.isoformat(),
            group.name,
            str(pair),
            subject,
            teacher or "",
            lesson_type or "",
            subgroup or "",
            room or "",
        ]
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _entry_exists(
    db: Session,
    key: str,
    entry_date: date,
    group: Group,
    pair: int,
    discipline: Discipline,
    teacher: User | None,
    lesson_type: str,
    subgroup: str | None,
    room: str | None,
) -> bool:
    """Проверяет дубликат по ключу и по содержанию пары.

    Содержательная проверка нужна, чтобы расписание преподавателя не
    дублировало уже загруженное расписание группы, даже если ФИО
    преподавателя в файлах записано по-разному.
    """
    if (
        db.query(ScheduleEntry.id)
        .filter(ScheduleEntry.external_key == key)
        .first()
    ):
        return True
    return (
        db.query(ScheduleEntry.id)
        .filter(
            ScheduleEntry.date == entry_date,
            ScheduleEntry.group_id == group.id,
            ScheduleEntry.pair_number == pair,
            ScheduleEntry.discipline_id == discipline.id,
            ScheduleEntry.teacher_id == (teacher.id if teacher else None),
            ScheduleEntry.lesson_type == lesson_type,
            ScheduleEntry.subgroup == subgroup,
            ScheduleEntry.room == room,
        )
        .first()
        is not None
    )


def import_schedule_pdf(
    db: Session,
    path: str | Path,
    year: int,
    actor: User | None = None,
    filename: str | None = None,
) -> dict:
    parsed = parse_pdf_schedule(path, year)
    kind = parsed.kind
    owner = parsed.owner
    lessons = parsed.lessons
    warnings = list(parsed.warnings)
    if not owner:
        raise ValueError(
            "Не удалось определить группу или преподавателя из заголовка PDF"
        )

    before_teachers = db.query(User).filter(User.role == "teacher").count()
    before_disciplines = db.query(Discipline).count()

    group: Group | None = None
    title_teacher: User | None = None
    if kind == "group":
        group = _get_or_create_group(db, owner, year)
    else:
        title_teacher = _get_or_create_teacher(db, owner)
        if not title_teacher:
            raise ValueError("Не удалось определить преподавателя из заголовка PDF")

    created = 0
    skipped = 0

    for lesson in lessons:
        if kind == "group":
            target_groups = [group] if group else []
            lesson_teacher = _get_or_create_teacher(db, lesson.teacher)
        else:
            group_names = list(
                dict.fromkeys(name for name in lesson.groups if name)
            )
            target_groups = [
                _get_or_create_group(db, name, year) for name in group_names
            ]
            lesson_teacher = title_teacher
            if not target_groups:
                warnings.append(
                    "Не удалось определить группу для «"
                    f"{lesson.subject}» ({lesson.day}, {lesson.pair} пара)"
                )
                continue

        discipline = _get_or_create_discipline(db, lesson.subject)
        teacher_name = (
            lesson_teacher.full_name
            if lesson_teacher
            else (lesson.teacher or "")
        )

        for target_group in target_groups:
            for entry_date in lesson.dates:
                key = _external_key(
                    entry_date,
                    target_group,
                    lesson.pair,
                    lesson.subject,
                    teacher_name,
                    lesson.lesson_type,
                    lesson.subgroup,
                    lesson.room,
                )
                if _entry_exists(
                    db,
                    key,
                    entry_date,
                    target_group,
                    lesson.pair,
                    discipline,
                    lesson_teacher,
                    lesson.lesson_type,
                    lesson.subgroup,
                    lesson.room,
                ):
                    skipped += 1
                    continue
                start_h, start_m = map(int, lesson.start.split(":"))
                end_h, end_m = map(int, lesson.end.split(":"))
                db.add(
                    ScheduleEntry(
                        external_key=key,
                        date=entry_date,
                        pair_number=lesson.pair,
                        start_time=time(start_h, start_m),
                        end_time=time(end_h, end_m),
                        discipline_id=discipline.id,
                        teacher_id=(
                            lesson_teacher.id if lesson_teacher else None
                        ),
                        group_id=target_group.id,
                        room=lesson.room,
                        lesson_type=lesson.lesson_type,
                        subgroup=lesson.subgroup,
                        source="pdf",
                    )
                )
                created += 1

    teachers_created = (
        db.query(User).filter(User.role == "teacher").count() - before_teachers
    )
    disciplines_created = (
        db.query(Discipline).count() - before_disciplines
    )

    merged_warnings = [
        warning
        for warning in warnings
        if warning.startswith("Дубликат объединённой ячейки")
    ]
    clean_warnings = [
        warning
        for warning in warnings
        if not warning.startswith("Дубликат объединённой ячейки")
    ]
    summary = {
        "kind": kind,
        "owner": owner,
        "group": group.name if group else None,
        "teacher": title_teacher.full_name if title_teacher else None,
        "year": year,
        "lessons_found": len(lessons),
        "lessons_created": created,
        "lessons_skipped": skipped,
        "teachers_created": teachers_created,
        "disciplines_created": disciplines_created,
        "merged_cells": len(merged_warnings),
        "warnings": clean_warnings[:50],
    }
    db.add(
        ImportLog(
            filename=filename or Path(path).name,
            kind="schedule",
            status="ok",
            summary=json.dumps(summary, ensure_ascii=False),
            created_by_id=actor.id if actor else None,
        )
    )
    db.commit()
    return summary


# ---------------------------------------------------------------------------
# CSV / XLSX
# ---------------------------------------------------------------------------

def _read_table(path: str | Path) -> list[dict[str, str]]:
    path = Path(path)
    if path.suffix.lower() in {".xlsx", ".xlsm"}:
        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook.active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(value).strip() if value is not None else "" for value in rows[0]]
        result = []
        for row in rows[1:]:
            if not any(value is not None and str(value).strip() for value in row):
                continue
            result.append(
                {
                    headers[i]: ("" if value is None else str(value).strip())
                    for i, value in enumerate(row)
                    if i < len(headers) and headers[i]
                }
            )
        return result

    raw = path.read_bytes()
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("Не удалось определить кодировку CSV")
    sample = text[:4096]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    return [
        {str(key).strip(): (value or "").strip() for key, value in row.items()}
        for row in reader
    ]


def _pick(row: dict[str, str], *keys: str) -> str:
    for key in keys:
        if key in row and row[key] != "":
            return str(row[key]).strip()
        for actual, value in row.items():
            if actual.lower() == key.lower() and value != "":
                return str(value).strip()
    return ""


def _parse_date(value: str) -> date | None:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _parse_time(value: str) -> time | None:
    value = value.strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            continue
    return None


def import_schedule_table(
    db: Session, path: str | Path, actor: User | None = None, filename: str | None = None
) -> dict:
    rows = _read_table(path)
    created = 0
    skipped = 0
    errors: list[str] = []
    groups: dict[str, Group] = {}
    disciplines: dict[str, Discipline] = {}
    teachers: dict[str, User | None] = {}

    for index, row in enumerate(rows, start=2):
        try:
            raw_date = _pick(row, "date", "дата")
            entry_date = _parse_date(raw_date)
            if not entry_date:
                raise ValueError(f"некорректная дата «{raw_date}»")
            group_name = _pick(row, "group", "группа")
            subject = _pick(row, "discipline", "subject", "предмет", "дисциплина")
            if not group_name or not subject:
                raise ValueError("нужны группа и предмет")
            start_raw = _pick(row, "start_time", "start", "начало")
            end_raw = _pick(row, "end_time", "end", "конец")
            start_time = _parse_time(start_raw)
            end_time = _parse_time(end_raw)
            pair_raw = _pick(row, "pair_number", "pair", "пара")
            if pair_raw:
                pair = int(pair_raw)
            elif start_time:
                pair = next(
                    (slot[0] for slot in TIME_SLOTS if slot[1] == start_raw[:5]), 1
                )
            else:
                raise ValueError("нужны номер пары или время начала")
            if not start_time or not end_time:
                slot = next((slot for slot in TIME_SLOTS if slot[0] == pair), None)
                if not slot:
                    raise ValueError(f"неизвестная пара {pair}")
                start_time = _parse_time(slot[1])
                end_time = _parse_time(slot[2])
            subgroup = _pick(row, "subgroup", "подгруппа") or None
            room = _pick(row, "room", "аудитория") or None
            teacher_name = _pick(row, "teacher", "преподаватель") or None
            lesson_type = _pick(row, "lesson_type", "type", "тип") or "Занятие"

            if group_name not in groups:
                groups[group_name] = _get_or_create_group(
                    db, group_name, entry_date.year
                )
            group = groups[group_name]
            if subject not in disciplines:
                disciplines[subject] = _get_or_create_discipline(db, subject)
            discipline = disciplines[subject]
            if teacher_name not in teachers:
                teachers[teacher_name] = _get_or_create_teacher(db, teacher_name)
            teacher = teachers[teacher_name]

            key = _external_key(
                entry_date, group, pair, subject, teacher_name, lesson_type, subgroup, room
            )
            exists = (
                db.query(ScheduleEntry.id)
                .filter(ScheduleEntry.external_key == key)
                .first()
            )
            if exists:
                skipped += 1
                continue
            db.add(
                ScheduleEntry(
                    external_key=key,
                    date=entry_date,
                    pair_number=pair,
                    start_time=start_time,
                    end_time=end_time,
                    discipline_id=discipline.id,
                    teacher_id=teacher.id if teacher else None,
                    group_id=group.id,
                    room=room,
                    lesson_type=lesson_type,
                    subgroup=subgroup,
                    source="table",
                )
            )
            created += 1
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Строка {index}: {exc}")

    summary = {
        "lessons_created": created,
        "lessons_skipped": skipped,
        "errors": errors[:50],
    }
    db.add(
        ImportLog(
            filename=filename or Path(path).name,
            kind="schedule",
            status="ok" if not errors else "with_errors",
            summary=json.dumps(summary, ensure_ascii=False),
            created_by_id=actor.id if actor else None,
        )
    )
    db.commit()
    return summary


def import_students_table(
    db: Session, path: str | Path, actor: User | None = None, filename: str | None = None
) -> dict:
    rows = _read_table(path)
    created = 0
    updated = 0
    errors: list[str] = []
    credentials: list[dict] = []
    groups: dict[str, Group] = {}

    for index, row in enumerate(rows, start=2):
        try:
            group_name = _pick(row, "group", "группа")
            full_name = _pick(row, "full_name", "фио", "name", "студент")
            if not group_name or not full_name:
                raise ValueError("нужны группа и ФИО")
            login = _pick(row, "login", "логин")
            subgroup = _pick(row, "subgroup", "подгруппа") or None
            starosta_raw = _pick(row, "is_starosta", "староста").lower()
            is_starosta = starosta_raw in {"1", "true", "да", "yes", "y"}

            if group_name not in groups:
                groups[group_name] = _get_or_create_group(
                    db, group_name, date.today().year
                )
            group = groups[group_name]

            student = None
            if login:
                student = db.query(User).filter(User.login == login).first()
            if not student:
                student = (
                    db.query(User)
                    .filter(
                        User.full_name == full_name,
                        User.group_id == group.id,
                        User.role == "student",
                    )
                    .first()
                )
            if student:
                student.full_name = full_name
                student.group_id = group.id
                student.subgroup = subgroup
                student.is_starosta = is_starosta
                student.is_active = True
                updated += 1
            else:
                login = login or unique_login(db, full_name, prefix="s")
                student = User(
                    login=login,
                    password_hash=hash_password(DEFAULT_PASSWORDS["student"]),
                    role="student",
                    full_name=full_name,
                    group_id=group.id,
                    subgroup=subgroup,
                    is_starosta=is_starosta,
                )
                db.add(student)
                db.flush()
                created += 1
                credentials.append(
                    {
                        "full_name": full_name,
                        "login": login,
                        "password": DEFAULT_PASSWORDS["student"],
                    }
                )
            if student.is_starosta and student.group_id:
                # У группы должен быть один староста.
                db.query(User).filter(
                    User.group_id == student.group_id,
                    User.id != student.id,
                    User.role == "student",
                ).update({User.is_starosta: False}, synchronize_session=False)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Строка {index}: {exc}")

    warnings: list[str] = []
    for group in groups.values():
        has_starosta = (
            db.query(User.id)
            .filter(
                User.group_id == group.id,
                User.role == "student",
                User.is_starosta.is_(True),
            )
            .first()
        )
        if not has_starosta:
            warnings.append(f"В группе {group.name} не назначен староста")

    summary = {
        "students_created": created,
        "students_updated": updated,
        "credentials": credentials,
        "errors": errors[:50],
        "warnings": warnings[:50],
    }
    db.add(
        ImportLog(
            filename=filename or Path(path).name,
            kind="students",
            status="ok" if not errors else "with_errors",
            summary=json.dumps(summary, ensure_ascii=False),
            created_by_id=actor.id if actor else None,
        )
    )
    db.commit()
    return summary


def import_schedule_file(
    db: Session,
    path: str | Path,
    year: int,
    actor: User | None = None,
    filename: str | None = None,
) -> dict:
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        return import_schedule_pdf(db, path, year, actor, filename)
    if suffix in {".csv", ".xlsx", ".xlsm"}:
        return import_schedule_table(db, path, actor, filename)
    raise ValueError("Поддерживаются PDF, CSV и XLSX")
