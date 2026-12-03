import { api, post, put } from "../api.js?v=11";
import { state } from "../state.js?v=11";
import {
  avatar,
  emptyState,
  icon,
  openModal,
  statusBadge,
  toast,
} from "../ui.js?v=11";
import {
  escapeHtml,
  formatDateTime,
  formatLongDate,
  goTo,
  statusMeta,
} from "../utils.js?v=11";

const STATUS_ORDER = ["present", "late", "absent", "excused"];

function lessonHeader(lesson) {
  const teacher = lesson.teacher_name
    ? `<span class="chip teacher-link" data-teacher-id="${lesson.teacher_id}" data-lesson-date="${lesson.date}">${icon(
        "user",
      )} ${escapeHtml(lesson.teacher_name)}</span>`
    : "";
  const groups = lesson.group_name
    ? `<span class="chip">${icon("users")} ${escapeHtml(lesson.group_name)}${
        lesson.subgroup ? ` · ${escapeHtml(lesson.subgroup)}` : ""
      }</span>`
    : "";
  const deadline = lesson.role_in_lesson || lesson.can_view_full
    ? `<div class="deadline ${lesson.can_edit ? "open" : "closed"}">
        ${icon(lesson.can_edit ? "clock" : "lock")}
        <span>${
          lesson.can_edit
            ? `Редактирование открыто до ${escapeHtml(
                formatDateTime(lesson.editable_until),
              )}`
            : escapeHtml(
                lesson.edit_reason || "Редактирование этой пары недоступно",
              )
        }</span>
      </div>`
    : "";
  const rescheduleButton = lesson.can_reschedule
    ? `<button class="btn btn-soft btn-sm" type="button" id="reschedule-lesson">${icon(
        "clock",
      )} Перенести пару</button>`
    : "";
  const rescheduleHint =
    !lesson.can_reschedule &&
    ["teacher", "admin"].includes(lesson.role_in_lesson) &&
    lesson.reschedule_reason
      ? `<div class="muted tiny">${escapeHtml(lesson.reschedule_reason)}</div>`
      : "";

  return `
    <a class="text-link small back-link" href="#/schedule/${lesson.date}">${icon(
      "chevronLeft",
    )} К расписанию</a>
    <div class="lesson-hero">
      <div class="lesson-hero-main">
        <div class="eyebrow">${icon("calendar")} ${escapeHtml(
          formatLongDate(lesson.date),
        )}</div>
        <h1>${escapeHtml(lesson.discipline)}</h1>
        <div class="muted small mt-8">${escapeHtml(
          lesson.lesson_type || "Занятие",
        )} · ${escapeHtml(lesson.start_time)}–${escapeHtml(
          lesson.end_time,
        )} · ${lesson.pair_number} пара</div>
        <div class="lesson-hero-meta">
          ${teacher}${groups}
          ${lesson.room ? `<span class="chip">${icon("pin")} ${escapeHtml(lesson.room)}</span>` : ""}
          ${
            lesson.responsible
              ? `<span class="badge badge-blue">${icon("user")} Дежурный: ${escapeHtml(
                  lesson.responsible.full_name,
                )}</span>`
              : ""
          }
        </div>
      </div>
      <div class="lesson-hero-side">
        ${deadline}
        ${rescheduleButton}
        ${rescheduleHint}
        ${
          lesson.comment
            ? `<span class="badge badge-amber">${icon("info")} Есть комментарий к паре</span>`
            : ""
        }
      </div>
    </div>
  `;
}

function summaryPills(summary) {
  if (!summary) return "";
  return `
    <div class="attendance-summary">
      <div class="summary-pill"><strong>${summary.total}</strong> всего</div>
      <div class="summary-pill"><span class="attendance-dot present"></span><strong>${summary.present}</strong> были</div>
      <div class="summary-pill"><span class="attendance-dot late"></span><strong>${summary.late}</strong> опоздали</div>
      <div class="summary-pill"><span class="attendance-dot absent"></span><strong>${summary.absent}</strong> не были</div>
      <div class="summary-pill"><span class="attendance-dot excused"></span><strong>${summary.excused}</strong> уваж.</div>
      ${
        summary.unmarked
          ? `<div class="summary-pill"><strong>${summary.unmarked}</strong> не отмечено</div>`
          : ""
      }
    </div>
  `;
}

