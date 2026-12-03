import { api } from "../api.js?v=11";
import { navigate } from "../router.js?v=11";
import { state } from "../state.js?v=11";
import {
  bindLessonCards,
  emptyState,
  icon,
  lessonCard,
  openModal,
  pageHeader,
  toast,
} from "../ui.js?v=11";
import {
  MONTHS_NOMINATIVE,
  addDays,
  escapeHtml,
  formatLongDate,
  formatWeekRange,
  plural,
  startOfWeek,
  todayISO,
  weekdayShort,
} from "../utils.js?v=11";

const filterState = {
  teacherId: null,
  groupId: null,
};

function selectedLabel() {
  const meta = state.meta;
  if (filterState.teacherId) {
    const teacher = meta?.teachers?.find((item) => item.id === filterState.teacherId);
    return teacher ? `Преподаватель: ${teacher.full_name}` : "Расписание преподавателя";
  }
  if (filterState.groupId) {
    const group = meta?.groups?.find((item) => item.id === filterState.groupId);
    return group ? `Группа: ${group.name}` : "Расписание группы";
  }
  if (state.user.role === "admin" || state.user.role === "tech") {
    return "Выберите расписание";
  }
  return "Моё расписание";
}

function filterOptions() {
  const meta = state.meta;
  const role = state.user.role;
  const options = [];
  if (role === "admin" || role === "tech") {
    if (meta?.groups?.length) {
      options.push({ value: "divider-groups", label: "Группы", divider: true });
      meta.groups.forEach((group) =>
        options.push({ value: `group:${group.id}`, label: group.name }),
      );
    }
    if (meta?.teachers?.length) {
      options.push({ value: "divider-teachers", label: "Преподаватели", divider: true });
      meta.teachers.forEach((teacher) =>
        options.push({ value: `teacher:${teacher.id}`, label: teacher.full_name }),
      );
    }
  } else if (role === "teacher") {
    options.push({ value: "me", label: "Моё расписание" });
    if (meta?.groups?.length) {
      options.push({ value: "divider-groups", label: "Группы", divider: true });
      meta.groups.forEach((group) =>
        options.push({ value: `group:${group.id}`, label: `Группа ${group.name}` }),
      );
    }
  } else {
    options.push({ value: "me", label: "Моё расписание" });
    if (meta?.teachers?.length) {
      options.push({ value: "divider-teachers", label: "Преподаватели", divider: true });
      meta.teachers.forEach((teacher) =>
        options.push({ value: `teacher:${teacher.id}`, label: teacher.full_name }),
      );
    }
  }
  return options;
}

function currentFilterValue() {
  if (filterState.teacherId) return `teacher:${filterState.teacherId}`;
  if (filterState.groupId) return `group:${filterState.groupId}`;
  if (state.user.role === "admin" || state.user.role === "tech") return "all";
  return "me";
}

function applyFilterValue(value) {
  if (value === "me" || value === "all") {
    filterState.teacherId = null;
    filterState.groupId = null;
    return;
  }
  if (value.startsWith("teacher:")) {
    filterState.teacherId = Number(value.split(":")[1]);
    filterState.groupId = null;
    return;
  }
  if (value.startsWith("group:")) {
    filterState.groupId = Number(value.split(":")[1]);
    filterState.teacherId = null;
  }
}

function queryParams() {
  const params = {};
  if (filterState.teacherId) params.teacher_id = filterState.teacherId;
  if (filterState.groupId) params.group_id = filterState.groupId;
  return params;
}

function filterSelectHtml() {
  const options = filterOptions();
  const current = currentFilterValue();
  const isAdminLike =
    state.user.role === "admin" || state.user.role === "tech";
  const placeholder =
    isAdminLike && current === "all"
      ? '<option value="all" selected disabled>Выберите группу или преподавателя</option>'
      : "";
  return `
    <select class="select" id="schedule-filter" aria-label="Что показать">
      ${placeholder}
      ${options
        .map((option) => {
          if (option.divider) {
            return `<option disabled value="${escapeHtml(option.value)}">— ${escapeHtml(
              option.label,
            )} —</option>`;
          }
          return `<option value="${escapeHtml(option.value)}" ${
            option.value === current ? "selected" : ""
          }>${escapeHtml(option.label)}</option>`;
        })
        .join("")}
    </select>
  `;
}

