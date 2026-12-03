import { api } from "./api.js?v=11";
import { state } from "./state.js?v=11";
import {
  avatarClass,
  escapeHtml,
  formatDateRu,
  formatLongDate,
  goTo,
  initials,
  roleLabel,
  shortName,
  statusMeta,
  todayLabel,
  weekdayShort,
} from "./utils.js?v=11";

const ICON_PATHS = {
  dashboard:
    '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  calendar:
    '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18"/>',
  trophy:
    '<path d="M8 21h8M12 17v4"/><path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M7 6H4a2 2 0 0 0 2 4h1M17 6h3a2 2 0 0 1-2 4h-1"/>',
  chart: '<path d="M3 3v18h18"/><path d="M7 15l4-5 3 3 5-7"/>',
  users:
    '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  user:
    '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  settings:
    '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
  logout:
    '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5M21 12H9"/>',
  chevronLeft: '<path d="M15 18l-6-6 6-6"/>',
  chevronRight: '<path d="M9 18l6-6-6-6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  pin:
    '<path d="M21 10c0 7-9 11-9 11S3 17 3 10a9 9 0 1 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
  book:
    '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
  sparkles:
    '<path d="M12 3l1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  x: '<path d="M18 6L6 18M6 6l12 12"/>',
  download:
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5M12 15V3"/>',
  upload:
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5M12 3v12"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="M21 21l-4.35-4.35"/>',
  alert:
    '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/>',
  info:
    '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  arrowRight: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  flame:
    '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3 2.5.5 5 2.5 5 6a5 5 0 0 1-10 0c0-1.5.5-2.5 1.5-3.5.5 1.5 1 2 2 3z"/>',
  star:
    '<path d="M12 2l3.09 6.26L22 9.27l-5 4.87L18.18 21 12 17.77 5.82 21 7 14.14 2 9.27l6.91-1.01z"/>',
  file:
    '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"/>',
  refresh:
    '<path d="M23 4v6h-6M1 20v-6h6"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>',
  edit:
    '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4z"/>',
  trash:
    '<path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  percent:
    '<line x1="19" y1="5" x2="5" y2="19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
  award:
    '<circle cx="12" cy="8" r="6"/><path d="M8.21 13.89L7 23l5-3 5 3-1.21-9.11"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  filter: '<path d="M22 3H2l8 9.46V19l4 2v-8.54z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  lock:
    '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  cap:
    '<path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>',
  coffee:
    '<path d="M18 8h1a4 4 0 0 1 0 8h-1"/><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4z"/><path d="M6 1v3M10 1v3M14 1v3"/>',
};

