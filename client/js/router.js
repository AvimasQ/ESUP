import { state } from "./state.js?v=11";
import { emptyState, pageHeader, setActiveNav } from "./ui.js?v=11";
import { escapeHtml, goTo } from "./utils.js?v=11";

let routes = {};
let view = null;
let started = false;
let lastHandledHash = null;

export function initRouter(routeMap, viewElement) {
  routes = routeMap;
  view = viewElement;
  if (!started) {
    window.addEventListener("hashchange", handleRoute);
    window.addEventListener("app:navigate", handleRoute);
    document.addEventListener("click", handleAnchorClick);
    started = true;
  }
  handleRoute();
}

function handleAnchorClick(event) {
  if (event.defaultPrevented || event.button !== 0) return;
  const link = event.target.closest?.('a[href^="#/"]');
  if (!link) return;
  if (link.target || link.hasAttribute("download")) return;
  event.preventDefault();
  goTo(link.getAttribute("href"));
}

export function navigate(hash) {
  goTo(hash);
}

export function currentRoute() {
  const raw = window.location.hash.replace(/^#\/?/, "") || "dashboard";
  const parts = raw.split("/").filter(Boolean);
  return { name: parts[0] || "dashboard", params: parts.slice(1) };
}

async function handleRoute(event) {
  if (!view) return;
  const currentHash = window.location.hash || "#/dashboard";
  const force = event?.detail?.force === true;
  if (!force && currentHash === lastHandledHash) return;
  lastHandledHash = currentHash;
  const { name, params } = currentRoute();

  if (name === "login") {
    if (state.user) {
      goTo("#/dashboard");
      return;
    }
    return;
  }

  if (!state.user) {
    goTo("#/login");
    return;
  }

  const route = routes[name] || routes.notFound;
  if (!route) return;

  if (route.roles && !route.roles.includes(state.user.role)) {
    setActiveNav(name);
    view.innerHTML = `<div class="card">${emptyState(
      "lock",
      "Нет доступа",
      "У вашей роли нет прав на этот раздел.",
      '<a class="btn btn-soft btn-sm" href="#/dashboard">На дашборд</a>',
    )}</div>`;
    return;
  }

  setActiveNav(name);
  view.innerHTML = "";
  try {
    await route.render(view, params);
  } catch (error) {
    console.error(error);
    lastHandledHash = null;
    view.innerHTML = `<div class="card">${pageHeader({
      title: "Не удалось загрузить страницу",
      subtitle: escapeHtml(error.message || "Неизвестная ошибка"),
    })}${emptyState(
      "alert",
      "Что-то пошло не так",
      "Попробуйте обновить страницу или вернуться на дашборд.",
      '<a class="btn btn-soft btn-sm" href="#/dashboard">На дашборд</a>',
    )}</div>`;
  }
}
