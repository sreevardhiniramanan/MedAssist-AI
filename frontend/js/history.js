import {
  apiRequest,
  createEl,
  formatDateTime,
  initNavigationShell,
  renderFormattedText,
} from "/js/api.js";

initNavigationShell("history");

const filterForm = document.getElementById("history-filter-form");
const categorySelect = document.getElementById("filter-category");
const searchInput = document.getElementById("filter-search");
const dateFromInput = document.getElementById("filter-date-from");
const dateToInput = document.getElementById("filter-date-to");
const resetBtn = document.getElementById("filter-reset-btn");
const listEl = document.getElementById("history-list");
const countBadge = document.getElementById("history-count-badge");
const errorBox = document.getElementById("history-error");
const dialog = document.getElementById("history-detail-dialog");
const dialogTitle = document.getElementById("detail-dialog-title");
const dialogBody = document.getElementById("detail-dialog-body");

// Fallback light-dismiss for browsers lacking dialog closedby="any"
if (!("closedBy" in HTMLDialogElement.prototype)) {
  const outside = (e) => {
    const r = dialog.getBoundingClientRect();
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
  };
  let pressedOutside = false;
  dialog.addEventListener("pointerdown", (e) => {
    pressedOutside = outside(e);
  });
  dialog.addEventListener("pointerup", (e) => {
    if (pressedOutside && outside(e)) dialog.close();
  });
}

dialog.addEventListener("close", () => {
  dialog.returnValue = "";
});

function showError(msg) {
  errorBox.textContent = msg;
  errorBox.hidden = false;
}

function clearError() {
  errorBox.textContent = "";
  errorBox.hidden = true;
}

function getCategoryLabel(category) {
  if (category === "chatbot") return "AI Chatbot";
  if (category === "report") return "Medical Report";
  if (category === "symptom") return "Symptom Check";
  return category;
}

async function openRecordDetail(category, id) {
  clearError();
  dialogTitle.textContent = "Loading record...";
  dialogBody.textContent = "Fetching record details...";
  dialog.showModal();

  try {
    const data = await apiRequest(`/api/history/${encodeURIComponent(category)}/${encodeURIComponent(id)}`);
    dialogBody.textContent = "";

    if (data.category === "chatbot") {
      const session = data.record;
      dialogTitle.textContent = session.title;
      const wrap = createEl("div");
      wrap.style.display = "flex";
      wrap.style.flexDirection = "column";
      wrap.style.gap = "0.75rem";

      for (const msg of session.messages) {
        const bubble = createEl("article", `chat-bubble ${msg.role}`);
        bubble.style.maxWidth = "100%";
        bubble.appendChild(
          createEl(
            "div",
            "chat-role-label",
            `${msg.role === "user" ? "You" : "MedAssist AI"} • ${formatDateTime(msg.created_at)}`
          )
        );
        const body = createEl("div");
        if (msg.role === "assistant") {
          renderFormattedText(body, msg.content);
        } else {
          body.textContent = msg.content;
        }
        bubble.appendChild(body);
        wrap.appendChild(bubble);
      }
      const openLink = createEl("a", "btn btn-primary", "Continue This Chat");
      openLink.href = `/chatbot.html?session=${encodeURIComponent(session.id)}`;
      openLink.style.alignSelf = "flex-start";
      wrap.appendChild(openLink);
      dialogBody.appendChild(wrap);
      return;
    }

    if (data.category === "report") {
      const report = data.record;
      dialogTitle.textContent = report.filename;
      const s = report.summary;
      dialogBody.append(
        createEl("p", "hint", `${s.report_type} • ${report.page_count} page(s) • ${formatDateTime(report.created_at)}`),
        createEl("h2", "card-title", "Overall Summary"),
        createEl("p", "", s.overall_summary)
      );

      if (s.test_values?.length) {
        const h3 = createEl("h3", "card-title", "Extracted Test Values");
        h3.style.marginBlock = "1rem 0.5rem";
        const ul = createEl("ul");
        ul.style.paddingInlineStart = "1.25rem";
        for (const t of s.test_values) {
          ul.appendChild(createEl("li", "", `${t.test_name}: ${t.value} (${t.status}) — ${t.explanation}`));
        }
        dialogBody.append(h3, ul);
      }

      const openLink = createEl("a", "btn btn-primary", "Open Full Report View");
      openLink.href = `/report.html?id=${encodeURIComponent(report.id)}`;
      openLink.style.marginBlockStart = "1rem";
      dialogBody.append(
        createEl("div", "disclaimer-banner", report.disclaimer),
        openLink
      );
      return;
    }

    if (data.category === "symptom") {
      const record = data.record;
      const a = record.analysis;
      dialogTitle.textContent = record.symptoms.join(", ");
      dialogBody.append(
        createEl("p", "hint", `Duration: ${record.duration} • Severity: ${record.severity} • ${formatDateTime(record.created_at)}`),
        createEl("h2", "card-title", "Summary (Non-Diagnostic)"),
        createEl("p", "", a.summary),
        createEl("h3", "card-title", "Urgency Guidance"),
        createEl("p", "", a.urgency_guidance)
      );

      if (a.emergency_warning_signs?.length) {
        const warn = createEl("div", "alert alert-error");
        warn.appendChild(createEl("strong", "", "Emergency Warning Signs:"));
        const ul = createEl("ul");
        ul.style.paddingInlineStart = "1.2rem";
        ul.style.margin = "0.35rem 0 0";
        for (const item of a.emergency_warning_signs) {
          ul.appendChild(createEl("li", "", item));
        }
        warn.appendChild(ul);
        dialogBody.appendChild(warn);
      }

      if (a.possible_explanations?.length) {
        const h3 = createEl("h3", "card-title", "General Possible Explanations");
        const ul = createEl("ul");
        ul.style.paddingInlineStart = "1.25rem";
        for (const item of a.possible_explanations) {
          ul.appendChild(createEl("li", "", `${item.topic}: ${item.overview}`));
        }
        dialogBody.append(h3, ul);
      }

      dialogBody.appendChild(createEl("div", "disclaimer-banner", record.disclaimer));
    }
  } catch (err) {
    dialogTitle.textContent = "Error";
    dialogBody.textContent = "";
    dialogBody.appendChild(createEl("div", "alert alert-error", err.message));
  }
}

