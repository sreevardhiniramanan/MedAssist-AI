import { apiRequest, createEl, formatDateTime, initNavigationShell } from "/js/api.js";

initNavigationShell("report");

const form = document.getElementById("report-upload-form");
const fileInput = document.getElementById("pdf-file-input");
const dropzone = document.getElementById("pdf-dropzone");
const fileLabel = document.getElementById("selected-file-label");
const submitBtn = document.getElementById("analyze-report-btn");
const errorBox = document.getElementById("report-error");
const savedList = document.getElementById("saved-reports-list");
const emptyEl = document.getElementById("report-empty");
const resultEl = document.getElementById("report-result-content");

function showError(msg) {
  errorBox.textContent = msg;
  errorBox.hidden = false;
}

function clearError() {
  errorBox.textContent = "";
  errorBox.hidden = true;
}

function updateSelectedFile(file) {
  if (!file) {
    fileLabel.textContent = "Text-based PDF up to 10 MB";
    return;
  }
  const sizeKb = Math.round(file.size / 1024);
  fileLabel.textContent = `${file.name} (${sizeKb} KB)`;
}

fileInput.addEventListener("change", () => {
  clearError();
  updateSelectedFile(fileInput.files[0]);
});

["dragenter", "dragover"].forEach((evt) => {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((evt) => {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
  });
});

dropzone.addEventListener("drop", (e) => {
  const dropped = e.dataTransfer?.files?.[0];
  if (dropped) {
    const dt = new DataTransfer();
    dt.items.add(dropped);
    fileInput.files = dt.files;
    updateSelectedFile(dropped);
    clearError();
  }
});

function getStatusBadgeClass(statusText) {
  const s = String(statusText || "").toLowerCase();
  if (s === "normal") return "badge badge-success";
  if (s === "high" || s === "low") return "badge badge-danger";
  if (s === "borderline") return "badge badge-warn";
  return "badge badge-blue";
}

export function renderReportDetail(container, report) {
  container.textContent = "";
  const summary = report.summary;

  const header = createEl("div", "card-header");
  const titleWrap = createEl("div");
  titleWrap.append(
    createEl("h2", "card-title", report.filename),
    createEl("span", "hint", `${summary.report_type} • ${report.page_count} page(s) • ${formatDateTime(report.created_at)}`)
  );
  const typeBadge = createEl("span", "badge badge-teal", summary.report_type);
  header.append(titleWrap, typeBadge);
  container.appendChild(header);

  const overviewBox = createEl("div");
  overviewBox.style.padding = "1rem";
  overviewBox.style.background = "var(--bg-surface-subtle)";
  overviewBox.style.borderRadius = "var(--radius-sm)";
  overviewBox.style.border = "1px solid var(--border-subtle)";
  overviewBox.style.marginBlockEnd = "1.25rem";
  overviewBox.append(
    createEl("h3", "card-title", "Overall Summary"),
    createEl("p", "", summary.overall_summary)
  );
  container.appendChild(overviewBox);

  if (summary.key_findings?.length) {
    const h3 = createEl("h3", "card-title", "Key Findings");
    h3.style.marginBlockEnd = "0.5rem";
    const ul = createEl("ul");
    ul.style.paddingInlineStart = "1.25rem";
    for (const item of summary.key_findings) {
      ul.appendChild(createEl("li", "", item));
    }
    container.append(h3, ul);
  }

  if (summary.test_values?.length) {
    const h3 = createEl("h3", "card-title", "Test Values Explained");
    h3.style.marginBlock = "1.25rem 0.6rem";
    const wrap = createEl("div", "data-table-wrap");
    const table = createEl("table", "data-table");
    const thead = createEl("thead");
    const hr = createEl("tr");
    ["Test", "Value", "Reference", "Status", "Simple Explanation"].forEach((col) => {
      hr.appendChild(createEl("th", "", col));
    });
    thead.appendChild(hr);

    const tbody = createEl("tbody");
    for (const metric of summary.test_values) {
      const tr = createEl("tr");
      tr.appendChild(createEl("td", "", metric.test_name));
      tr.appendChild(createEl("td", "", metric.value));
      tr.appendChild(createEl("td", "", metric.reference_range));
      const statusTd = createEl("td");
      statusTd.appendChild(createEl("span", getStatusBadgeClass(metric.status), metric.status));
      tr.appendChild(statusTd);
      tr.appendChild(createEl("td", "", metric.explanation));
      tbody.appendChild(tr);
    }

    table.append(thead, tbody);
    wrap.appendChild(table);
    container.append(h3, wrap);
  }

  if (summary.terminology_explained?.length) {
    const h3 = createEl("h3", "card-title", "Medical Terminology Made Simple");
    h3.style.marginBlock = "1.25rem 0.6rem";
    const dl = createEl("div");
    dl.style.display = "grid";
    dl.style.gap = "0.5rem";
    for (const term of summary.terminology_explained) {
      const card = createEl("div");
      card.style.padding = "0.75rem";
      card.style.borderRadius = "var(--radius-sm)";
      card.style.border = "1px solid var(--border-subtle)";
      card.append(
        createEl("strong", "", term.term),
        createEl("p", "", term.plain_meaning)
      );
      card.lastChild.style.margin = "0.25rem 0 0";
      card.lastChild.style.color = "var(--text-secondary)";
      dl.appendChild(card);
    }
    container.append(h3, dl);
  }

  if (summary.questions_for_doctor?.length) {
    const h3 = createEl("h3", "card-title", "Helpful Questions for Your Doctor");
    h3.style.marginBlock = "1.25rem 0.5rem";
    const ul = createEl("ul");
    ul.style.paddingInlineStart = "1.25rem";
    for (const q of summary.questions_for_doctor) {
      ul.appendChild(createEl("li", "", q));
    }
    container.append(h3, ul);
  }

  const notice = createEl("div", "disclaimer-banner", report.disclaimer);
  notice.style.marginBlockStart = "1.25rem";
  container.appendChild(notice);
}

