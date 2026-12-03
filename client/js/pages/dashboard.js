import { api } from "../api.js?v=11";
import { state } from "../state.js?v=11";
import {
  bindLessonCards,
  emptyState,
  icon,
  lessonCard,
  pageHeader,
  skeletonPage,
  statCard,
} from "../ui.js?v=11";
import {
  escapeHtml,
  formatDateTime,
  formatLongDate,
  greeting,
  plural,
  shortName,
} from "../utils.js?v=11";

function ring(percentage) {
  const value = Number(percentage || 0);
  return `
    <div class="ring" style="--p:${value}">
      <div class="ring-inner">
        <div class="ring-value">${value.toFixed(1).replace(".0", "")}<span>%</span></div>
        <div class="ring-label">посещаемость</div>
      </div>
    </div>
  `;
}

function achievementCard(achievement) {
  return `
    <div class="achievement-card earned">
      <div class="achievement-emoji">${escapeHtml(achievement.emoji)}</div>
      <div class="achievement-name">${escapeHtml(achievement.title)}</div>
      <div class="achievement-desc">${escapeHtml(achievement.description || "")}</div>
    </div>
  `;
}

function rewardCard(reward) {
  return `
    <div class="reward-card">
      <div class="reward-emoji">${escapeHtml(reward.emoji || "🎁")}</div>
      <div>
        <div class="reward-title">${escapeHtml(reward.title)}</div>
        <div class="reward-desc">${escapeHtml(reward.description || "")}</div>
        <div class="reward-condition">${escapeHtml(reward.condition || "")}</div>
      </div>
    </div>
  `;
}