async function loadHistory() {
  clearError();
  const params = new URLSearchParams();
  params.set("category", categorySelect.value || "all");
  if (searchInput.value.trim()) params.set("search", searchInput.value.trim());
  if (dateFromInput.value) params.set("date_from", dateFromInput.value);
  if (dateToInput.value) params.set("date_to", dateToInput.value);

  try {
    const data = await apiRequest(`/api/history?${params.toString()}`);
    countBadge.textContent = `${data.total} record${data.total === 1 ? "" : "s"}`;
    listEl.textContent = "";

    if (!data.items.length) {
      listEl.appendChild(createEl("p", "empty-state", "No matching history records found."));
      return;
    }

    for (const item of data.items) {
      const row = createEl("article", "history-item");
      const left = createEl("div");

      const badges = createEl("div");
      badges.style.display = "flex";
      badges.style.gap = "0.5rem";
      badges.style.alignItems = "center";
      badges.style.flexWrap = "wrap";
      badges.style.marginBlockEnd = "0.35rem";

      const catClass =
        item.category === "chatbot"
          ? "badge badge-blue"
          : item.category === "report"
          ? "badge badge-teal"
          : "badge badge-warn";

      badges.append(
        createEl("span", catClass, getCategoryLabel(item.category)),
        createEl("span", "badge badge-blue", item.badge),
        createEl("span", "hint", formatDateTime(item.created_at))
      );
      badges.lastChild.style.margin = "0";

      const title = createEl("h3", "card-title", item.title);
      title.style.fontSize = "1rem";
      const summary = createEl("p", "", item.summary);
      summary.style.color = "var(--text-secondary)";
      summary.style.margin = "0.3rem 0 0";
      summary.style.fontSize = "0.9rem";

      left.append(badges, title, summary);

      const viewBtn = createEl("button", "btn btn-secondary", "View Record");
      viewBtn.type = "button";
      viewBtn.addEventListener("click", () => openRecordDetail(item.category, item.id));

      row.append(left, viewBtn);
      listEl.appendChild(row);
    }
  } catch (err) {
    showError(err.message);
  }
}

filterForm.addEventListener("submit", (e) => {
  e.preventDefault();
  loadHistory();
});

resetBtn.addEventListener("click", () => {
  categorySelect.value = "all";
  searchInput.value = "";
  dateFromInput.value = "";
  dateToInput.value = "";
  loadHistory();
});

const urlParams = new URLSearchParams(window.location.search);
const initCat = urlParams.get("category");
const initId = urlParams.get("id");
if (initCat && ["chatbot", "report", "symptom"].includes(initCat)) {
  categorySelect.value = initCat;
}

loadHistory().then(() => {
  if (initCat && initId) {
    openRecordDetail(initCat, Number(initId));
  }
});