export function icon(name, className = "") {
  const path = ICON_PATHS[name] || ICON_PATHS.info;
  return `<svg class="${className}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
}

function navLink(route, label, iconName, badge = "") {
  return `<a class="nav-link" href="#/${route}" data-route="${route}">${icon(
    iconName,
  )}<span>${label}</span>${badge ? `<span class="nav-badge">${badge}</span>` : ""}</a>`;
}

function bottomLink(route, label, iconName) {
  return `<a class="bottom-link" href="#/${route}" data-route="${route}">${icon(
    iconName,
  )}<span>${label}</span></a>`;
}

export function appShell(user) {
  const isStaff = user.permissions?.can_view_reports;
  const isAdmin = user.permissions?.can_view_admin;
  const nav = [
    navLink("dashboard", "Дашборд", "dashboard"),
    navLink("schedule", "Расписание", "calendar"),
    navLink("rating", "Рейтинг", "trophy"),
  ];
  if (isStaff) nav.push(navLink("reports", "Отчёты", "chart"));
  if (isAdmin) nav.push(navLink("admin", "Админка", "shield"));

  const bottom = [
    bottomLink("dashboard", "Главная", "dashboard"),
    bottomLink("schedule", "Пары", "calendar"),
    bottomLink("rating", "Рейтинг", "trophy"),
  ];
  if (isAdmin) bottom.push(bottomLink("admin", "Админ", "shield"));
  else if (isStaff) bottom.push(bottomLink("reports", "Отчёты", "chart"));
  bottom.push(bottomLink("profile", "Профиль", "user"));

  return `
    <div class="app-shell">
      <aside class="sidebar">
        <a class="brand" href="#/dashboard">
          <span class="brand-mark">${icon("cap")}</span>
          <span class="brand-text">
            <span class="brand-name">ЭСУП</span>
            <span class="brand-sub">электронная система учёта</span>
          </span>
        </a>
        <nav class="nav">
          <div class="nav-section">Основное</div>
          ${nav.slice(0, 3).join("")}
          ${
            nav.length > 3
              ? `<div class="nav-section">Управление</div>${nav.slice(3).join("")}`
              : ""
          }
        </nav>
        <div class="sidebar-footer">
          <a class="sidebar-user" href="#/profile">
            ${avatar(user)}
            <div class="sidebar-user-info">
              <div class="sidebar-user-name">${escapeHtml(user.full_name)}</div>
              <div class="sidebar-user-role">${escapeHtml(
                user.role_label || roleLabel(user.role),
              )}${user.is_starosta ? " · староста" : ""}</div>
            </div>
          </a>
          <button class="logout-btn" id="logout-btn" type="button">
            ${icon("logout")} Выйти
          </button>
        </div>
      </aside>
      <div class="main">
        <header class="topbar">
          <div class="topbar-left">
            <span class="mobile-brand">ЭСУП</span>
          </div>
          <div class="topbar-right">
            <span class="topbar-date">${icon("calendar")} ${todayLabel()}</span>
            <a class="user-chip" href="#/profile">
              ${avatar(user, "avatar-sm")}
              <span class="user-chip-info">
                <span class="user-chip-name">${escapeHtml(user.full_name)}</span>
                <span class="user-chip-role">${escapeHtml(
                  user.role_label || roleLabel(user.role),
                )}</span>
              </span>
            </a>
          </div>
        </header>
        <main id="view" class="view"></main>
      </div>
      <nav class="bottom-nav">${bottom.join("")}</nav>
    </div>
  `;
}

export function attachShellEvents() {
  const logout = document.querySelector("#logout-btn");
  if (logout) {
    logout.addEventListener("click", async () => {
      try {
        await api("/auth/logout", { method: "POST" });
      } catch {
        /* ignore */
      }
      window.location.hash = "#/login";
      window.location.reload();
    });
  }
}

export function setActiveNav(route) {
  const target = route === "lesson" ? "schedule" : route;
  document.querySelectorAll("[data-route]").forEach((link) => {
    link.classList.toggle("active", link.dataset.route === target);
  });
}

export function avatar(user, size = "", extraClass = "") {
  const style = user?.display_color
    ? `style="color:${escapeHtml(user.display_color)};background:${escapeHtml(
        user.display_color,
      )}1f"`
    : "";
  return `<span class="avatar ${size} ${avatarClass(
    user?.id,
  )} ${extraClass}" ${style}>${escapeHtml(
    initials(user?.full_name || ""),
  )}</span>`;
}

export function userName(user, withEmoji = true) {
  const emoji =
    withEmoji && user?.display_emoji
      ? `<span class="user-emoji" title="Стикер">${escapeHtml(
          user.display_emoji,
        )}</span> `
      : "";
  return `${emoji}${escapeHtml(user?.full_name || "—")}`;
}

export function pageHeader({ eyebrow = "", title, subtitle = "", actions = "" }) {
  return `
    <div class="page-head">
      <div class="page-head-main">
        ${eyebrow ? `<div class="eyebrow">${eyebrow}</div>` : ""}
        <h1 class="page-title">${escapeHtml(title)}</h1>
        ${subtitle ? `<p class="page-subtitle">${subtitle}</p>` : ""}
      </div>
      ${actions ? `<div class="page-actions">${actions}</div>` : ""}
    </div>
  `;
}

export function statCard({ label, value, note = "", icon: iconName = "chart", tone = "" }) {
  return `
    <div class="stat-card">
      <div class="stat-top">
        <span class="stat-label">${escapeHtml(label)}</span>
        <span class="stat-icon ${tone}">${icon(iconName)}</span>
      </div>
      <div class="stat-value">${value}</div>
      ${note ? `<div class="stat-note">${note}</div>` : ""}
    </div>
  `;
}

