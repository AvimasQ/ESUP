import { api, patch } from "../api.js?v=11";
import { state } from "../state.js?v=11";
import { avatar, emptyState, icon, pageHeader, toast } from "../ui.js?v=11";
import { escapeHtml, plural, roleLabel } from "../utils.js?v=11";

function achievementCard(achievement, canChoose) {
  const earned = Boolean(achievement.earned);
  return `<div class="achievement-card ${earned ? "earned" : "locked"}">
    <div class="achievement-emoji">${escapeHtml(achievement.emoji)}</div>
    <div class="achievement-name">${escapeHtml(achievement.title)}</div>
    <div class="achievement-desc">${escapeHtml(achievement.description || "")}</div>
    ${
      canChoose && earned
        ? `<button class="btn btn-sm btn-soft mt-8 choose-sticker" type="button" data-achievement-id="${achievement.id}">Выбрать стикер</button>`
        : earned
          ? '<span class="badge badge-green mt-8">получено</span>'
          : '<span class="badge badge-gray mt-8">закрыто</span>'
    }
  </div>`;
}

export async function renderProfile(container) {
  container.innerHTML = `
    <div class="skeleton" style="height:130px;border-radius:22px"></div>
    <div class="skeleton mt-16" style="height:260px;border-radius:16px"></div>
  `;

  let achievementsData;
  let stats = null;
  try {
    const requests = [api("/achievements")];
    if (state.user.role === "student") {
      requests.push(api("/me/stats"));
    }
    const [achievementsResponse, statsResponse] = await Promise.all(requests);
    achievementsData = achievementsResponse;
    stats = statsResponse || null;
  } catch (error) {
    container.innerHTML = `<div class="card">${emptyState(
      "alert",
      "Не удалось загрузить профиль",
      escapeHtml(error.message || "Ошибка"),
    )}</div>`;
    return;
  }

  const user = state.user;
  const isStudent = user.role === "student";
  const achievements = achievementsData.achievements || [];
  const myAchievements = achievementsData.my || [];
  const overall = stats?.overall;
  const rank = stats?.rank;

  container.innerHTML = `
    ${pageHeader({
      eyebrow: `${icon("user")} Личный кабинет`,
      title: "Профиль",
      subtitle:
        "Данные аккаунта, достижения и настройка отображения в рейтинге.",
      actions: `<button class="btn btn-ghost" type="button" id="profile-logout">${icon(
        "logout",
      )} Выйти из аккаунта</button>`,
    })}

    <section class="profile-hero">
      ${avatar(user, "avatar-lg")}
      <div class="flex-1">
        <div class="profile-name">${escapeHtml(user.full_name)} ${escapeHtml(
          user.display_emoji || "",
        )}</div>
        <div class="profile-meta">
          <span class="badge">${escapeHtml(roleLabel(user.role))}</span>
          ${
            user.group_name
              ? `<span class="badge">${escapeHtml(user.group_name)}${
                  user.subgroup ? ` · ${escapeHtml(user.subgroup)}` : ""
                }</span>`
              : ""
          }
          ${user.is_starosta ? '<span class="badge">староста</span>' : ""}
          <span class="badge">${escapeHtml(user.login)}</span>
        </div>
      </div>
      ${
        user.display_emoji
          ? `<div class="display-emoji" style="background:rgba(255,255,255,.14)">${escapeHtml(
              user.display_emoji,
            )}</div>`
          : ""
      }
    </section>

    <div class="grid grid-main-side mt-16">
      <div class="stack">
        ${
          isStudent && overall
            ? `<section class="card">
                <div class="card-head">
                  <div>
                    <div class="card-title">${icon("percent")} Моя посещаемость</div>
                    <div class="card-subtitle">За всё время обучения в системе</div>
                  </div>
                  <span class="badge badge-${
                    overall.percentage >= 90 ? "green" : "blue"
                  }">${overall.percentage.toFixed(1).replace(".0", "")}%</span>
                </div>
                <div class="row" style="align-items:center;gap:22px">
                  <div class="ring light" style="--p:${overall.percentage};background:conic-gradient(var(--primary) calc(var(--p) * 1%), var(--surface-3) 0)">
                    <div class="ring-inner">
                      <div class="ring-value" style="color:var(--text)">${overall.percentage
                        .toFixed(1)
                        .replace(".0", "")}<span style="color:var(--muted)">%</span></div>
                      <div class="ring-label" style="color:var(--muted)">посещаемость</div>
                    </div>
                  </div>
                  <div class="grid grid-2 flex-1" style="gap:10px">
                    <div class="card card-pad-sm" style="box-shadow:none">
                      <div class="stat-label">Посещено</div>
                      <div class="stat-value" style="font-size:22px">${overall.attended}<small> / ${overall.total}</small></div>
                    </div>
                    <div class="card card-pad-sm" style="box-shadow:none">
                      <div class="stat-label">Серия</div>
                      <div class="stat-value" style="font-size:22px">${overall.current_streak}<small> пар</small></div>
                    </div>
                    <div class="card card-pad-sm" style="box-shadow:none">
                      <div class="stat-label">Место в группе</div>
                      <div class="stat-value" style="font-size:22px">#${rank?.rank || "—"}<small> из ${rank?.total || "—"}</small></div>
                    </div>
                    <div class="card card-pad-sm" style="box-shadow:none">
                      <div class="stat-label">Достижения</div>
                      <div class="stat-value" style="font-size:22px">${myAchievements.length}<small> ${plural(
                        myAchievements.length,
                        ["награда", "награды", "наград"],
                      )}</small></div>
                    </div>
                  </div>
                </div>
              </section>`
            : ""
        }

        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("user")} Данные аккаунта</div>
            </div>
          </div>
          <div class="stack">
            <div class="row-between"><span class="muted small">ФИО</span><span class="small" style="font-weight:650">${escapeHtml(
              user.full_name,
            )}</span></div>
            <div class="row-between"><span class="muted small">Логин</span><span class="small mono">${escapeHtml(
              user.login,
            )}</span></div>
            <div class="row-between"><span class="muted small">Роль</span><span class="small" style="font-weight:650">${escapeHtml(
              roleLabel(user.role),
            )}</span></div>
            <div class="row-between"><span class="muted small">Группа</span><span class="small" style="font-weight:650">${escapeHtml(
              user.group_name || "—",
            )}</span></div>
            <div class="row-between"><span class="muted small">Подгруппа</span><span class="small" style="font-weight:650">${escapeHtml(
              user.subgroup || "—",
            )}</span></div>
            <div class="row-between"><span class="muted small">Статус</span>${
              user.is_active
                ? '<span class="badge badge-green">активен</span>'
                : '<span class="badge badge-gray">отключён</span>'
            }</div>
          </div>
        </section>
      </div>

      <div class="stack">
        ${
          isStudent
            ? `<section class="card">
                <div class="card-head">
                  <div>
                    <div class="card-title">${icon("sparkles")} Стикер в рейтинге</div>
                    <div class="card-subtitle">Выберите, как показывать себя другим студентам</div>
                  </div>
                </div>
                <div class="display-preview">
                  <div class="display-emoji">${escapeHtml(
                    user.display_emoji || "—",
                  )}</div>
                  <div>
                    <div class="small" style="font-weight:700">${escapeHtml(
                      user.full_name,
                    )} ${escapeHtml(user.display_emoji || "")}</div>
                    <div class="muted tiny">${escapeHtml(
                      user.display_emoji
                        ? "Стикер выбран и виден в рейтинге"
                        : "Стикер пока не выбран",
                    )}</div>
                  </div>
                </div>
                <div class="row mt-12">
                  <button class="btn btn-soft btn-sm" type="button" id="reset-sticker">${icon(
                    "refresh",
                  )} Сбросить стикер</button>
                </div>
                <div class="muted tiny mt-8">
                  Стикеры выдаются автоматически за посещаемость и серии. Выберите любой из полученных ниже.
                </div>
              </section>`
            : ""
        }

        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">${icon("award")} Достижения</div>
              <div class="card-subtitle">${myAchievements.length} из ${achievements.length} получено</div>
            </div>
          </div>
          ${
            achievements.length
              ? `<div class="achievements-grid">${achievements
                  .map((achievement) => achievementCard(achievement, isStudent))
                  .join("")}</div>`
              : emptyState(
                  "star",
                  "Достижения не настроены",
                  "Администрация ещё не добавила правила наград.",
                )
          }
        </section>
      </div>
    </div>
  `;

  container.querySelector("#profile-logout")?.addEventListener("click", async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } catch {
      /* ignore */
    }
    window.location.hash = "#/login";
    window.location.reload();
  });

  container.querySelector("#reset-sticker")?.addEventListener("click", async () => {
    try {
      const updated = await patch("/me/display", { achievement_id: null });
      state.user = { ...state.user, ...updated };
      toast("Стикер сброшен", "success");
      renderProfile(container);
    } catch (error) {
      toast(error.message || "Не удалось сбросить стикер", "error");
    }
  });

  container.querySelectorAll(".choose-sticker").forEach((button) => {
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        const updated = await patch("/me/display", {
          achievement_id: Number(button.dataset.achievementId),
        });
        state.user = { ...state.user, ...updated };
        toast("Стикер обновлён", "success");
        renderProfile(container);
      } catch (error) {
        toast(error.message || "Не удалось обновить стикер", "error");
        button.disabled = false;
      }
    });
  });
}