function renderScheduleChooser(container, selectedDate) {
  const meta = state.meta || { groups: [], teachers: [] };
  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("calendar")} ${formatLongDate(selectedDate)}`,
      title: "Расписание",
      subtitle:
        "У администрации нет личного расписания. Выберите группу или преподавателя — расписание откроется на выбранной неделе.",
    })}

    <div class="grid grid-2">
      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("users")} По группе</div>
            <div class="card-subtitle">Расписание занятий выбранной группы</div>
          </div>
        </div>
        <div class="field">
          <label class="field-label" for="admin-group-select">Учебная группа</label>
          <select class="select" id="admin-group-select">
            <option value="">Выберите группу</option>
            ${(meta.groups || [])
              .map(
                (group) =>
                  `<option value="${group.id}">${escapeHtml(group.name)}</option>`,
              )
              .join("")}
          </select>
        </div>
        <button class="btn btn-primary w-full mt-12" type="button" id="admin-group-show">
          ${icon("calendar")} Показать расписание группы
        </button>
      </section>

      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("user")} По преподавателю</div>
            <div class="card-subtitle">Расписание занятий выбранного преподавателя</div>
          </div>
        </div>
        <div class="field">
          <label class="field-label" for="admin-teacher-select">Преподаватель</label>
          <select class="select" id="admin-teacher-select">
            <option value="">Выберите преподавателя</option>
            ${(meta.teachers || [])
              .map(
                (teacher) =>
                  `<option value="${teacher.id}">${escapeHtml(
                    teacher.full_name,
                  )}</option>`,
              )
              .join("")}
          </select>
        </div>
        <button class="btn btn-primary w-full mt-12" type="button" id="admin-teacher-show">
          ${icon("calendar")} Показать расписание преподавателя
        </button>
      </section>
    </div>

    <section class="card mt-16">
      <div class="row" style="align-items:flex-start;gap:12px">
        <span class="stat-icon">${icon("info")}</span>
        <div>
          <div class="small" style="font-weight:700">Почему нет «Моего расписания»</div>
          <div class="muted tiny" style="line-height:1.55;margin-top:3px">
            Администрация и техническая роль не привязаны к учебной группе.
            Выбранная группа или преподаватель сохраняются при переходе между
            днями и неделями. Вернуться к выбору можно кнопкой «Сменить».
          </div>
        </div>
      </div>
    </section>
  `;

  const groupSelect = container.querySelector("#admin-group-select");
  const teacherSelect = container.querySelector("#admin-teacher-select");

  container.querySelector("#admin-group-show")?.addEventListener("click", () => {
    const groupId = Number(groupSelect?.value);
    if (!groupId) {
      toast("Выберите учебную группу", "warning");
      return;
    }
    filterState.groupId = groupId;
    filterState.teacherId = null;
    renderSchedule(container, [selectedDate]);
  });

  container.querySelector("#admin-teacher-show")?.addEventListener("click", () => {
    const teacherId = Number(teacherSelect?.value);
    if (!teacherId) {
      toast("Выберите преподавателя", "warning");
      return;
    }
    filterState.teacherId = teacherId;
    filterState.groupId = null;
    renderSchedule(container, [selectedDate]);
  });
}

