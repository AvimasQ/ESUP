export const WEEKDAYS_FULL = [
  "Понедельник",
  "Вторник",
  "Среда",
  "Четверг",
  "Пятница",
  "Суббота",
  "Воскресенье",
];

export const WEEKDAYS_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];

export const MONTHS = [
  "января",
  "февраля",
  "марта",
  "апреля",
  "мая",
  "июня",
  "июля",
  "августа",
  "сентября",
  "октября",
  "ноября",
  "декабря",
];

export const MONTHS_NOMINATIVE = [
  "Январь",
  "Февраль",
  "Март",
  "Апрель",
  "Май",
  "Июнь",
  "Июль",
  "Август",
  "Сентябрь",
  "Октябрь",
  "Ноябрь",
  "Декабрь",
];

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function todayISO() {
  return formatDateISO(new Date());
}

export function formatDateISO(value) {
  const date = value instanceof Date ? value : new Date(value);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function parseISODate(iso) {
  if (!iso) return new Date();
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return new Date(year, month - 1, day);
}

export function addDays(iso, days) {
  const date = parseISODate(iso);
  date.setDate(date.getDate() + days);
  return formatDateISO(date);
}

export function startOfWeek(iso) {
  const date = parseISODate(iso || todayISO());
  const offset = (date.getDay() + 6) % 7;
  date.setDate(date.getDate() - offset);
  return formatDateISO(date);
}

export function endOfWeek(iso) {
  return addDays(startOfWeek(iso), 6);
}

export function weekdayShort(iso) {
  return WEEKDAYS_SHORT[(parseISODate(iso).getDay() + 6) % 7];
}

export function weekdayFull(iso) {
  return WEEKDAYS_FULL[(parseISODate(iso).getDay() + 6) % 7];
}

export function formatDateRu(iso, options = {}) {
  const date = iso instanceof Date ? iso : parseISODate(iso);
  const day = date.getDate();
  const month = MONTHS[date.getMonth()];
  const year = date.getFullYear();
  if (options.withYear) return `${day} ${month} ${year}`;
  return `${day} ${month}`;
}

export function formatLongDate(iso) {
  const date = parseISODate(iso);
  return `${date.getDate()} ${MONTHS[date.getMonth()]}, ${weekdayFull(iso).toLowerCase()}`;
}

export function formatWeekRange(startIso, endIso) {
  const start = parseISODate(startIso);
  const end = parseISODate(endIso);
  if (start.getMonth() === end.getMonth()) {
    return `${start.getDate()}–${end.getDate()} ${MONTHS[start.getMonth()]}`;
  }
  return `${start.getDate()} ${MONTHS[start.getMonth()]} – ${end.getDate()} ${
    MONTHS[end.getMonth()]
  }`;
}

export function formatDateTime(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  const day = String(date.getDate()).padStart(2, "0");
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${day}.${month}.${date.getFullYear()} ${hours}:${minutes}`;
}

export function formatTime(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  return `${String(date.getHours()).padStart(2, "0")}:${String(
    date.getMinutes(),
  ).padStart(2, "0")}`;
}

export function plural(value, forms) {
  const number = Math.abs(Number(value)) % 100;
  const last = number % 10;
  if (number > 10 && number < 20) return forms[2];
  if (last > 1 && last < 5) return forms[1];
  if (last === 1) return forms[0];
  return forms[2];
}

export function initials(fullName) {
  const parts = String(fullName || "").trim().split(/\s+/);
  if (!parts[0]) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + (parts[1]?.[0] || "")).toUpperCase();
}

export const STATUS_META = {
  present: { label: "Был", short: "Б", className: "green", emoji: "✓" },
  late: { label: "Опоздал", short: "О", className: "amber", emoji: "◷" },
  absent: { label: "Не был", short: "Н", className: "red", emoji: "✕" },
  excused: { label: "Уваж.", short: "У", className: "blue", emoji: "□" },
};

export function statusMeta(status) {
  return (
    STATUS_META[status] || {
      label: "Не отмечено",
      short: "—",
      className: "gray",
      emoji: "·",
    }
  );
}

export function statusBadge(status) {
  const meta = statusMeta(status);
  return `<span class="badge badge-${meta.className}">${meta.emoji} ${meta.label}</span>`;
}

export function roleLabel(role) {
  return (
    {
      student: "Студент",
      teacher: "Преподаватель",
      admin: "Администрация",
      tech: "Техническая роль",
    }[role] || role || "—"
  );
}

export function percentageClass(value) {
  if (value >= 90) return "high";
  if (value >= 75) return "mid";
  return "low";
}

export function avatarClass(id) {
  const classes = ["", "green", "violet", "amber", "avatar-pink"];
  return classes[Number(id || 0) % classes.length];
}

export function queryString(params) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== "") {
      search.set(key, value);
    }
  });
  const result = search.toString();
  return result ? `?${result}` : "";
}

export function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export function debounce(fn, delay = 250) {
  let timer = null;
  return (...args) => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => fn(...args), delay);
  };
}

/**
 * Навигация по хэшу.
 *
 * В некоторых встроенных браузерах программное изменение location.hash
 * не вызывает hashchange, поэтому дополнительно отправляем своё событие.
 * Роутер защищён от повторной обработки одного и того же хэша.
 */
export function goTo(hash, options = {}) {
  const target = hash.startsWith("#") ? hash : `#${hash}`;
  if (window.location.hash !== target) {
    window.location.hash = target;
  }
  window.dispatchEvent(
    new CustomEvent("app:navigate", {
      detail: { hash: target, force: options.force === true },
    }),
  );
}

export function todayLabel() {
  const now = new Date();
  return `${now.getDate()} ${MONTHS[now.getMonth()]}, ${WEEKDAYS_FULL[
    (now.getDay() + 6) % 7
  ].toLowerCase()}`;
}

export function greeting() {
  const hour = new Date().getHours();
  if (hour < 6) return "Доброй ночи";
  if (hour < 12) return "Доброе утро";
  if (hour < 18) return "Добрый день";
  return "Добрый вечер";
}

export function shortName(fullName) {
  const parts = String(fullName || "").trim().split(/\s+/);
  if (parts.length < 2) return fullName;
  if (parts[1].includes(".")) return fullName;
  // «Администрация вуза», «Техническая поддержка» — не сокращаем.
  if (parts[1][0] === parts[1][0].toLowerCase()) return fullName;
  return `${parts[0]} ${parts[1]?.[0] || ""}.${parts[2]?.[0] || ""}`.trim();
}
