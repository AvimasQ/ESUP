import { api } from "../api.js?v=11";
import { state } from "../state.js?v=11";
import {
  avatar,
  emptyState,
  icon,
  pageHeader,
} from "../ui.js?v=11";
import {
  escapeHtml,
  percentageClass,
  plural,
  shortName,
} from "../utils.js?v=11";

const ratingState = {
  scope: "group",
  scopeId: null,
  period: "all",
  disciplineId: null,
};

function meta() {
  return (
    state.meta || {
      groups: [],
      teachers: [],
      disciplines: [],
      streams: [],
      courses: [],
    }
  );
}

function ensureScopeDefaults() {
  const data = meta();
  if (ratingState.scope === "group" && !ratingState.scopeId) {
    ratingState.scopeId =
      state.user.group_id || data.groups?.[0]?.id || null;
  }
  if (ratingState.scope === "stream" && !ratingState.scopeId) {
    ratingState.scopeId =
      state.user.stream || data.streams?.[0] || null;
  }
  if (ratingState.scope === "course" && !ratingState.scopeId) {
    ratingState.scopeId =
      state.user.course || data.courses?.[0] || null;
  }
  if (ratingState.scope === "discipline" && !ratingState.disciplineId) {
    ratingState.disciplineId = data.disciplines?.[0]?.id || null;
  }
}