function renderStudent(container, data) {
  const user = data.user;
  const overall = data.overall;
  const rank = data.rank;
  const todayLessons = data.today_lessons || [];
  const nextLesson = data.next_lesson;
  const achievements = data.achievements || [];
  const rewards = data.rewards || [];

  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("sparkles")} ${formatLongDate(data.today)}`,
      title: `${greeting()}, ${escapeHtml(shortName(user.full_name))}!`,
      subtitle:
        "Ваш день в ЭСУП: пары, посещаемость и место в рейтинге группы.",
      actions: `
        <a class="btn btn-soft" href="#/schedule">${icon("calendar")} Расписание</a>
        <a class="btn btn-primary" href="#/rating">${icon("trophy")} Рейтинг</a>
      `,
    })}

    <section class="hero">
      <div class="hero-top">
        <div>
          <div class="hero-kicker">Личный прогресс</div>
          <h2>${overall.percentage >= 90 ? "Отличная посещаемость" : overall.percentage >= 75 ? "Хороший темп" : "Есть над чем поработать"}</h2>
          <p>
            ${overall.attended} из ${overall.total} ${plural(overall.total, ["пары", "пар", "пар"])} посещено.
            ${overall.current_streak > 0 ? `Сейчас у вас серия из ${overall.current_streak} ${plural(overall.current_streak, ["пары", "пар", "пар"])} подряд.` : "Начните новую серию на следующей паре."}
          </p>
        </div>
        <span class="badge badge-blue">${escapeHtml(user.group_name || "Группа")} · подгруппа ${escapeHtml(user.subgroup || "—")}</span>
      </div>
      <div class="hero-content">
        ${ring(overall.percentage)}
        <div class="hero-stats">
          <div class="hero-stat">
            <div class="hero-stat-label">Место в группе</div>
            <div class="hero-stat-value">${rank.rank ? `#${rank.rank}` : "—"}<small>из ${rank.total}</small></div>
          </div>
          <div class="hero-stat">
            <div class="hero-stat-label">Серия</div>
            <div class="hero-stat-value">${overall.current_streak}<small>пар подряд</small></div>
          </div>
          <div class="hero-stat">
            <div class="hero-stat-label">Достижения</div>
            <div class="hero-stat-value">${achievements.length}<small>${plural(achievements.length, ["награда", "награды", "наград"])}</small></div>
          </div>
        </div>
      </div>
      <div class="hero-actions">
        <a class="btn btn-sm" href="#/schedule">${icon("calendar")} Все пары на неделю</a>
        <a class="btn btn-sm" href="#/rating">${icon("flame")} Мой рейтинг</a>
      </div>
    </section>

    <div class="grid grid-main-side mt-16">
      <div class="stack">
        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("calendar")} Сегодня</div>
              <div class="card-subtitle">${escapeHtml(formatLongDate(data.today))}</div>
            </div>
            <a class="card-link" href="#/schedule/${data.today}">Открыть день</a>
          </div>
          ${
            todayLessons.length
              ? `<div class="lesson-list">${todayLessons.map((lesson) => lessonCard(lesson)).join("")}</div>`
              : emptyState(
                  "coffee",
                  "Сегодня пар нет",
                  "Можно отдохнуть или посмотреть расписание на следующую неделю.",
                  '<a class="btn btn-soft btn-sm" href="#/schedule">Открыть расписание</a>',
                )
          }
        </section>

        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("clock")} Ближайшая пара</div>
              <div class="card-subtitle">Что будет дальше по расписанию</div>
            </div>
          </div>
          ${
            nextLesson
              ? `<div class="row" style="align-items:flex-start;gap:14px">
                  <div class="avatar avatar-lg">${icon("book")}</div>
                  <div class="flex-1">
                    <div style="font-size:16px;font-weight:800">${escapeHtml(nextLesson.discipline)}</div>
                    <div class="muted small" style="margin-top:4px">${escapeHtml(formatLongDate(nextLesson.date))} · ${escapeHtml(nextLesson.start_time)}–${escapeHtml(nextLesson.end_time)}</div>
                    <div class="lesson-meta">
                      ${nextLesson.teacher_name ? `<span class="chip">${icon("user")} ${escapeHtml(nextLesson.teacher_name)}</span>` : ""}
                      ${nextLesson.room ? `<span class="chip">${icon("pin")} ${escapeHtml(nextLesson.room)}</span>` : ""}
                      ${nextLesson.lesson_type ? `<span class="chip">${icon("book")} ${escapeHtml(nextLesson.lesson_type)}</span>` : ""}
                    </div>
                  </div>
                  <a class="btn btn-soft btn-sm" href="#/lesson/${nextLesson.id}">Подробнее</a>
                </div>`
              : emptyState("calendar", "Пока всё", "Ближайших пар в расписании нет.")
          }
        </section>
      </div>

      <div class="stack">
        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("award")} Достижения</div>
              <div class="card-subtitle">Стикеры за посещаемость и серии</div>
            </div>
            <a class="card-link" href="#/profile">Все</a>
          </div>
          ${
            achievements.length
              ? `<div class="achievements-grid">${achievements
                  .slice(0, 4)
                  .map(achievementCard)
                  .join("")}</div>`
              : emptyState("star", "Пока пусто", "Посещайте пары, чтобы получить первый стикер.")
          }
        </section>

        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("trophy")} Награды семестра</div>
              <div class="card-subtitle">Что можно получить за активность</div>
            </div>
          </div>
          ${
            rewards.length
              ? `<div class="stack">${rewards.slice(0, 3).map(rewardCard).join("")}</div>`
              : emptyState("trophy", "Награды не заданы", "Администрация ещё не добавила награды.")
          }
        </section>
      </div>
    </div>
  `;

  bindLessonCards(container);
}

function renderTeacher(container, data) {
  const user = data.user;
  const teacher = data.teacher;
  const todayLessons = teacher.today_lessons || [];
  const nextLesson = teacher.next_lesson;
  const attendance = teacher.today_attendance || { total: 0, marked: 0, attended: 0 };
  const percentage = attendance.total
    ? Math.round((attendance.attended / attendance.total) * 100)
    : 0;

  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("calendar")} ${formatLongDate(data.today)}`,
      title: `${greeting()}, ${escapeHtml(shortName(user.full_name))}!`,
      subtitle: "Пары на сегодня и быстрый переход к журналу посещаемости.",
      actions: `
        <a class="btn btn-soft" href="#/schedule">${icon("calendar")} Расписание</a>
        <a class="btn btn-primary" href="#/reports">${icon("download")} Отчёт</a>
      `,
    })}

    <div class="grid grid-4">
      ${statCard({
        label: "Пар сегодня",
        value: teacher.lessons_today,
        note: "<strong>Рабочий день</strong> в расписании",
        icon: "calendar",
      })}
      ${statCard({
        label: "Пар на неделе",
        value: teacher.lessons_week,
        note: "с понедельника по воскресенье",
        icon: "list",
        tone: "violet",
      })}
      ${statCard({
        label: "Студентов",
        value: teacher.students_total,
        note: "в ваших группах",
        icon: "users",
        tone: "green",
      })}
      ${statCard({
        label: "Посещаемость сегодня",
        value: `${attendance.attended}/${attendance.total}`,
        note: `<strong>${percentage}%</strong> отмеченных студентов`,
        icon: "percent",
        tone: "amber",
      })}
    </div>

    <div class="grid grid-main-side mt-16">
      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("book")} Мои пары сегодня</div>
            <div class="card-subtitle">Нажмите «Отметить», чтобы заполнить журнал</div>
          </div>
          <a class="card-link" href="#/schedule/${data.today}">Весь день</a>
        </div>
        ${
          todayLessons.length
            ? `<div class="lesson-list">${todayLessons.map((lesson) => lessonCard(lesson)).join("")}</div>`
            : emptyState(
                "coffee",
                "Сегодня пар нет",
                "Посмотрите расписание на другие дни недели.",
                '<a class="btn btn-soft btn-sm" href="#/schedule">Открыть расписание</a>',
              )
        }
      </section>

      <div class="stack">
        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("clock")} Следующая пара</div>
            </div>
          </div>
          ${
            nextLesson
              ? `<div>
                  <div style="font-size:15px;font-weight:800">${escapeHtml(nextLesson.discipline)}</div>
                  <div class="muted small mt-8">${escapeHtml(formatLongDate(nextLesson.date))} · ${escapeHtml(nextLesson.start_time)}–${escapeHtml(nextLesson.end_time)}</div>
                  <div class="lesson-meta">
                    <span class="chip">${icon("users")} ${escapeHtml(nextLesson.group_name)}</span>
                    ${nextLesson.room ? `<span class="chip">${icon("pin")} ${escapeHtml(nextLesson.room)}</span>` : ""}
                  </div>
                  <a class="btn btn-soft btn-sm mt-12" href="#/lesson/${nextLesson.id}">Открыть пару</a>
                </div>`
              : emptyState("calendar", "Ближайших пар нет", "Можно проверить расписание на следующую неделю.")
          }
        </section>

        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("chart")} Быстрые действия</div>
            </div>
          </div>
          <div class="stack">
            <a class="btn btn-soft w-full" href="#/reports">${icon("download")} Скачать отчёт по посещаемости</a>
            <a class="btn w-full" href="#/schedule">${icon("calendar")} Открыть полное расписание</a>
            <a class="btn w-full" href="#/rating">${icon("trophy")} Рейтинг групп</a>
          </div>
        </section>
      </div>
    </div>
  `;

  bindLessonCards(container);
}

async function renderAdmin(container, data) {
  const overview = await api("/admin/overview");
  const counts = overview.counts;
  const lastImport = overview.last_import;
  const user = data.user;

  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("shield")} ${formatLongDate(data.today)}`,
      title: `${greeting()}, ${escapeHtml(shortName(user.full_name))}!`,
      subtitle: "Сводка по системе, последний импорт и быстрые действия администрации.",
      actions: `
        <a class="btn btn-soft" href="#/reports">${icon("chart")} Отчёты</a>
        <a class="btn btn-primary" href="#/admin">${icon("upload")} Импорт</a>
      `,
    })}

    <div class="grid grid-4">
      ${statCard({ label: "Пользователи", value: counts.users, note: `${counts.students} студентов · ${counts.teachers} преподавателей`, icon: "users" })}
      ${statCard({ label: "Группы", value: counts.groups, note: `${counts.disciplines} предметов`, icon: "book", tone: "violet" })}
      ${statCard({ label: "Пары", value: counts.lessons, note: `${counts.lessons_today} сегодня`, icon: "calendar", tone: "green" })}
      ${statCard({ label: "Отметки", value: counts.attendance, note: "записей посещаемости", icon: "check", tone: "amber" })}
    </div>

    <div class="grid grid-main-side mt-16">
      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("file")} Последний импорт</div>
            <div class="card-subtitle">Расписание и списки студентов</div>
          </div>
          <a class="card-link" href="#/admin">К импорту</a>
        </div>
        ${
          lastImport
            ? `<div class="row-between" style="align-items:flex-start">
                <div>
                  <div style="font-size:14px;font-weight:750">${escapeHtml(lastImport.filename)}</div>
                  <div class="muted small mt-8">${escapeHtml(lastImport.kind === "schedule" ? "Расписание" : "Студенты")} · ${escapeHtml(formatDateTime(lastImport.created_at))}</div>
                </div>
                <span class="badge badge-${lastImport.status === "ok" ? "green" : "amber"}">${lastImport.status === "ok" ? "Успешно" : "С замечаниями"}</span>
              </div>
              <div class="lesson-meta mt-12">
                ${
                  lastImport.summary?.lessons_created !== undefined
                    ? `<span class="chip">${icon("calendar")} Создано пар: ${lastImport.summary.lessons_created}</span>`
                    : ""
                }
                ${
                  lastImport.summary?.students_created !== undefined
                    ? `<span class="chip">${icon("users")} Создано студентов: ${lastImport.summary.students_created}</span>`
                    : ""
                }
                ${
                  lastImport.summary?.lessons_skipped
                    ? `<span class="chip">Пропущено дублей: ${lastImport.summary.lessons_skipped}</span>`
                    : ""
                }
              </div>
              ${
                lastImport.summary?.warnings?.length
                  ? `<div class="import-result" style="background:var(--warning-soft);border-color:rgba(217,119,6,.14)"><strong>Замечания:</strong><ul>${lastImport.summary.warnings
                      .slice(0, 4)
                      .map((warning) => `<li>${escapeHtml(warning)}</li>`)
                      .join("")}</ul></div>`
                  : ""
              }`
            : emptyState("upload", "Импортов пока нет", "Загрузите PDF с расписанием или CSV со студентами.")
        }
      </section>

      <div class="stack">
        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("sparkles")} Демо-режим</div>
            </div>
          </div>
          <p class="muted small" style="line-height:1.6">
            В системе уже есть группа <strong>ИДБ-25-12</strong>, расписание из PDF,
            20 студентов, преподаватели и заполненная посещаемость.
            Используйте демо-аккаунты для проверки сценариев.
          </p>
          <div class="divider"></div>
          <div class="stack">
            <a class="btn btn-soft w-full" href="#/reports">${icon("chart")} Перейти к отчётам</a>
            <a class="btn w-full" href="#/rating">${icon("trophy")} Посмотреть рейтинг</a>
          </div>
        </section>
        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("info")} Подсказка</div>
            </div>
          </div>
          <p class="muted small" style="line-height:1.6">
            Документация API доступна по адресу <span class="mono">/docs</span>.
            Импорт расписания поддерживает PDF, CSV и XLSX.
          </p>
        </section>
      </div>
    </div>
  `;
}

export async function renderDashboard(container) {
  container.innerHTML = skeletonPage();
  try {
    const data = await api("/me/stats");
    if (data.role_stats === "student") {
      renderStudent(container, data);
    } else if (data.role_stats === "teacher") {
      renderTeacher(container, data);
    } else {
      await renderAdmin(container, data);
    }
  } catch (error) {
    container.innerHTML = `<div class="card">${emptyState(
      "alert",
      "Не удалось загрузить дашборд",
      escapeHtml(error.message || "Ошибка"),
    )}</div>`;
  }
}