export async function renderSchedule(container, params = []) {
  const storedTeacher = sessionStorage.getItem("schedule_teacher");
  if (storedTeacher) {
    filterState.teacherId = Number(storedTeacher);
    filterState.groupId = null;
    sessionStorage.removeItem("schedule_teacher");
  }

  const selectedDate = params[0] || todayISO();
  const isAdminLike =
    state.user.role === "admin" || state.user.role === "tech";
  if (isAdminLike && !filterState.teacherId && !filterState.groupId) {
    renderScheduleChooser(container, selectedDate);
    return;
  }

  const weekStart = startOfWeek(selectedDate);
  const weekEnd = addDays(weekStart, 6);

  container.innerHTML = `
    <div class="skeleton" style="height: 30px;width: 240px"></div>
    <div class="skeleton mt-12" style="height: 16px;width: 380px"></div>
    <div class="skeleton mt-16" style="height: 76px;border-radius:16px"></div>
    <div class="skeleton mt-12" style="height: 260px;border-radius:16px"></div>
  `;

  let weekData;
  try {
    weekData = await api(
      `/schedule/week?start=${weekStart}${filterParamsString()}`,
    );
  } catch (error) {
    container.innerHTML = `<div class="card">${emptyState(
      "alert",
      "Не удалось загрузить расписание",
      escapeHtml(error.message || "Ошибка"),
    )}</div>`;
    return;
  }

  const days = weekData.days || [];
  const selectedDay = days.find((day) => day.date === selectedDate) || days[0];
  const dayDate = selectedDay?.date || selectedDate;

  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("calendar")} ${formatWeekRange(weekStart, weekEnd)}`,
      title: "Расписание",
      subtitle:
        "Листайте дни стрелками или свайпом. Откройте календарь, чтобы выбрать другую дату.",
      actions: `
        <button class="btn btn-soft" type="button" id="schedule-today">${icon(
          "clock",
        )} Сегодня</button>
        <button class="btn" type="button" id="calendar-open">${icon(
          "calendar",
        )} Календарь</button>
      `,
    })}

    <div class="schedule-toolbar">
      <div class="schedule-nav">
        <button class="btn btn-icon btn-sm" type="button" id="week-prev" aria-label="Предыдущая неделя">${icon(
          "chevronLeft",
        )}</button>
        <button class="btn btn-icon btn-sm" type="button" id="week-next" aria-label="Следующая неделя">${icon(
          "chevronRight",
        )}</button>
        <div class="week-label">${formatWeekRange(weekStart, weekEnd)} <span>· ${selectedLabel()}</span></div>
      </div>
      <div class="schedule-controls">
        ${filterSelectHtml()}
        ${
          isAdminLike
            ? `<button class="btn btn-ghost btn-sm" type="button" id="schedule-reset-filter">${icon(
                "refresh",
              )} Сменить</button>`
            : ""
        }
      </div>
    </div>

    <div class="week-strip" id="week-strip">
      ${days
        .map(
          (day) => `
          <button class="day-chip ${day.date === dayDate ? "active" : ""} ${
            day.is_today ? "is-today" : ""
          }" type="button" data-date="${day.date}">
            <span class="day-chip-weekday">${escapeHtml(day.short || weekdayShort(day.date))}</span>
            <span class="day-chip-day">${day.day}</span>
            <span class="day-chip-count ${day.lessons.length ? "has-lessons" : ""}">${
              day.lessons.length
                ? `${day.lessons.length} ${plural(day.lessons.length, [
                    "пара",
                    "пары",
                    "пар",
                  ])}`
                : "—"
            }</span>
          </button>
        `,
        )
        .join("")}
    </div>

    <section class="day-panel" id="day-panel">
      <div class="day-heading">
        <div>
          <h3>${escapeHtml(formatLongDate(dayDate))}</h3>
          <span>${selectedDay?.lessons?.length || 0} ${plural(
            selectedDay?.lessons?.length || 0,
            ["пара", "пары", "пар"],
          )} в расписании</span>
        </div>
        <span class="badge badge-outline">${escapeHtml(selectedLabel())}</span>
      </div>
      ${
        selectedDay?.lessons?.length
          ? `<div class="lesson-list">${selectedDay.lessons
              .map((lesson) =>
                lessonCard(lesson, {
                  showGroup:
                    Boolean(filterState.teacherId) &&
                    state.user.role === "student",
                }),
              )
              .join("")}</div>`
          : emptyState(
              "coffee",
              "На этот день пар нет",
              "Выберите другой день на полосе недели или откройте календарь.",
              '<button class="btn btn-soft btn-sm" type="button" id="empty-calendar">Открыть календарь</button>',
            )
      }
    </section>
  `;

  bindLessonCards(container);

  container.querySelector("#week-prev")?.addEventListener("click", () => {
    navigate(`#/schedule/${addDays(dayDate, -7)}`);
  });
  container.querySelector("#week-next")?.addEventListener("click", () => {
    navigate(`#/schedule/${addDays(dayDate, 7)}`);
  });
  container.querySelector("#schedule-today")?.addEventListener("click", () => {
    navigate(`#/schedule/${todayISO()}`);
  });
  container.querySelector("#schedule-filter")?.addEventListener("change", (event) => {
    applyFilterValue(event.target.value);
    renderSchedule(container, [dayDate]);
  });
  container.querySelector("#schedule-reset-filter")?.addEventListener("click", () => {
    filterState.teacherId = null;
    filterState.groupId = null;
    renderSchedule(container, [dayDate]);
  });
  container.querySelectorAll(".day-chip[data-date]").forEach((button) => {
    button.addEventListener("click", () => {
      navigate(`#/schedule/${button.dataset.date}`);
    });
  });

  const openCalendar = () => openCalendarModal(dayDate);
  container.querySelector("#calendar-open")?.addEventListener("click", openCalendar);
  container.querySelector("#empty-calendar")?.addEventListener("click", openCalendar);

  const panel = container.querySelector("#day-panel");
  let touchStartX = 0;
  let touchStartY = 0;
  panel?.addEventListener(
    "touchstart",
    (event) => {
      touchStartX = event.changedTouches[0].screenX;
      touchStartY = event.changedTouches[0].screenY;
    },
    { passive: true },
  );
  panel?.addEventListener(
    "touchend",
    (event) => {
      const dx = event.changedTouches[0].screenX - touchStartX;
      const dy = event.changedTouches[0].screenY - touchStartY;
      if (Math.abs(dx) > 70 && Math.abs(dx) > Math.abs(dy) * 1.4) {
        navigate(`#/schedule/${addDays(dayDate, dx < 0 ? 1 : -1)}`);
      }
    },
    { passive: true },
  );

}

