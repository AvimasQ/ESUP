import { api, del, patch, post, upload } from "../api.js?v=11";
import { state } from "../state.js?v=11";
import {
  avatar,
  emptyState,
  icon,
  openModal,
  pageHeader,
  statCard,
  toast,
} from "../ui.js?v=11";
import {
  escapeHtml,
  formatDateTime,
  plural,
  roleLabel,
} from "../utils.js?v=11";

const adminState = {
  users: [],
  groups: [],
  overview: null,
  imports: [],
  filters: { search: "", role: "", groupId: "" },
  flash: null,
};

function flashHtml() {
  if (!adminState.flash) return "";
  const { type, html } = adminState.flash;
  return `<div class="import-result ${type === "error" ? "error" : ""}" style="margin-bottom:18px">
    ${html}
    <button class="btn btn-sm btn-ghost" type="button" id="flash-close" style="margin-top:8px">Скрыть</button>
  </div>`;
}

function summaryList(items) {
  return `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
}

function scheduleResultHtml(result) {
  const ownerLabel =
    result.kind === "teacher"
      ? `Преподаватель: ${result.teacher || result.owner || "—"}`
      : `Группа: ${result.group || result.owner || "—"}`;
  const items = [
    ownerLabel,
    `Найдено занятий в файле: ${result.lessons_found ?? "—"}`,
    `Создано пар: ${result.lessons_created ?? 0}`,
    `Пропущено дублей: ${result.lessons_skipped ?? 0}`,
  ];
  if (result.teachers_created) items.push(`Создано преподавателей: ${result.teachers_created}`);
  if (result.disciplines_created) items.push(`Создано предметов: ${result.disciplines_created}`);
  if (result.merged_cells) {
    items.push(`Обработано объединённых ячеек PDF: ${result.merged_cells}`);
  }
  const warnings = result.warnings?.length
    ? `<div class="mt-8"><strong>Замечания:</strong>${summaryList(result.warnings.slice(0, 8))}</div>`
    : "";
  const errors = result.errors?.length
    ? `<div class="mt-8"><strong>Ошибки:</strong>${summaryList(result.errors.slice(0, 8))}</div>`
    : "";
  return `<strong>Импорт расписания завершён</strong>${summaryList(items)}${warnings}${errors}`;
}

function studentsResultHtml(result) {
  const items = [
    `Создано студентов: ${result.students_created ?? 0}`,
    `Обновлено студентов: ${result.students_updated ?? 0}`,
  ];
  const credentials = result.credentials?.length
    ? `<div class="mt-8"><strong>Новые аккаунты (пароль по умолчанию student123):</strong>${summaryList(
        result.credentials
          .slice(0, 10)
          .map(
            (item) =>
              `${item.full_name} — логин ${item.login}, пароль ${item.password}`,
          ),
      )}${result.credentials.length > 10 ? `<div class="tiny mt-8">…и ещё ${result.credentials.length - 10}</div>` : ""}</div>`
    : "";
  const errors = result.errors?.length
    ? `<div class="mt-8"><strong>Ошибки:</strong>${summaryList(result.errors.slice(0, 8))}</div>`
    : "";
  const warnings = result.warnings?.length
    ? `<div class="mt-8"><strong>Предупреждения:</strong>${summaryList(
        result.warnings.slice(0, 8),
      )}</div>`
    : "";
  return `<strong>Импорт студентов завершён</strong>${summaryList(items)}${credentials}${warnings}${errors}`;
}

function userRows() {
  const { search, role, groupId } = adminState.filters;
  const query = search.trim().toLowerCase();
  return adminState.users.filter((user) => {
    if (role && user.role !== role) return false;
    if (groupId && String(user.group_id) !== String(groupId)) return false;
    if (
      query &&
      !`${user.full_name} ${user.login}`.toLowerCase().includes(query)
    ) {
      return false;
    }
    return true;
  });
}

function usersTableHtml() {
  const users = userRows();
  if (!users.length) {
    return emptyState(
      "users",
      "Пользователи не найдены",
      "Измените фильтры или импортируйте список студентов.",
    );
  }
  return `<div class="table-wrap">
    <table class="table">
      <thead>
        <tr>
          <th>Пользователь</th>
          <th>Логин</th>
          <th>Роль</th>
          <th>Группа</th>
          <th>Староста</th>
          <th>Статус</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        ${users
          .map(
            (user) => `
            <tr>
              <td>
                <div class="student-cell">
                  ${avatar(user, "avatar-sm")}
                  <div>
                    <div class="student-cell-name">${escapeHtml(user.full_name)}${
                      user.display_emoji ? ` ${escapeHtml(user.display_emoji)}` : ""
                    }</div>
                    <div class="student-cell-sub">${
                      user.subgroup ? `подгруппа ${escapeHtml(user.subgroup)}` : "—"
                    }</div>
                  </div>
                </div>
              </td>
              <td><span class="mono tiny">${escapeHtml(user.login)}</span></td>
              <td><span class="role-pill ${escapeHtml(user.role)}">${escapeHtml(
                roleLabel(user.role),
              )}</span></td>
              <td>${escapeHtml(user.group_name || "—")}</td>
              <td>${user.is_starosta ? '<span class="badge badge-blue">да</span>' : '<span class="muted tiny">—</span>'}</td>
              <td>${
                user.is_active
                  ? '<span class="badge badge-green">активен</span>'
                  : '<span class="badge badge-gray">отключён</span>'
              }</td>
              <td>
                ${
                  user.role === "tech"
                    ? `<span class="muted tiny lock-note">${icon(
                        "lock",
                      )} защищено</span>`
                    : `<div class="row" style="gap:4px;justify-content:flex-end">
                        <button class="btn btn-sm btn-ghost user-edit" type="button" data-user-id="${user.id}">
                          ${icon("edit")} Изменить
                        </button>
                        ${
                          user.id !== state.user.id
                            ? `<button class="btn btn-sm btn-ghost user-delete" type="button" data-user-id="${user.id}" title="Удалить" aria-label="Удалить" style="color:var(--danger)">${icon(
                                "trash",
                              )}</button>`
                            : ""
                        }
                      </div>`
                }
              </td>
            </tr>
          `,
          )
          .join("")}
      </tbody>
    </table>
  </div>`;
}

function bindUserTable(container) {
  container.querySelectorAll(".user-edit").forEach((button) => {
    button.addEventListener("click", () => {
      const user = adminState.users.find(
        (item) => item.id === Number(button.dataset.userId),
      );
      if (user) openUserEditor(user, container);
    });
  });
  container.querySelectorAll(".user-delete").forEach((button) => {
    button.addEventListener("click", () => {
      const user = adminState.users.find(
        (item) => item.id === Number(button.dataset.userId),
      );
      if (user) openDeleteUserModal(user, container);
    });
  });
}

function openUserEditor(user, container) {
  const groups = state.meta?.groups || adminState.groups || [];
  const isSelf = user.id === state.user.id;
  const body = `
    <div class="stack">
      <div class="row" style="gap:12px">
        ${avatar(user, "avatar-lg")}
        <div>
          <div style="font-size:16px;font-weight:800">${escapeHtml(user.full_name)}</div>
          <div class="muted small">${escapeHtml(user.login)} · ${escapeHtml(
            roleLabel(user.role),
          )}</div>
        </div>
      </div>
      <div class="form-grid" style="grid-template-columns:1fr 1fr">
        <div class="field">
          <label class="field-label" for="edit-role">Роль</label>
          <select class="select" id="edit-role" ${
            isSelf || user.role === "tech" ? "disabled" : ""
          }>
            <option value="student" ${user.role === "student" ? "selected" : ""}>Студент</option>
            <option value="teacher" ${user.role === "teacher" ? "selected" : ""}>Преподаватель</option>
            <option value="admin" ${user.role === "admin" ? "selected" : ""}>Администрация</option>
          </select>
        </div>
        <div class="field">
          <label class="field-label" for="edit-active">Статус</label>
          <select class="select" id="edit-active" ${
            isSelf || user.role === "tech" ? "disabled" : ""
          }>
            <option value="1" ${user.is_active ? "selected" : ""}>Активен</option>
            <option value="0" ${!user.is_active ? "selected" : ""}>Отключён</option>
          </select>
        </div>
        <div class="field" id="group-field">
          <label class="field-label" for="edit-group">Группа</label>
          <select class="select" id="edit-group">
            <option value="">Без группы</option>
            ${groups
              .map(
                (group) =>
                  `<option value="${group.id}" ${
                    group.id === user.group_id ? "selected" : ""
                  }>${escapeHtml(group.name)}</option>`,
              )
              .join("")}
          </select>
        </div>
        <div class="field" id="subgroup-field">
          <label class="field-label" for="edit-subgroup">Подгруппа</label>
          <select class="select" id="edit-subgroup">
            <option value="">Не указана</option>
            ${["А", "Б", "В", "Г"]
              .map(
                (subgroup) =>
                  `<option value="${subgroup}" ${
                    user.subgroup === subgroup ? "selected" : ""
                  }>${subgroup}</option>`,
              )
              .join("")}
          </select>
        </div>
      </div>
      <div id="starosta-field">
        <label class="checkbox-row">
          <input type="checkbox" id="edit-starosta" ${
            user.is_starosta ? "checked" : ""
          } />
          Староста группы
        </label>
        <div class="muted tiny" style="margin-left:25px">
          В группе должен быть один староста. При назначении флаг снимется
          с другого студента.
        </div>
      </div>
      ${
        isSelf
          ? '<div class="muted tiny">Свою роль изменить нельзя, чтобы не потерять доступ.</div>'
          : ""
      }
    </div>
  `;
  const modal = openModal({
    title: "Карточка пользователя",
    subtitle: "Роль, группа и статус доступа",
    body,
    footer: `<button class="btn btn-ghost" type="button" id="edit-cancel">Отмена</button>
             <button class="btn btn-primary" type="button" id="edit-save">${icon(
               "check",
             )} Сохранить</button>`,
  });

  const roleSelect = modal.element.querySelector("#edit-role");
  const groupField = modal.element.querySelector("#group-field");
  const subgroupField = modal.element.querySelector("#subgroup-field");
  const starostaField = modal.element.querySelector("#starosta-field");

  const updateVisibility = () => {
    const isStudent = roleSelect.value === "student";
    [groupField, subgroupField, starostaField].forEach((element) => {
      element.style.display = isStudent ? "" : "none";
    });
  };
  roleSelect.addEventListener("change", updateVisibility);
  updateVisibility();

  modal.element.querySelector("#edit-cancel").addEventListener("click", modal.close);
  modal.element.querySelector("#edit-save").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Сохраняем…';
    const payload = {};
    if (!isSelf && user.role !== "tech") payload.role = roleSelect.value;
    payload.is_active = modal.element.querySelector("#edit-active").value === "1";
    if (roleSelect.value === "student") {
      const groupValue = modal.element.querySelector("#edit-group").value;
      payload.group_id = groupValue ? Number(groupValue) : null;
      payload.subgroup =
        modal.element.querySelector("#edit-subgroup").value || "";
      payload.is_starosta = modal.element.querySelector("#edit-starosta").checked;
    }
    try {
      await patch(`/admin/users/${user.id}`, payload);
      adminState.flash = {
        type: "ok",
        html: `<strong>Пользователь обновлён</strong><div class="tiny mt-8">${escapeHtml(
          user.full_name,
        )}</div>`,
      };
      modal.close();
      await reload(container);
      toast("Изменения сохранены", "success");
    } catch (error) {
      toast(error.message || "Не удалось сохранить", "error");
      button.disabled = false;
      button.innerHTML = `${icon("check")} Сохранить`;
    }
  });
}

function openCreateUserModal(container) {
  const groups = state.meta?.groups || adminState.groups || [];
  const subgroups = state.meta?.subgroups || ["А", "Б", "В", "Г"];
  const body = `
    <div class="stack">
      <div class="form-grid" style="grid-template-columns:1fr 1fr">
        <div class="field">
          <label class="field-label" for="create-fullname">ФИО</label>
          <input class="input" id="create-fullname" placeholder="Иванов Иван Иванович" autocomplete="off" />
        </div>
        <div class="field">
          <label class="field-label" for="create-login">Логин</label>
          <input class="input" id="create-login" placeholder="ivanov" autocomplete="off" />
        </div>
        <div class="field">
          <label class="field-label" for="create-password">Пароль</label>
          <input class="input" id="create-password" type="password" placeholder="не короче 6 символов" autocomplete="new-password" />
        </div>
        <div class="field">
          <label class="field-label" for="create-role">Роль</label>
          <select class="select" id="create-role">
            <option value="student">Студент</option>
            <option value="teacher">Преподаватель</option>
            <option value="admin">Администрация</option>
          </select>
        </div>
      </div>

      <div id="create-student-fields">
        <div class="form-grid" style="grid-template-columns:1fr 1fr">
          <div class="field">
            <label class="field-label" for="create-group">Группа</label>
            <select class="select" id="create-group">
              <option value="">Без группы</option>
              ${groups
                .map(
                  (group) =>
                    `<option value="${group.id}">${escapeHtml(group.name)}</option>`,
                )
                .join("")}
            </select>
          </div>
          <div class="field">
            <label class="field-label" for="create-subgroup">Подгруппа</label>
            <select class="select" id="create-subgroup">
              <option value="">Не указана</option>
              ${subgroups
                .map(
                  (subgroup) =>
                    `<option value="${escapeHtml(subgroup)}">${escapeHtml(
                      subgroup,
                    )}</option>`,
                )
                .join("")}
            </select>
          </div>
        </div>
        <label class="checkbox-row">
          <input type="checkbox" id="create-starosta" />
          Староста группы
        </label>
        <div class="muted tiny" style="margin-left:25px">
          В группе может быть один староста. При назначении флаг снимется с другого.
        </div>
      </div>

      <label class="checkbox-row">
        <input type="checkbox" id="create-active" checked />
        Активен
      </label>
      <div class="muted tiny">
        Пароль будет сохранён в виде хеша и понадобится пользователю для входа.
        Техническую роль нельзя создать через интерфейс.
      </div>
    </div>
  `;

  const modal = openModal({
    title: "Новый пользователь",
    subtitle: "Создание представителя роли",
    body,
    footer: `<button class="btn btn-ghost" type="button" id="create-cancel">Отмена</button>
             <button class="btn btn-primary" type="button" id="create-save">${icon(
               "plus",
             )} Создать</button>`,
  });

  const roleSelect = modal.element.querySelector("#create-role");
  const studentFields = modal.element.querySelector("#create-student-fields");
  const updateVisibility = () => {
    studentFields.style.display = roleSelect.value === "student" ? "" : "none";
  };
  roleSelect.addEventListener("change", updateVisibility);
  updateVisibility();

  modal.element.querySelector("#create-cancel").addEventListener("click", modal.close);
  modal.element.querySelector("#create-save").addEventListener("click", async (event) => {
    const fullName = modal.element.querySelector("#create-fullname").value.trim();
    const login = modal.element.querySelector("#create-login").value.trim();
    const password = modal.element.querySelector("#create-password").value;
    const role = roleSelect.value;
    if (!fullName || !login) {
      toast("Укажите ФИО и логин", "warning");
      return;
    }
    if (password.length < 6) {
      toast("Пароль должен быть не короче 6 символов", "warning");
      return;
    }
    const groupValue = modal.element.querySelector("#create-group").value;
    const subgroup =
      modal.element.querySelector("#create-subgroup").value || null;
    const payload = {
      full_name: fullName,
      login,
      password,
      role,
      group_id:
        role === "student" && groupValue ? Number(groupValue) : null,
      subgroup: role === "student" ? subgroup : null,
      is_starosta:
        role === "student"
          ? modal.element.querySelector("#create-starosta").checked
          : false,
      is_active: modal.element.querySelector("#create-active").checked,
    };

    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Создаём…';
    try {
      const user = await post("/admin/users", payload);
      adminState.flash = {
        type: "ok",
        html: `<strong>Пользователь создан</strong>
          <div class="tiny mt-8">${escapeHtml(user.full_name)} · логин
          <span class="mono">${escapeHtml(user.login)}</span> · ${escapeHtml(
            roleLabel(user.role),
          )}</div>`,
      };
      modal.close();
      await reload(container);
      toast("Пользователь создан", "success");
    } catch (error) {
      toast(error.message || "Не удалось создать пользователя", "error");
      button.disabled = false;
      button.innerHTML = `${icon("plus")} Создать`;
    }
  });
}

function openDeleteUserModal(user, container) {
  const warnings = [];
  if (user.is_starosta) {
    warnings.push(
      "Пользователь является старостой группы. После удаления назначьте нового старосту.",
    );
  }
  if (user.role === "teacher") {
    warnings.push("Пары преподавателя останутся в расписании без преподавателя.");
  }
  if (user.role === "student") {
    warnings.push("Записи посещаемости и достижения студента будут удалены.");
  }
  const body = `
    <div class="stack">
      <p class="small" style="line-height:1.6">
        Удалить пользователя <strong>${escapeHtml(user.full_name)}</strong>?
      </p>
      <div class="muted small">
        Логин: <span class="mono">${escapeHtml(user.login)}</span> ·
        роль: ${escapeHtml(roleLabel(user.role))}
        ${user.group_name ? ` · группа: ${escapeHtml(user.group_name)}` : ""}
      </div>
      ${warnings
        .map(
          (warning) =>
            `<div class="lesson-comment">${icon("alert")}<span>${escapeHtml(
              warning,
            )}</span></div>`,
        )
        .join("")}
      <div class="import-result error">Действие необратимо.</div>
    </div>
  `;
  const modal = openModal({
    title: "Удалить пользователя?",
    subtitle: "Подтверждение удаления",
    body,
    footer: `<button class="btn btn-ghost" type="button" id="delete-cancel">Отмена</button>
             <button class="btn btn-danger" type="button" id="delete-confirm">${icon(
               "trash",
             )} Удалить</button>`,
  });

  modal.element.querySelector("#delete-cancel").addEventListener("click", modal.close);
  modal.element.querySelector("#delete-confirm").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Удаляем…';
    try {
      const response = await del(`/admin/users/${user.id}`);
      const warningHtml = response.warnings?.length
        ? `<div class="mt-8"><strong>Обратите внимание:</strong>${summaryList(
            response.warnings,
          )}</div>`
        : "";
      adminState.flash = {
        type: "ok",
        html: `<strong>Пользователь удалён</strong>
          <div class="tiny mt-8">${escapeHtml(user.full_name)} · ${escapeHtml(
            user.login,
          )}</div>${warningHtml}`,
      };
      modal.close();
      await reload(container);
      toast("Пользователь удалён", "success");
      if (response.warnings?.length) {
        toast(response.warnings.join(" "), "warning");
      }
    } catch (error) {
      toast(error.message || "Не удалось удалить пользователя", "error");
      button.disabled = false;
      button.innerHTML = `${icon("trash")} Удалить`;
    }
  });
}

async function reload(container) {
  const [overview, usersData, groupsData, importsData] = await Promise.all([
    api("/admin/overview"),
    api("/admin/users"),
    api("/admin/groups"),
    api("/admin/imports"),
  ]);
  adminState.overview = overview;
  adminState.users = usersData.users || [];
  adminState.groups = groupsData.groups || [];
  adminState.imports = importsData.imports || [];
  renderAdminPage(container);
}

function renderAdminPage(container) {
  const overview = adminState.overview;
  const counts = overview?.counts || {};
  const groups = adminState.groups;
  const imports = adminState.imports;
  const currentYear = new Date().getFullYear();

  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("shield")} Управление`,
      title: "Админка",
      subtitle:
        "Импорт расписания и студентов, роли, группы и история загрузок.",
      actions: `
        <button class="btn btn-soft" type="button" id="recalc-achievements">${icon(
          "refresh",
        )} Пересчитать достижения</button>
        <a class="btn btn-primary" href="#/reports">${icon("chart")} Отчёты</a>
      `,
    })}
    ${flashHtml()}

    <div class="grid grid-4">
      ${statCard({ label: "Пользователи", value: counts.users || 0, note: `${counts.students || 0} студентов`, icon: "users" })}
      ${statCard({ label: "Группы", value: counts.groups || 0, note: `${counts.disciplines || 0} предметов`, icon: "book", tone: "violet" })}
      ${statCard({ label: "Пары", value: counts.lessons || 0, note: `${counts.lessons_today || 0} сегодня`, icon: "calendar", tone: "green" })}
      ${statCard({ label: "Отметки", value: counts.attendance || 0, note: "записей посещаемости", icon: "check", tone: "amber" })}
    </div>

    <div class="import-grid mt-16">
      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("upload")} Импорт расписания</div>
            <div class="card-subtitle">
              PDF расписания группы или преподавателя, CSV или XLSX
            </div>
          </div>
          <a class="card-link" href="/api/reports/template/schedule.csv">${icon(
            "download",
          )} Шаблон</a>
        </div>
        <div class="field mb-12">
          <label class="field-label" for="schedule-file">Файл расписания</label>
          <label class="file-drop" for="schedule-file">
            ${icon("upload")}
            <strong>Выберите PDF, CSV или XLSX</strong>
            <span>
              PDF с заголовком группы или ФИО преподавателя — сетка «дни × пары»
            </span>
            <input id="schedule-file" type="file" accept=".pdf,.csv,.xlsx,.xlsm" />
          </label>
        </div>
        <div class="row" style="align-items:flex-end;gap:10px;flex-wrap:wrap">
          <div class="field" style="width:140px">
            <label class="field-label" for="schedule-year">Год</label>
            <input class="input" id="schedule-year" type="number" min="2000" max="2100" value="${currentYear}" />
          </div>
          <button class="btn btn-primary" type="button" id="schedule-import-btn">${icon(
            "upload",
          )} Импортировать</button>
          <button class="btn btn-soft" type="button" id="demo-schedule-import">${icon(
            "sparkles",
          )} Демо из PDF</button>
        </div>
      </section>

      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("users")} Импорт студентов</div>
            <div class="card-subtitle">CSV или XLSX со списком группы</div>
          </div>
          <a class="card-link" href="/api/reports/template/students.csv">${icon(
            "download",
          )} Шаблон</a>
        </div>
        <div class="field mb-12">
          <label class="field-label" for="students-file">Файл студентов</label>
          <label class="file-drop" for="students-file">
            ${icon("users")}
            <strong>Выберите CSV или XLSX</strong>
            <span>Колонки: group, full_name, login, subgroup, is_starosta</span>
            <input id="students-file" type="file" accept=".csv,.xlsx,.xlsm" />
          </label>
        </div>
        <div class="row" style="flex-wrap:wrap">
          <button class="btn btn-primary" type="button" id="students-import-btn">${icon(
            "upload",
          )} Импортировать</button>
          <button class="btn btn-soft" type="button" id="demo-students-import">${icon(
            "sparkles",
          )} Демо-CSV</button>
        </div>
      </section>
    </div>

    <section class="card mt-16">
      <div class="card-head">
        <div>
          <div class="card-title">${icon("users")} Пользователи</div>
          <div class="card-subtitle">${adminState.users.length} ${plural(
            adminState.users.length,
            ["запись", "записи", "записей"],
          )} в системе</div>
        </div>
        <button class="btn btn-primary btn-sm" type="button" id="add-user-btn">
          ${icon("plus")} Добавить пользователя
        </button>
      </div>
      <div class="admin-toolbar">
        <input class="input" id="users-search" type="search" placeholder="Поиск по ФИО или логину" value="${escapeHtml(
          adminState.filters.search,
        )}" />
        <select class="select" id="users-role-filter">
          <option value="">Все роли</option>
          ${["student", "teacher", "admin", "tech"]
            .map(
              (role) =>
                `<option value="${role}" ${
                  adminState.filters.role === role ? "selected" : ""
                }>${roleLabel(role)}</option>`,
            )
            .join("")}
        </select>
        <select class="select" id="users-group-filter">
          <option value="">Все группы</option>
          ${groups
            .map(
              (group) =>
                `<option value="${group.id}" ${
                  String(adminState.filters.groupId) === String(group.id)
                    ? "selected"
                    : ""
                }>${escapeHtml(group.name)}</option>`,
            )
            .join("")}
        </select>
      </div>
      <div id="users-table">${usersTableHtml()}</div>
    </section>

    <div class="grid grid-2 mt-16">
      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("book")} Группы</div>
            <div class="card-subtitle">${groups.length} групп в системе</div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr><th>Группа</th><th>Курс</th><th>Поток</th><th>Студенты</th><th>Пары</th></tr>
            </thead>
            <tbody>
              ${groups
                .map(
                  (group) => `
                  <tr>
                    <td>
                      <div style="font-weight:700">${escapeHtml(group.name)}</div>
                      <div class="tiny" style="margin-top:2px">
                        ${
                          group.starosta
                            ? `<span class="muted">Староста: ${escapeHtml(
                                group.starosta.full_name,
                              )}</span>`
                            : '<span class="badge badge-red">староста не назначен</span>'
                        }
                      </div>
                    </td>
                    <td>${group.course}</td>
                    <td>${escapeHtml(group.stream || "—")}</td>
                    <td>${group.students}</td>
                    <td>${group.lessons}</td>
                  </tr>
                `,
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </section>

      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">${icon("clock")} История импортов</div>
            <div class="card-subtitle">Последние загрузки</div>
          </div>
        </div>
        ${
          imports.length
            ? `<div class="import-history">${imports
                .slice(0, 8)
                .map(
                  (item) => `
                  <div class="import-row">
                    <div class="import-file">${icon("file")}<span>${escapeHtml(
                      item.filename,
                    )}</span></div>
                    <div class="row">
                      <span class="badge badge-${
                        item.status === "ok" ? "green" : "amber"
                      }">${item.status === "ok" ? "ok" : "с замечаниями"}</span>
                      <span class="import-meta">${escapeHtml(
                        formatDateTime(item.created_at),
                      )}</span>
                    </div>
                  </div>
                `,
                )
                .join("")}</div>`
            : emptyState("upload", "Импортов не было", "Загрузите первый файл расписания.")
        }
      </section>
    </div>
  `;

  bindUserTable(container);

  container.querySelector("#add-user-btn")?.addEventListener("click", () => {
    openCreateUserModal(container);
  });

  container.querySelector("#flash-close")?.addEventListener("click", () => {
    adminState.flash = null;
    renderAdminPage(container);
  });

  container.querySelector("#users-search")?.addEventListener("input", (event) => {
    adminState.filters.search = event.target.value;
    const table = container.querySelector("#users-table");
    table.innerHTML = usersTableHtml();
    bindUserTable(table);
  });
  container.querySelector("#users-role-filter")?.addEventListener("change", (event) => {
    adminState.filters.role = event.target.value;
    const table = container.querySelector("#users-table");
    table.innerHTML = usersTableHtml();
    bindUserTable(table);
  });
  container.querySelector("#users-group-filter")?.addEventListener("change", (event) => {
    adminState.filters.groupId = event.target.value;
    const table = container.querySelector("#users-table");
    table.innerHTML = usersTableHtml();
    bindUserTable(table);
  });

  container.querySelector("#schedule-import-btn")?.addEventListener("click", async (event) => {
    const fileInput = container.querySelector("#schedule-file");
    const file = fileInput?.files?.[0];
    if (!file) {
      toast("Выберите файл расписания", "warning");
      return;
    }
    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Импортируем…';
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append(
        "year",
        container.querySelector("#schedule-year")?.value || currentYear,
      );
      const response = await upload("/admin/import/schedule", formData);
      adminState.flash = {
        type: "ok",
        html: scheduleResultHtml(response.result || {}),
      };
      await reload(container);
      toast("Расписание импортировано", "success");
    } catch (error) {
      toast(error.message || "Ошибка импорта", "error");
      button.disabled = false;
      button.innerHTML = `${icon("upload")} Импортировать`;
    }
  });

  container.querySelector("#students-import-btn")?.addEventListener("click", async (event) => {
    const fileInput = container.querySelector("#students-file");
    const file = fileInput?.files?.[0];
    if (!file) {
      toast("Выберите файл со студентами", "warning");
      return;
    }
    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Импортируем…';
    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await upload("/admin/import/students", formData);
      adminState.flash = {
        type: "ok",
        html: studentsResultHtml(response.result || {}),
      };
      await reload(container);
      toast("Студенты импортированы", "success");
    } catch (error) {
      toast(error.message || "Ошибка импорта", "error");
      button.disabled = false;
      button.innerHTML = `${icon("upload")} Импортировать`;
    }
  });

  container.querySelector("#demo-schedule-import")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Импортируем…';
    try {
      const response = await post("/admin/import/demo/schedule", {});
      adminState.flash = {
        type: "ok",
        html: scheduleResultHtml(response.result || {}),
      };
      await reload(container);
      toast("Демо-расписание импортировано", "success");
    } catch (error) {
      toast(error.message || "Ошибка импорта", "error");
      button.disabled = false;
      button.innerHTML = `${icon("sparkles")} Демо из PDF`;
    }
  });

  container.querySelector("#demo-students-import")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Импортируем…';
    try {
      const response = await post("/admin/import/demo/students", {});
      adminState.flash = {
        type: "ok",
        html: studentsResultHtml(response.result || {}),
      };
      await reload(container);
      toast("Демо-студенты импортированы", "success");
    } catch (error) {
      toast(error.message || "Ошибка импорта", "error");
      button.disabled = false;
      button.innerHTML = `${icon("sparkles")} Демо-CSV`;
    }
  });

  container.querySelector("#recalc-achievements")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    try {
      const result = await post("/admin/recalculate", {});
      toast(
        `Достижения пересчитаны. Добавлено: ${result.achievements_added}`,
        "success",
      );
    } catch (error) {
      toast(error.message || "Не удалось пересчитать", "error");
    } finally {
      button.disabled = false;
    }
  });
}

export async function renderAdmin(container) {
  container.innerHTML = `
    <div class="skeleton" style="height:30px;width:220px"></div>
    <div class="skeleton mt-12" style="height:16px;width:420px"></div>
    <div class="skeleton mt-16" style="height:300px;border-radius:16px"></div>
  `;
  try {
    await reload(container);
  } catch (error) {
    container.innerHTML = `<div class="card">${emptyState(
      "alert",
      "Не удалось загрузить админку",
      escapeHtml(error.message || "Ошибка"),
    )}</div>`;
  }
}