function commentPanel(lesson) {
  return `
    <section class="card mt-16">
      <div class="card-head">
        <div>
          <div class="card-title">${icon("info")} Комментарий к паре</div>
          <div class="card-subtitle">Можно добавить или изменить в любое время</div>
        </div>
      </div>
      <div class="attendance-actions" style="margin-top:0">
        <div class="field" style="flex:1">
          <textarea class="textarea" id="lesson-comment" placeholder="Например: первая пара, явка неполная из-за сессии…">${escapeHtml(
            lesson.comment || "",
          )}</textarea>
        </div>
        <div class="attendance-actions-buttons">
          <button class="btn btn-soft" type="button" id="save-comment">${icon(
            "check",
          )} Сохранить комментарий</button>
        </div>
      </div>
    </section>
  `;
}

function readonlyList(lesson) {
  if (!lesson.students?.length) {
    return emptyState("users", "Нет студентов", "В этой группе пока нет студентов.");
  }
  return `<div class="read-only-list">
    ${lesson.students
      .map(
        (student) => `
        <div class="read-only-row">
          <div class="student-info">
            ${avatar(student, "avatar-sm")}
            <div>
              <div class="student-name">${escapeHtml(student.full_name)}</div>
              <div class="student-sub">${student.subgroup ? `подгруппа ${escapeHtml(student.subgroup)}` : "вся группа"}${student.is_starosta ? " · староста" : ""}</div>
            </div>
          </div>
          <div class="row">
            ${
              student.marked_by_name
                ? `<span class="muted tiny">${escapeHtml(student.marked_by_name)}</span>`
                : ""
            }
            ${statusBadge(student.status)}
          </div>
        </div>
      `,
      )
      .join("")}
  </div>`;
}

function editablePanel(lesson) {
  const canAssign = state.user.role !== "student";
  const starosta = lesson.group_starosta;
  const currentResponsibleId = lesson.responsible?.id || null;
  const otherStudents = (lesson.students || []).filter(
    (student) => student.id !== starosta?.id,
  );
  const currentIsStarosta = Boolean(
    starosta && currentResponsibleId === starosta.id,
  );
  const currentInList = otherStudents.some(
    (student) => student.id === currentResponsibleId,
  );
  const currentFallback =
    currentResponsibleId && !currentIsStarosta && !currentInList
      ? lesson.responsible
      : null;
  return `
    ${summaryPills(lesson.attendance_summary)}
    <section class="card attendance-panel">
      <div class="attendance-panel-head">
        <div>
          <div class="card-title">${icon("check")} Журнал посещаемости</div>
          <div class="card-subtitle">Отметьте статус каждого студента и сохраните изменения</div>
        </div>
        <button class="btn btn-soft btn-sm" type="button" id="mark-all-present">${icon(
          "check",
        )} Все были</button>
      </div>
      <div class="attendance-list" id="attendance-list">
        ${lesson.students
          .map(
            (student) => `
            <div class="student-row" data-student-id="${student.id}">
              <div class="student-info">
                ${avatar(student, "avatar-sm")}
                <div>
                  <div class="student-name">${escapeHtml(student.full_name)}</div>
                  <div class="student-sub">${student.subgroup ? `подгруппа ${escapeHtml(student.subgroup)}` : "вся группа"}${student.is_starosta ? " · староста" : ""}</div>
                </div>
              </div>
              <div class="status-group" role="group" aria-label="Статус ${escapeHtml(
                student.full_name,
              )}">
                ${STATUS_ORDER.map((status) => {
                  const meta = statusMeta(status);
                  return `<button class="status-btn ${
                    student.status === status ? "active" : ""
                  }" type="button" data-status="${status}" data-student-id="${
                    student.id
                  }">${meta.label}</button>`;
                }).join("")}
              </div>
            </div>
          `,
          )
          .join("")}
      </div>
      <div class="attendance-actions">
        ${
          canAssign
            ? `<div class="field" style="max-width:280px">
                <label class="field-label" for="responsible-select">Дежурный (Староста)</label>
                <select class="select" id="responsible-select">
                  <option value="" ${
                    currentResponsibleId ? "" : "selected"
                  }>НЕТ</option>
                  ${
                    starosta
                      ? `<option value="${starosta.id}" ${
                          currentIsStarosta ? "selected" : ""
                        }>Староста</option>`
                      : '<option value="" disabled>Староста не назначен</option>'
                  }
                  ${
                    currentFallback
                      ? `<option value="${currentFallback.id}" selected>${escapeHtml(
                          currentFallback.full_name,
                        )}</option>`
                      : ""
                  }
                  ${otherStudents
                    .map(
                      (student) =>
                        `<option value="${student.id}" ${
                          currentResponsibleId === student.id ? "selected" : ""
                        }>${escapeHtml(student.full_name)}</option>`,
                    )
                    .join("")}
                </select>
                <div class="muted tiny" style="margin-top:4px">
                  ${
                    starosta
                      ? `Староста группы: ${escapeHtml(starosta.full_name)}`
                      : "Староста группы не назначен"
                  }
                </div>
              </div>`
            : ""
        }
        <div class="attendance-actions-buttons">
          <button class="btn btn-primary" type="button" id="save-attendance">${icon(
            "check",
          )} Сохранить</button>
        </div>
      </div>
    </section>
    <div class="muted tiny mt-8">
      Студенты без выбранного статуса сохранятся как «Не был». После начала следующей пары редактирование закроется.
    </div>
  `;
}