function filterParamsString() {
  const params = queryParams();
  return Object.entries(params)
    .map(([key, value]) => `&${key}=${encodeURIComponent(value)}`)
    .join("");
}

function openCalendarModal(selectedDate) {
  const modal = openModal({
    title: "Календарь",
    subtitle: "Выберите день с парами",
    body: '<div id="calendar-body"><div class="skeleton" style="height: 260px"></div></div>',
    wide: true,
  });
  const body = modal.element.querySelector("#calendar-body");
  let monthDate = new Date(
    Number(selectedDate.slice(0, 4)),
    Number(selectedDate.slice(5, 7)) - 1,
    1,
  );

  const renderMonth = async () => {
    const year = monthDate.getFullYear();
    const month = monthDate.getMonth() + 1;
    body.innerHTML = '<div class="skeleton" style="height: 260px"></div>';
    let data;
    try {
      data = await api(
        `/schedule/month?year=${year}&month=${month}${filterParamsString()}`,
      );
    } catch {
      body.innerHTML = emptyState(
        "alert",
        "Не удалось загрузить месяц",
        "Попробуйте позже.",
      );
      return;
    }
    const counts = data.days || {};
    const first = new Date(year, month - 1, 1);
    const daysInMonth = new Date(year, month, 0).getDate();
    const leading = (first.getDay() + 6) % 7;
    const today = todayISO();
    const cells = [];
    for (let i = 0; i < leading; i += 1) {
      cells.push('<div class="calendar-day outside"></div>');
    }
    for (let day = 1; day <= daysInMonth; day += 1) {
      const iso = `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(
        2,
        "0",
      )}`;
      const count = counts[iso] || 0;
      cells.push(`
        <button class="calendar-day ${iso === selectedDate ? "selected" : ""} ${
          iso === today ? "today" : ""
        } ${count ? "has-lessons" : ""}" type="button" data-date="${iso}">
          <span>${day}</span>
          ${count ? `<span class="calendar-count">${count}</span>` : ""}
        </button>
      `);
    }
    body.innerHTML = `
      <div class="calendar-nav">
        <button class="btn btn-icon btn-sm" type="button" id="cal-prev">${icon(
          "chevronLeft",
        )}</button>
        <div class="calendar-month">${MONTHS_NOMINATIVE[month - 1]} ${year}</div>
        <button class="btn btn-icon btn-sm" type="button" id="cal-next">${icon(
          "chevronRight",
        )}</button>
      </div>
      <div class="calendar-grid">
        ${["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
          .map((day) => `<div class="calendar-weekday">${day}</div>`)
          .join("")}
        ${cells.join("")}
      </div>
    `;
    body.querySelector("#cal-prev")?.addEventListener("click", () => {
      monthDate = new Date(year, month - 2, 1);
      renderMonth();
    });
    body.querySelector("#cal-next")?.addEventListener("click", () => {
      monthDate = new Date(year, month, 1);
      renderMonth();
    });
    body.querySelectorAll(".calendar-day[data-date]").forEach((button) => {
      button.addEventListener("click", () => {
        modal.close();
        navigate(`#/schedule/${button.dataset.date}`);
      });
    });
  };

  renderMonth();
}