function tabsHtml() {
  const tabs = [
    ["group", "Группа"],
    ["stream", "Поток"],
    ["course", "Курс"],
    ["discipline", "Предмет"],
  ];
  return `<div class="scope-tabs">
    ${tabs
      .map(
        ([value, label]) =>
          `<button class="scope-tab ${
            ratingState.scope === value ? "active" : ""
          }" type="button" data-scope="${value}">${label}</button>`,
      )
      .join("")}
  </div>`;
}

function scopeFilterHtml() {
  const data = meta();
  const isStudent = state.user.role === "student";
  if (ratingState.scope === "group") {
    if (isStudent) {
      return `<span class="chip">${icon("users")} ${escapeHtml(
        state.user.group_name || "Моя группа",
      )}</span>`;
    }
    return `<select class="select" id="scope-select" aria-label="Группа">
      ${(data.groups || [])
        .map(
          (group) =>
            `<option value="${group.id}" ${
              String(group.id) === String(ratingState.scopeId) ? "selected" : ""
            }>${escapeHtml(group.name)}</option>`,
        )
        .join("")}
    </select>`;
  }
  if (ratingState.scope === "stream") {
    if (isStudent) {
      return `<span class="chip">${icon("users")} Поток ${escapeHtml(
        state.user.stream || "—",
      )}</span>`;
    }
    return `<select class="select" id="scope-select" aria-label="Поток">
      ${(data.streams || [])
        .map(
          (stream) =>
            `<option value="${escapeHtml(stream)}" ${
              String(stream) === String(ratingState.scopeId) ? "selected" : ""
            }>${escapeHtml(stream)}</option>`,
        )
        .join("")}
    </select>`;
  }
  if (ratingState.scope === "course") {
    if (isStudent) {
      return `<span class="chip">${icon("book")} ${escapeHtml(
        state.user.course || "—",
      )} курс</span>`;
    }
    return `<select class="select" id="scope-select" aria-label="Курс">
      ${(data.courses || [])
        .map(
          (course) =>
            `<option value="${course}" ${
              String(course) === String(ratingState.scopeId) ? "selected" : ""
            }>${course} курс</option>`,
        )
        .join("")}
    </select>`;
  }
  return `<select class="select" id="discipline-select" aria-label="Предмет">
    ${(data.disciplines || [])
      .map(
        (discipline) =>
          `<option value="${discipline.id}" ${
            Number(discipline.id) === Number(ratingState.disciplineId)
              ? "selected"
              : ""
          }>${escapeHtml(discipline.name)}</option>`,
      )
      .join("")}
  </select>`;
}

function podiumHtml(rows) {
  if (!rows.length) return "";
  const top = rows.slice(0, 3);
  const ordered = [top[1], top[0], top[2]].filter(Boolean);
  const medals = { 1: "🥇", 2: "🥈", 3: "🥉" };
  const classes = { 1: "first", 2: "second", 3: "third" };
  return `<div class="podium">
    ${ordered
      .map((row) => {
        const rank = top.indexOf(row) + 1;
        return `<div class="podium-card ${classes[rank] || ""}">
          <div class="podium-medal">${medals[rank] || "🏅"}</div>
          <div class="podium-avatar">${escapeHtml(
            row.initials || shortName(row.full_name).slice(0, 2),
          )}</div>
          <div class="podium-name">${escapeHtml(row.full_name)}${
            row.display_emoji ? ` ${escapeHtml(row.display_emoji)}` : ""
          }</div>
          <div class="podium-group">${escapeHtml(row.group_name || "")}</div>
          <div class="podium-value">${row.percentage.toFixed(1).replace(".0", "")}%</div>
        </div>`;
      })
      .join("")}
  </div>`;
}

function tableHtml(rows) {
  if (!rows.length) {
    return emptyState(
      "trophy",
      "Пока нет данных",
      "Рейтинг появится, когда будут отмечены первые пары.",
    );
  }
  return `<div class="table-wrap">
    <table class="table">
      <thead>
        <tr>
          <th style="width:70px">Место</th>
          <th>Студент</th>
          <th>Группа</th>
          <th style="min-width:170px">Посещаемость</th>
          <th>Серия</th>
          <th>Достижения</th>
        </tr>
      </thead>
      <tbody>
        ${rows
          .map(
            (row) => `
            <tr class="${row.is_me ? "is-me" : ""}">
              <td><span class="rank ${row.rank <= 3 ? `top-${row.rank}` : ""}">${row.rank}</span></td>
              <td>
                <div class="student-cell">
                  ${avatar({ ...row, full_name: row.full_name }, "avatar-sm")}
                  <div>
                    <div class="student-cell-name">${escapeHtml(row.full_name)}${
                      row.display_emoji ? ` ${escapeHtml(row.display_emoji)}` : ""
                    }</div>
                    <div class="student-cell-sub">${
                      row.is_me
                        ? "это вы"
                        : row.is_starosta
                          ? "староста"
                          : `подгруппа ${escapeHtml(row.subgroup || "—")}`
                    }</div>
                  </div>
                </div>
              </td>
              <td>${escapeHtml(row.group_name || "—")}</td>
              <td>
                <div class="percent-cell">
                  <div class="percent-top">
                    <span class="percent-value">${row.percentage
                      .toFixed(1)
                      .replace(".0", "")}%</span>
                    <span class="percent-fraction">${row.attended}/${row.total}</span>
                  </div>
                  <div class="progress">
                    <div class="progress-bar ${percentageClass(row.percentage)}" style="width:${Math.min(
                      100,
                      row.percentage,
                    )}%"></div>
                  </div>
                </div>
              </td>
              <td><span class="streak-badge">${icon("flame")} ${row.streak}</span></td>
              <td>
                <div class="achievement-chips">
                  ${
                    row.achievements?.length
                      ? row.achievements
                          .slice(0, 4)
                          .map(
                            (achievement) =>
                              `<span class="achievement-chip" title="${escapeHtml(
                                achievement.title,
                              )}">${escapeHtml(achievement.emoji)}</span>`,
                          )
                          .join("")
                      : '<span class="muted tiny">—</span>'
                  }
                </div>
              </td>
            </tr>
          `,
          )
          .join("")}
      </tbody>
    </table>
  </div>`;
}

function rewardsHtml(rewards) {
  if (!rewards?.length) return "";
  return `<section class="card mt-16">
    <div class="card-head">
      <div>
        <div class="card-title">${icon("trophy")} Награды семестра</div>
        <div class="card-subtitle">Что образовательная организация готова дать лидерам</div>
      </div>
    </div>
    <div class="rewards-grid">
      ${rewards
        .map(
          (reward) => `
          <div class="reward-card">
            <div class="reward-emoji">${escapeHtml(reward.emoji || "🎁")}</div>
            <div>
              <div class="reward-title">${escapeHtml(reward.title)}</div>
              <div class="reward-desc">${escapeHtml(reward.description || "")}</div>
              <div class="reward-condition">${escapeHtml(reward.condition || "")}</div>
            </div>
          </div>
        `,
        )
        .join("")}
    </div>
  </section>`;
}