function studentView(lesson) {
  const status = lesson.my_status;
  const meta = statusMeta(status);
  const attendance = lesson.my_attendance;
  const comment = attendance?.comment || lesson.my_comment || "";
  const pairComment = lesson.comment || "";
  return `
    <div class="grid grid-main-side">
      <section class="card">
        <div class="my-status-card">
          <div class="my-status-icon">${escapeHtml(meta.emoji)}</div>
          <div>
            <div class="my-status-title">${escapeHtml(
              lesson.my_status_label || "Не отмечено",
            )}</div>
            <div class="my-status-text">${
              status
                ? `Статус выставлен преподавателем${attendance?.marked_at ? ` ${formatDateTime(attendance.marked_at)}` : ""}`
                : "Преподаватель ещё не заполнил журнал по этой паре"
            }</div>
          </div>
        </div>
        ${
          comment
            ? `<div class="lesson-comment mt-16">${icon("info")}<span>${escapeHtml(
                comment,
              )}</span></div>`
            : ""
        }
        ${
          pairComment
            ? `<div class="lesson-comment mt-16">${icon("info")}<span>${escapeHtml(
                pairComment,
              )}</span></div>`
            : ""
        }
        <div class="divider"></div>
        <div class="stack">
          <div class="row-between"><span class="muted small">Предмет</span><span class="small" style="font-weight:650">${escapeHtml(
            lesson.discipline,
          )}</span></div>
          <div class="row-between"><span class="muted small">Время</span><span class="small" style="font-weight:650">${escapeHtml(
            lesson.start_time,
          )}–${escapeHtml(lesson.end_time)}</span></div>
          <div class="row-between"><span class="muted small">Аудитория</span><span class="small" style="font-weight:650">${escapeHtml(
            lesson.room || "—",
          )}</span></div>
          <div class="row-between"><span class="muted small">Преподаватель</span><span class="small" style="font-weight:650">${escapeHtml(
            lesson.teacher_name || "—",
          )}</span></div>
          <div class="row-between"><span class="muted small">Группа</span><span class="small" style="font-weight:650">${escapeHtml(
            lesson.group_name,
          )}${lesson.subgroup ? ` · ${escapeHtml(lesson.subgroup)}` : ""}</span></div>
        </div>
      </section>
      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("info")} Как это работает</div>
          </div>
        </div>
        <p class="muted small" style="line-height:1.65">
          Преподаватель или назначенный староста отмечает посещаемость в журнале.
          Если вы не согласны со статусом, обратитесь к преподавателю до начала
          следующей пары — после этого изменения закрываются.
        </p>
        <div class="divider"></div>
        <div class="row">
          ${statusBadge(status)}
          <span class="muted tiny">Текущий статус</span>
        </div>
        <a class="btn btn-soft w-full mt-16" href="#/rating">${icon(
          "trophy",
        )} Посмотреть рейтинг группы</a>
      </section>
    </div>
  `;
}

