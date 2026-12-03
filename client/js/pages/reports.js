import { download } from "../api.js?v=11";
import { state } from "../state.js?v=11";
import { icon, pageHeader, toast } from "../ui.js?v=11";
import { escapeHtml } from "../utils.js?v=11";

function options(items, valueKey, labelKey, placeholder) {
  return `<option value="">${placeholder}</option>${items
    .map(
      (item) =>
        `<option value="${escapeHtml(item[valueKey])}">${escapeHtml(
          item[labelKey],
        )}</option>`,
    )
    .join("")}`;
}

export async function renderReports(container) {
  const meta = state.meta || {
    groups: [],
    streams: [],
    courses: [],
    disciplines: [],
    teachers: [],
  };
  const isTeacher = state.user.role === "teacher";
  const isAdmin = state.user.permissions?.can_view_admin;

  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("chart")} Excel-выгрузка`,
      title: "Отчёты по посещаемости",
      subtitle:
        "Сводка по студентам и детализация по каждой паре. Фильтры можно комбинировать, отчёт формируется по всем данным до текущего момента.",
      actions: isAdmin
        ? `<a class="btn btn-soft" href="/api/reports/template/schedule.csv">${icon(
            "download",
          )} Шаблон расписания</a>
           <a class="btn btn-soft" href="/api/reports/template/students.csv">${icon(
             "download",
           )} Шаблон студентов</a>`
        : "",
    })}

    <div class="grid grid-main-side">
      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("filter")} Параметры отчёта</div>
            <div class="card-subtitle">Оставьте поля пустыми, чтобы выгрузить все данные</div>
          </div>
        </div>
        <form id="report-form" class="stack">
          <div class="form-grid">
            <div class="field">
              <label class="field-label" for="report-group">Группа</label>
              <select class="select" id="report-group">
                ${options(meta.groups || [], "id", "name", "Все группы")}
              </select>
            </div>
            <div class="field">
              <label class="field-label" for="report-stream">Поток</label>
              <select class="select" id="report-stream">
                <option value="">Все потоки</option>
                ${(meta.streams || [])
                  .map(
                    (stream) =>
                      `<option value="${escapeHtml(stream)}">${escapeHtml(
                        stream,
                      )}</option>`,
                  )
                  .join("")}
              </select>
            </div>
            <div class="field">
              <label class="field-label" for="report-course">Курс</label>
              <select class="select" id="report-course">
                <option value="">Все курсы</option>
                ${(meta.courses || [])
                  .map(
                    (course) =>
                      `<option value="${course}">${course} курс</option>`,
                  )
                  .join("")}
              </select>
            </div>
            <div class="field">
              <label class="field-label" for="report-discipline">Предмет</label>
              <select class="select" id="report-discipline">
                ${options(meta.disciplines || [], "id", "name", "Все предметы")}
              </select>
            </div>
            ${
              isTeacher
                ? ""
                : `<div class="field span-2">
                    <label class="field-label" for="report-teacher">Преподаватель</label>
                    <select class="select" id="report-teacher">
                      ${options(
                        meta.teachers || [],
                        "id",
                        "full_name",
                        "Все преподаватели",
                      )}
                    </select>
                  </div>`
            }
            <div class="field">
              <label class="field-label" for="report-from">Дата с</label>
              <input class="input" id="report-from" type="date" />
            </div>
            <div class="field">
              <label class="field-label" for="report-to">Дата по</label>
              <input class="input" id="report-to" type="date" />
            </div>
          </div>
          <div class="form-actions">
            <button class="btn btn-ghost" type="reset">${icon("refresh")} Сбросить</button>
            <button class="btn btn-primary" type="submit" id="report-download">${icon(
              "download",
            )} Скачать Excel</button>
          </div>
        </form>
      </section>

      <div class="stack">
        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("file")} Что внутри</div>
            </div>
          </div>
          <div class="stack">
            <div class="row" style="align-items:flex-start;gap:10px">
              <span class="stat-icon">${icon("list")}</span>
              <div>
                <div class="small" style="font-weight:700">Лист «Сводка»</div>
                <div class="muted tiny" style="line-height:1.5">Посещаемость каждого студента: всего пар, посещено, пропущено, уважительные причины, процент и стрик.</div>
              </div>
            </div>
            <div class="row" style="align-items:flex-start;gap:10px">
              <span class="stat-icon violet">${icon("file")}</span>
              <div>
                <div class="small" style="font-weight:700">Лист «Детализация»</div>
                <div class="muted tiny" style="line-height:1.5">Каждая пара, студент, статус, комментарий, кто и когда поставил отметку.</div>
              </div>
            </div>
          </div>
        </section>

        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("info")} Доступ</div>
            </div>
          </div>
          <p class="muted small" style="line-height:1.6">
            ${
              isTeacher
                ? "Преподаватель выгружает отчёт только по своим парам. Фильтры по группе и предмету помогают сузить выборку."
                : "Администрация может выгружать отчёты по группе, потоку, курсу, предмету, преподавателю и их комбинациям."
            }
          </p>
        </section>
      </div>
    </div>
  `;

  const form = container.querySelector("#report-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = container.querySelector("#report-download");
    const original = button.innerHTML;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Формируем…';
    try {
      const params = new URLSearchParams();
      const values = {
        group_id: container.querySelector("#report-group")?.value,
        stream: container.querySelector("#report-stream")?.value,
        course: container.querySelector("#report-course")?.value,
        discipline_id: container.querySelector("#report-discipline")?.value,
        teacher_id: container.querySelector("#report-teacher")?.value,
        date_from: container.querySelector("#report-from")?.value,
        date_to: container.querySelector("#report-to")?.value,
      };
      Object.entries(values).forEach(([key, value]) => {
        if (value) params.set(key, value);
      });
      await download(
        `/reports/attendance.xlsx?${params.toString()}`,
        "attendance_report.xlsx",
      );
      toast("Отчёт сформирован и скачан", "success");
    } catch (error) {
      toast(error.message || "Не удалось сформировать отчёт", "error");
    } finally {
      button.disabled = false;
      button.innerHTML = original;
    }
  });
}
