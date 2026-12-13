import { apiRequest, createEl, formatDateTime, initNavigationShell } from "/js/api.js";

initNavigationShell("dashboard");

const alertEl = document.getElementById("dashboard-alert");
const recentList = document.getElementById("recent-activity-list");

async function loadOverview() {
  try {
    const data = await apiRequest("/api/dashboard/overview");

    document.getElementById("stat-chats").textContent = String(data.total_chat_sessions);
    document.getElementById("stat-reports").textContent = String(data.total_reports);
    document.getElementById("stat-symptoms").textContent = String(data.total_symptom_queries);
    document.getElementById("stat-messages").textContent = String(data.total_chat_messages);

    if (!data.ai_configured) {
      alertEl.textContent =
        "Gemini API key is not configured yet. Add GEMINI_API_KEY to your .env file and restart FastAPI to enable AI responses.";
      alertEl.hidden = false;
    }

    recentList.textContent = "";
    if (!data.recent_activity || data.recent_activity.length === 0) {
      recentList.appendChild(
        createEl(
          "p",
          "empty-state",
          "No recorded interactions yet. Start a chat, upload a PDF medical report, or run a symptom check!"
        )
      );
      return;
    }

    for (const item of data.recent_activity) {
      const row = createEl("div", "history-item");
      const left = createEl("div");
      const metaRow = createEl("div");
      metaRow.style.display = "flex";
      metaRow.style.gap = "0.5rem";
      metaRow.style.alignItems = "center";
      metaRow.style.marginBlockEnd = "0.35rem";

      const catBadge = createEl("span", "badge badge-blue", item.category.toUpperCase());
      const subBadge = createEl("span", "badge badge-teal", item.badge);
      const timeEl = createEl("span", "hint", formatDateTime(item.created_at));
      timeEl.style.margin = "0";
      metaRow.append(catBadge, subBadge, timeEl);

      const title = createEl("h3", "card-title", item.title);
      title.style.fontSize = "1rem";
      const summary = createEl("p", "", item.summary);
      summary.style.color = "var(--text-secondary)";
      summary.style.margin = "0.35rem 0 0";
      summary.style.fontSize = "0.9rem";

      left.append(metaRow, title, summary);

      const link = createEl("a", "btn btn-secondary", "Open");
      link.href = `/history.html?category=${encodeURIComponent(item.category)}&id=${encodeURIComponent(item.id)}`;
      row.append(left, link);
      recentList.appendChild(row);
    }
  } catch (err) {
    recentList.textContent = "";
    const errEl = createEl("div", "alert alert-error", err.message);
    recentList.appendChild(errEl);
  }
}

loadOverview();