async function openRescheduleModal(container, lesson, params) {
  let data;
  try {
    data = await api(`/lessons/${lesson.id}/reschedule-options`);
  } catch (error) {
    toast(error.message || "Не удалось загрузить варианты переноса", "error");
    return;
  }

  const current = data.current;
  const options = data.options || [];
  const available = options.filter((item) => item.available && !item.current);
  const optionsHtml = options
    .map((item) => {
      if (item.current) {
        return `<option value="${item.pair_number}" selected disabled>${item.pair_number} пара · ${item.start_time}–${item.end_time} (текущее время)</option>`;
      }
      const suffix = item.available
        ? ""
        : ` — ${escapeHtml(item.reason || "занято")}`;
      return `<option value="${item.pair_number}" ${
        item.available ? "" : "disabled"
      }>${item.pair_number} пара · ${item.start_time}–${item.end_time}${suffix}</option>`;
    })
    .join("");

  const body = `
    <div class="muted small" style="line-height:1.6">
      Текущее время: <strong>${current.start_time}–${current.end_time}</strong>
      (${current.pair_number} пара). Перенести пару можно только на свободное
      время в пределах этого дня и до наступления самого дня.
    </div>
    <div class="field mt-16">
      <label class="field-label" for="reschedule-slot">Новое время</label>
      <select class="select" id="reschedule-slot" ${
        available.length ? "" : "disabled"
      }>
        ${optionsHtml}
      </select>
    </div>
    ${
      available.length
        ? ""
        : '<div class="muted small mt-8">Свободных пар на этот день нет. Освободите время в расписании и попробуйте снова.</div>'
    }
  `;

  const modal = openModal({
    title: "Перенести пару",
    subtitle: `${lesson.discipline} · ${formatLongDate(lesson.date)}`,
    body,
    footer: `
      <button class="btn btn-ghost" type="button" id="reschedule-cancel">Отмена</button>
      <button class="btn btn-primary" type="button" id="reschedule-save" ${
        available.length ? "" : "disabled"
      }>Перенести</button>
    `,
  });

  const select = modal.element.querySelector("#reschedule-slot");
  const saveButton = modal.element.querySelector("#reschedule-save");
  if (select && available.length) {
    select.value = String(available[0].pair_number);
  }
  select?.addEventListener("change", () => {
    if (saveButton) saveButton.disabled = !select.value || select.value === String(current.pair_number);
  });
  modal.element.querySelector("#reschedule-cancel")?.addEventListener("click", modal.close);
  saveButton?.addEventListener("click", async () => {
    const pairNumber = Number(select?.value);
    if (!pairNumber) {
      toast("Выберите новое время", "warning");
      return;
    }
    saveButton.disabled = true;
    saveButton.innerHTML = '<span class="spinner"></span> Переносим…';
    try {
      await put(`/lessons/${lesson.id}/reschedule`, { pair_number: pairNumber });
      modal.close();
      toast("Пара перенесена", "success");
      await renderLesson(container, params);
    } catch (error) {
      toast(error.message || "Не удалось перенести пару", "error");
      saveButton.disabled = false;
      saveButton.innerHTML = "Перенести";
    }
  });
}