async function loadSavedReports(selectedId = null) {
  try {
    const reports = await apiRequest("/api/reports");
    savedList.textContent = "";
    if (!reports.length) {
      savedList.appendChild(createEl("p", "empty-state", "No reports analyzed yet."));
      return;
    }

    for (const r of reports) {
      const btn = createEl("button", "session-item");
      btn.type = "button";
      if (selectedId && r.id === selectedId) btn.classList.add("active");
      const meta = createEl("div");
      meta.style.minWidth = "0";
      meta.append(
        createEl("div", "user-name", r.filename),
        createEl("div", "user-email", `${r.report_type} • ${formatDateTime(r.created_at)}`)
      );
      btn.appendChild(meta);
      btn.addEventListener("click", () => loadReportById(r.id));
      savedList.appendChild(btn);
    }
  } catch (err) {
    savedList.textContent = "";
    savedList.appendChild(createEl("div", "alert alert-error", err.message));
  }
}

async function loadReportById(reportId) {
  clearError();
  try {
    const report = await apiRequest(`/api/reports/${reportId}`);
    emptyEl.hidden = true;
    resultEl.hidden = false;
    renderReportDetail(resultEl, report);
    await loadSavedReports(reportId);
  } catch (err) {
    showError(err.message);
  }
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();

  const file = fileInput.files?.[0];
  if (!file) {
    showError("Please select a PDF medical report first.");
    return;
  }

  const original = submitBtn.textContent;
  submitBtn.disabled = true;
  submitBtn.textContent = "Analyzing PDF with PyMuPDF & Gemini...";

  const formData = new FormData();
  formData.append("file", file);

  try {
    const report = await apiRequest("/api/reports/analyze", {
      method: "POST",
      body: formData,
    });
    emptyEl.hidden = true;
    resultEl.hidden = false;
    renderReportDetail(resultEl, report);
    await loadSavedReports(report.id);
  } catch (err) {
    showError(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = original;
  }
});

const params = new URLSearchParams(window.location.search);
const initialId = params.get("id");
if (initialId) {
  loadReportById(Number(initialId));
} else {
  loadSavedReports();
}
