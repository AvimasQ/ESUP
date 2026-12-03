import { api } from "./api.js?v=11";
import { initRouter } from "./router.js?v=11";
import { setMeta, setPublicInfo, setUser, state } from "./state.js?v=11";
import { appShell, attachShellEvents, emptyState } from "./ui.js?v=11";
import { renderLogin } from "./pages/login.js?v=11";
import { renderDashboard } from "./pages/dashboard.js?v=11";
import { renderSchedule } from "./pages/schedule.js?v=11";
import { renderLesson } from "./pages/lesson.js?v=11";
import { renderRating } from "./pages/rating.js?v=11";
import { renderReports } from "./pages/reports.js?v=11";
import { renderAdmin } from "./pages/admin.js?v=11";
import { renderProfile } from "./pages/profile.js?v=11";

const routes = {
  dashboard: { render: renderDashboard },
  schedule: { render: renderSchedule },
  lesson: { render: renderLesson },
  rating: { render: renderRating },
  reports: {
    render: renderReports,
    roles: ["teacher", "admin", "tech"],
  },
  admin: { render: renderAdmin, roles: ["admin", "tech"] },
  profile: { render: renderProfile },
  notFound: {
    render: (container) => {
      container.innerHTML = `<div class="card">${emptyState(
        "search",
        "Страница не найдена",
        "Такого раздела в прототипе пока нет.",
        '<a class="btn btn-soft btn-sm" href="#/dashboard">На дашборд</a>',
      )}</div>`;
    },
  },
};

async function loadPublicInfo() {
  try {
    const response = await fetch("/api/public/info");
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

async function loadMeta() {
  try {
    const meta = await api("/meta");
    setMeta(meta);
  } catch (error) {
    console.warn("Не удалось загрузить справочники", error);
  }
}

function renderAuthenticated() {
  const app = document.getElementById("app");
  app.innerHTML = appShell(state.user);
  attachShellEvents();
  if (!window.location.hash || window.location.hash === "#/login") {
    window.location.hash = "#/dashboard";
  }
  initRouter(routes, document.getElementById("view"));
}

function renderLoginPage() {
  const app = document.getElementById("app");
  app.innerHTML = "";
  renderLogin(app, async (user) => {
    setUser(user);
    await loadMeta();
    renderAuthenticated();
  });
}

async function boot() {
  setPublicInfo(await loadPublicInfo());
  let user = null;
  try {
    user = await api("/auth/me", { redirectOn401: false });
  } catch {
    user = null;
  }
  if (user) {
    setUser(user);
    await loadMeta();
    renderAuthenticated();
  } else {
    setUser(null);
    renderLoginPage();
  }
}

boot();