export async function renderLesson(container, params = []) {
  const lessonId = Number(params[0]);
  if (!lessonId) {
    container.innerHTML = `<div class="card">${emptyState(
      "alert",
      "Пара не найдена",
      "Вернитесь к расписанию и выберите пару.",
      '<a class="btn btn-soft btn-sm" href="#/schedule">К расписанию</a>',
    )}</div>`;
    return;
  }

  container.innerHTML = `
    <div class="skeleton" style="height: 20px;width: 180px"></div>
    <div class="skeleton mt-12" style="height: 150px;border-radius:22px"></div>
    <div class="skeleton mt-16" style="height: 320px;border-radius:16px"></div>
  `;

  let lesson;
  try {
    lesson = await api(`/lessons/${lessonId}`);
  } catch (error) {
    container.innerHTML = `<div class="card">${emptyState(
      "alert",
      "Не удалось открыть пару",
      escapeHtml(error.message || "Ошибка"),
      '<a class="btn btn-soft btn-sm" href="#/schedule">К расписанию</a>',
    )}</div>`;
    return;
  }

  container.innerHTML = `
    ${lessonHeader(lesson)}
    ${lesson.can_comment ? commentPanel(lesson) : ""}
    ${
      lesson.can_view_full
        ? lesson.can_edit
          ? editablePanel(lesson)
          : `<section class="card attendance-panel">
              <div class="attendance-panel-head">
                <div>
                  <div class="card-title">${icon("list")} Журнал посещаемости</div>
                  <div class="card-subtitle">${escapeHtml(
                    lesson.edit_reason || "Редактирование недоступно",
                  )}</div>
                </div>
                <span class="badge badge-gray">${lesson.attendance_summary.marked}/${lesson.attendance_summary.total} отмечено</span>
              </div>
              ${summaryPills(lesson.attendance_summary)}
              ${readonlyList(lesson)}
            </section>`
        : studentView(lesson)
    }
  `;

  container.querySelectorAll(".teacher-link[data-teacher-id]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      sessionStorage.setItem("schedule_teacher", link.dataset.teacherId);
      goTo(`#/schedule/${link.dataset.lessonDate}`);
    });
  });

  container.querySelector("#reschedule-lesson")?.addEventListener("click", () => {
    openRescheduleModal(container, lesson, params);
  });

  const saveCommentButton = container.querySelector("#save-comment");
  if (saveCommentButton) {
    saveCommentButton.addEventListener("click", async () => {
      const textarea = container.querySelector("#lesson-comment");
      saveCommentButton.disabled = true;
      saveCommentButton.innerHTML = '<span class="spinner"></span> Сохраняем…';
      try {
        await post(`/lessons/${lesson.id}/comment`, {
          comment: textarea?.value.trim() || null,
        });
        toast("Комментарий сохранён", "success");
        await renderLesson(container, params);
      } catch (error) {
        toast(error.message || "Не удалось сохранить комментарий", "error");
        saveCommentButton.disabled = false;
        saveCommentButton.innerHTML = `${icon("check")} Сохранить комментарий`;
      }
    });
  }

  if (!lesson.can_view_full || !lesson.can_edit) return;

  const statuses = new Map(
    (lesson.students || []).map((student) => [student.id, student.status]),
  );
  const list = container.querySelector("#attendance-list");

  const updateRow = (studentId, status) => {
    statuses.set(studentId, status);
    const row = list.querySelector(`.student-row[data-student-id="${studentId}"]`);
    if (!row) return;
    row.querySelectorAll(".status-btn").forEach((button) => {
      button.classList.toggle("active", button.dataset.status === status);
    });
  };

  list.querySelectorAll(".status-btn").forEach((button) => {
    button.addEventListener("click", () => {
      updateRow(Number(button.dataset.studentId), button.dataset.status);
    });
  });

  container.querySelector("#mark-all-present")?.addEventListener("click", () => {
    (lesson.students || []).forEach((student) => updateRow(student.id, "present"));
    toast("Все студенты отмечены как «Был». Не забудьте сохранить.", "info");
  });

  container.querySelector("#save-attendance")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Сохраняем…';
    try {
      const items = (lesson.students || []).map((student) => ({
        student_id: student.id,
        status: statuses.get(student.id) || student.status || "absent",
      }));
      await put(`/lessons/${lesson.id}/attendance`, { items });
      const responsibleSelect = container.querySelector("#responsible-select");
      if (responsibleSelect) {
        const value = responsibleSelect.value ? Number(responsibleSelect.value) : null;
        if (value !== (lesson.responsible?.id || null)) {
          await put(`/lessons/${lesson.id}/responsible`, { student_id: value });
        }
      }
      toast("Посещаемость сохранена", "success");
      await renderLesson(container, params);
    } catch (error) {
      toast(error.message || "Не удалось сохранить", "error");
      button.disabled = false;
      button.innerHTML = `${icon("check")} Сохранить`;
    }
  });
}