async function loadLeaderboard() {
  ensureScopeDefaults();
  const params = new URLSearchParams();
  params.set("scope", ratingState.scope);
  params.set("period", ratingState.period);
  if (ratingState.scope === "discipline") {
    if (ratingState.disciplineId) {
      params.set("discipline_id", ratingState.disciplineId);
    }
  } else if (ratingState.scopeId !== null) {
    params.set("scope_id", ratingState.scopeId);
  }
  return api(`/leaderboard?${params.toString()}`);
}

export async function renderRating(container) {
  ensureScopeDefaults();
  container.innerHTML = `
    <div class="skeleton" style="height:30px;width:220px"></div>
    <div class="skeleton mt-12" style="height:16px;width:420px"></div>
    <div class="skeleton mt-16" style="height:60px;border-radius:13px"></div>
    <div class="skeleton mt-16" style="height:300px;border-radius:16px"></div>
  `;

  let data;
  let rewards = [];
  try {
    [data, rewards] = await Promise.all([
      loadLeaderboard(),
      api("/rewards").then((response) => response.rewards || []),
    ]);
  } catch (error) {
    container.innerHTML = `<div class="card">${emptyState(
      "alert",
      "Не удалось загрузить рейтинг",
      escapeHtml(error.message || "Ошибка"),
    )}</div>`;
    return;
  }

  const mySummary =
    state.user.role === "student" && data.my_rank
      ? `<span class="badge badge-blue">${icon("trophy")} Ваше место: #${
          data.my_rank
        } из ${data.total_students} · ${data.my_percentage
          .toFixed(1)
          .replace(".0", "")}%</span>`
      : "";

  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("trophy")} Геймификация`,
      title: "Рейтинг посещаемости",
      subtitle:
        "Процент считается по прошедшим парам. Уважительные причины не уменьшают знаменатель, неотмеченные пары считаются пропуском.",
      actions: mySummary,
    })}

    <div class="rating-toolbar">
      ${tabsHtml()}
      <div class="rating-filters">
        ${scopeFilterHtml()}
        <select class="select" id="period-select" aria-label="Период">
          <option value="all" ${
            ratingState.period === "all" ? "selected" : ""
          }>За семестр</option>
          <option value="month" ${
            ratingState.period === "month" ? "selected" : ""
          }>За месяц</option>
        </select>
      </div>
    </div>

    ${podiumHtml(data.rows || [])}

    <section class="rating-card card" style="padding:0">
      <div class="rating-card-head">
        <div>
          <div class="card-title">${icon("list")} ${escapeHtml(
            data.scope_label || "Рейтинг",
          )}</div>
          <div class="card-subtitle">${data.total_students} ${plural(
            data.total_students,
            ["студент", "студента", "студентов"],
          )} · ${ratingState.period === "month" ? "текущий месяц" : "весь семестр"}</div>
        </div>
        <span class="badge badge-outline">${icon("percent")} посещаемость</span>
      </div>
      ${tableHtml(data.rows || [])}
    </section>

    ${rewardsHtml(rewards)}
  `;

  container.querySelectorAll(".scope-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      ratingState.scope = tab.dataset.scope;
      ratingState.scopeId = null;
      if (ratingState.scope !== "discipline") {
        ratingState.disciplineId = null;
      }
      ensureScopeDefaults();
      renderRating(container);
    });
  });

  container.querySelectorAll("#scope-select, #discipline-select, #period-select").forEach((select) => {
    select.addEventListener("change", () => {
      if (select.id === "period-select") {
        ratingState.period = select.value;
      } else if (select.id === "discipline-select") {
        ratingState.disciplineId = Number(select.value);
      } else {
        ratingState.scopeId = select.value;
      }
      renderRating(container);
    });
  });
}