export function statusBadge(status) {
  const meta = statusMeta(status);
  return `<span class="badge badge-${meta.className}">${meta.emoji} ${meta.label}</span>`;
}

export function lessonCard(lesson, options = {}) {
  const summary = lesson.attendance_summary;
  const role = state.user?.role;
  const isTeacher = role === "teacher" || role === "admin" || role === "tech";
  const showGroup = options.showGroup ?? isTeacher;
  const subgroup = lesson.subgroup
    ? `<span class="chip">${icon("users")} Подгруппа ${escapeHtml(
        lesson.subgroup,
      )}</span>`
    : "";
  const type = lesson.lesson_type
    ? `<span class="chip">${icon("book")} ${escapeHtml(lesson.lesson_type)}</span>`
    : "";
  const room = lesson.room
    ? `<span class="chip">${icon("pin")} ${escapeHtml(lesson.room)}</span>`
    : "";
  const teacher = lesson.teacher_name
    ? `<span class="chip teacher-link" data-teacher-id="${lesson.teacher_id}" data-lesson-date="${lesson.date}">${icon(
        "user",
      )} ${escapeHtml(lesson.teacher_name)}</span>`
    : "";
  const group =
    showGroup && lesson.group_name
      ? `<span class="chip">${icon("users")} ${escapeHtml(lesson.group_name)}</span>`
      : "";
  const comment = lesson.comment
    ? `<div class="lesson-comment">${icon("info")}<span>${escapeHtml(
        lesson.comment,
      )}</span></div>`
    : "";
  let statusHtml = "";
  if (role === "student") {
    if (lesson.my_status) {
      statusHtml = statusBadge(lesson.my_status);
    } else if (new Date(lesson.lesson_start) < new Date()) {
      statusHtml = `<span class="badge badge-gray">Не отмечено</span>`;
    }
  }
  let summaryHtml = "";
  if (summary) {
    const total = summary.total || 0;
    const attended = summary.attended || 0;
    const progress = total ? Math.round((attended / total) * 100) : 0;
    summaryHtml = `
      <div class="attendance-mini" title="Посещаемость пары">
        <span class="attendance-dot present"></span>
        <span class="attendance-mini-text">${attended}/${total} · ${progress}%</span>
      </div>
    `;
  }
  const action =
    lesson.can_edit && role !== "student"
      ? `<button class="btn btn-sm btn-primary lesson-action" type="button">${icon(
          "edit",
        )} Отметить</button>`
      : lesson.can_edit && role === "student"
        ? `<button class="btn btn-sm btn-primary lesson-action" type="button">${icon(
            "edit",
          )} Заполнить</button>`
        : "";

  return `
    <article class="lesson-card" data-lesson-id="${lesson.id}">
      <div class="lesson-time">
        <span class="lesson-pair">${lesson.pair_number} пара</span>
        <span class="lesson-start">${escapeHtml(lesson.start_time)}</span>
        <span class="lesson-end">${escapeHtml(lesson.end_time)}</span>
      </div>
      <div class="lesson-body">
        <div class="lesson-top">
          <div>
            <div class="lesson-title">${escapeHtml(lesson.discipline)}</div>
            <div class="lesson-type">${escapeHtml(
              lesson.lesson_type || "Занятие",
            )}${lesson.subgroup ? ` · подгруппа ${escapeHtml(lesson.subgroup)}` : ""}</div>
          </div>
          ${statusHtml}
        </div>
        <div class="lesson-meta">
          ${teacher}${room}${group}${type}${subgroup}
        </div>
        ${comment}
        <div class="lesson-footer">
          <div class="row">
            ${summaryHtml}
            ${
              lesson.responsible
                ? `<span class="badge badge-blue">${icon(
                    "user",
                  )} Дежурный: ${escapeHtml(
                    lesson.responsible.full_name,
                  )}</span>`
                : ""
            }
          </div>
          ${action}
        </div>
      </div>
    </article>
  `;
}

