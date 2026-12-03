import { api } from "../api.js?v=11";
import { state } from "../state.js?v=11";
import { icon } from "../ui.js?v=11";
import { escapeHtml } from "../utils.js?v=11";

const FALLBACK_ACCOUNTS = [
  { login: "student", password: "student123", role: "Студент", note: "Иванов Иван, подгруппа А" },
  { login: "starosta", password: "starosta123", role: "Староста", note: "Петрова Анна" },
  { login: "teacher", password: "teacher123", role: "Преподаватель", note: "ведёт пары" },
];

export function renderLogin(container, onLogin) {
  const accounts = state.publicInfo?.demo_accounts?.length
    ? state.publicInfo.demo_accounts
    : FALLBACK_ACCOUNTS;

  container.innerHTML = `
    <div class="login-page">
      <section class="login-hero">
        <div class="login-brand">
          <span class="brand-mark">${icon("cap")}</span>
          <span>
            <div class="login-brand-name">ЭСУП</div>
            <div class="login-brand-sub">электронная система учёта посещаемости</div>
          </span>
        </div>

        <div class="login-headline">
          <div class="login-kicker">${icon("sparkles")} MVP цифровой среды вуза</div>
          <h1>Посещаемость,<br />которая <span>мотивирует</span></h1>
          <p>
            Расписание, отметка пар, лидерборд и отчёты — в одном месте.
            Студенты видят прогресс, преподаватели тратят меньше времени на журнал.
          </p>
          <div class="login-features">
            <div class="login-feature">${icon("calendar")} Расписание на день и неделю</div>
            <div class="login-feature">${icon("check")} Отметка посещаемости</div>
            <div class="login-feature">${icon("trophy")} Рейтинг и достижения</div>
            <div class="login-feature">${icon("chart")} Excel-отчёты</div>
          </div>
        </div>

        <div class="login-footer">
          Прототип для лабораторной работы · данные демонстрационные
        </div>
      </section>

      <section class="login-side">
        <div class="login-card">
          <h2>Вход в ЭСУП</h2>
          <p class="login-sub">
            Войдите под одной из ролей, чтобы посмотреть сценарии студента,
            старосты, преподавателя и администрации.
          </p>

          <form class="login-form" id="login-form" novalidate>
            <div class="field">
              <label class="field-label" for="login">Логин</label>
              <input class="input" id="login" name="login" autocomplete="username" placeholder="например, student" required />
            </div>
            <div class="field">
              <label class="field-label" for="password">Пароль</label>
              <input class="input" id="password" name="password" type="password" autocomplete="current-password" placeholder="••••••••" required />
            </div>
            <div class="login-error" id="login-error"></div>
            <button class="btn btn-primary w-full" id="login-submit" type="submit">
              Войти ${icon("arrowRight")}
            </button>
          </form>

          <div class="demo-block">
            <div class="demo-title">
              <span>Демо-аккаунты</span>
              <span class="demo-badge">быстрый вход</span>
            </div>
            <div class="demo-grid">
              ${accounts
                .map(
                  (account) => `
                <button class="demo-account" type="button"
                  data-login="${escapeHtml(account.login)}"
                  data-password="${escapeHtml(account.password)}">
                  <strong>${escapeHtml(account.login)}</strong>
                  <span>${escapeHtml(account.role)}${account.note ? ` · ${escapeHtml(account.note)}` : ""}</span>
                </button>
              `,
                )
                .join("")}
            </div>
          </div>
          <div class="login-note">
            Для быстрого входа доступны student, starosta и teacher.
            Администрация и техроль входят вручную — учётные данные указаны
            в README и документации. В реальной системе используется
            интеграция с вузом.
          </div>
        </div>
      </section>
    </div>
  `;

  const form = container.querySelector("#login-form");
  const loginInput = container.querySelector("#login");
  const passwordInput = container.querySelector("#password");
  const errorBox = container.querySelector("#login-error");
  const submitButton = container.querySelector("#login-submit");

  const showError = (message) => {
    errorBox.textContent = message;
    errorBox.classList.add("visible");
  };

  const setLoading = (loading) => {
    submitButton.disabled = loading;
    submitButton.innerHTML = loading
      ? '<span class="spinner"></span> Входим…'
      : `Войти ${icon("arrowRight")}`;
  };

  const submit = async () => {
    errorBox.classList.remove("visible");
    const login = loginInput.value.trim();
    const password = passwordInput.value;
    if (!login || !password) {
      showError("Введите логин и пароль");
      return;
    }
    setLoading(true);
    try {
      const user = await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({ login, password }),
        redirectOn401: false,
      });
      onLogin(user);
    } catch (error) {
      showError(error.message || "Не удалось войти");
      setLoading(false);
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submit();
  });

  container.querySelectorAll(".demo-account").forEach((button) => {
    button.addEventListener("click", () => {
      loginInput.value = button.dataset.login;
      passwordInput.value = button.dataset.password;
      submit();
    });
  });

  loginInput.focus();
}