export function bindLessonCards(container) {
  container.querySelectorAll(".lesson-card[data-lesson-id]").forEach((card) => {
    card.addEventListener("click", () => {
      goTo(`#/lesson/${card.dataset.lessonId}`);
    });
  });
  container.querySelectorAll(".teacher-link[data-teacher-id]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.stopPropagation();
      sessionStorage.setItem("schedule_teacher", link.dataset.teacherId);
      goTo(`#/schedule/${link.dataset.lessonDate || ""}`, { force: true });
    });
  });
  container.querySelectorAll(".lesson-action").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      const card = button.closest(".lesson-card");
      if (card) goTo(`#/lesson/${card.dataset.lessonId}`);
    });
  });
}

export function emptyState(iconName, title, text, action = "") {
  return `
    <div class="empty-state">
      <div class="empty-icon">${icon(iconName)}</div>
      <div class="empty-title">${escapeHtml(title)}</div>
      <div class="empty-text">${escapeHtml(text)}</div>
      ${action ? `<div class="mt-12">${action}</div>` : ""}
    </div>
  `;
}

export function toast(message, type = "info", title = "") {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const icons = {
    success: "check",
    error: "alert",
    warning: "alert",
    info: "info",
  };
  const element = document.createElement("div");
  element.className = `toast ${type}`;
  element.innerHTML = `${icon(icons[type] || "info")}<div>${
    title ? `<strong>${escapeHtml(title)}</strong><br />` : ""
  }${escapeHtml(message)}</div>`;
  root.appendChild(element);
  window.setTimeout(() => {
    element.style.opacity = "0";
    element.style.transform = "translateX(12px)";
    window.setTimeout(() => element.remove(), 200);
  }, 3800);
}

export function openModal({ title, subtitle = "", body = "", footer = "", wide = false }) {
  const root = document.getElementById("modal-root");
  const backdrop = document.createElement("div");
  backdrop.className = "modal-backdrop";
  backdrop.innerHTML = `
    <div class="modal ${wide ? "modal-wide" : ""}" role="dialog" aria-modal="true">
      <div class="modal-head">
        <div>
          <div class="modal-title">${escapeHtml(title)}</div>
          ${subtitle ? `<div class="modal-subtitle">${escapeHtml(subtitle)}</div>` : ""}
        </div>
        <button class="modal-close" type="button" aria-label="Закрыть">${icon(
          "x",
        )}</button>
      </div>
      <div class="modal-body">${body}</div>
      ${footer ? `<div class="modal-footer">${footer}</div>` : ""}
    </div>
  `;
  root.appendChild(backdrop);
  document.body.style.overflow = "hidden";
  const close = () => {
    backdrop.remove();
    if (!root.children.length) document.body.style.overflow = "";
  };
  backdrop.querySelector(".modal-close").addEventListener("click", close);
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) close();
  });
  return { close, element: backdrop };
}

export function closeModal() {
  const root = document.getElementById("modal-root");
  root.innerHTML = "";
  document.body.style.overflow = "";
}

export function skeletonPage() {
  return `
    <div class="stack">
      <div class="skeleton" style="height: 30px; width: 260px"></div>
      <div class="skeleton" style="height: 16px; width: 420px"></div>
      <div class="grid grid-4 mt-16">
        <div class="skeleton skeleton-block"></div>
        <div class="skeleton skeleton-block"></div>
        <div class="skeleton skeleton-block"></div>
        <div class="skeleton skeleton-block"></div>
      </div>
      <div class="skeleton" style="height: 320px; border-radius: 16px"></div>
    </div>
  `;
}

export function shortUser(user) {
  return shortName(user?.full_name || "");
}

export function dateCaption(iso) {
  return `${formatDateRu(iso)}, ${weekdayShort(iso)}`;
}

export function longDateCaption(iso) {
  return formatLongDate(iso);
}

export function infoRow(label, value) {
  return `<div class="row-between"><span class="muted small">${escapeHtml(
    label,
  )}</span><span class="small" style="font-weight:650">${value}</span></div>`;
}
