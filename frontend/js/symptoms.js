import { apiRequest, createEl, formatDateTime, initNavigationShell } from "/js/api.js";

initNavigationShell("symptoms");

const form = document.getElementById("symptom-form");
const entryInput = document.getElementById("symptom-entry");
const addBtn = document.getElementById("add-symptom-btn");
const tagsContainer = document.getElementById("selected-symptoms-list");
const durationSelect = document.getElementById("symptom-duration");
const ageGroupSelect = document.getElementById("age-group");
const notesInput = document.getElementById("symptom-notes");
const submitBtn = document.getElementById("analyze-symptoms-btn");
const errorBox = document.getElementById("symptom-error");
const emptyEl = document.getElementById("symptom-empty");
const resultEl = document.getElementById("symptom-result-content");

let selectedSymptoms = [];

function showError(msg) {
  errorBox.textContent = msg;
  errorBox.hidden = false;
}

function clearError() {
  errorBox.textContent = "";
  errorBox.hidden = true;
}

function renderSymptomTags() {
  tagsContainer.textContent = "";
  for (const symptom of selectedSymptoms) {
    const tag = createEl("span", "symptom-tag");
    const label = createEl("span", "", symptom);
    const removeBtn = createEl("button", "", "×");
    removeBtn.type = "button";
    removeBtn.setAttribute("aria-label", `Remove ${symptom}`);
    removeBtn.addEventListener("click", () => {
      selectedSymptoms = selectedSymptoms.filter((item) => item !== symptom);
      renderSymptomTags();
    });
    tag.append(label, removeBtn);
    tagsContainer.appendChild(tag);
  }
}

function addSymptom(value) {
  clearError();
  const parts = String(value || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

  for (const item of parts) {
    if (!selectedSymptoms.some((existing) => existing.toLowerCase() === item.toLowerCase())) {
      selectedSymptoms.push(item);
    }
  }
  entryInput.value = "";
  renderSymptomTags();
}

addBtn.addEventListener("click", () => addSymptom(entryInput.value));

entryInput.addEventListener("keydown", (e) => {
  if (e.isComposing || e.keyCode === 229) return;
  if (e.key === "Enter") {
    e.preventDefault();
    addSymptom(entryInput.value);
  }
});

document.querySelectorAll("[data-quick-symptom]").forEach((btn) => {
  btn.addEventListener("click", () => {
    addSymptom(btn.getAttribute("data-quick-symptom"));
  });
});

export function renderSymptomDetail(container, record) {
  container.textContent = "";
  const analysis = record.analysis;

  const urgencyMap = {
    urgent_emergency: { cls: "alert alert-error", label: "URGENT / EMERGENCY WARNING" },
    prompt_care: { cls: "alert alert-warning", label: "PROMPT MEDICAL EVALUATION RECOMMENDED" },
    routine: { cls: "alert alert-success", label: "GENERAL / ROUTINE INFORMATION" },
  };
  const urgencyInfo = urgencyMap[analysis.urgency_level] || urgencyMap.routine;

  const urgencyBanner = createEl("div", urgencyInfo.cls);
  urgencyBanner.append(
    createEl("strong", "", `${urgencyInfo.label}: `),
    document.createTextNode(analysis.urgency_guidance)
  );
  container.appendChild(urgencyBanner);

  const meta = createEl(
    "p",
    "hint",
    `Reported: ${record.symptoms.join(", ")} • Duration: ${record.duration} • Severity: ${record.severity} • ${formatDateTime(record.created_at)}`
  );
  container.appendChild(meta);

  const summaryBox = createEl("div");
  summaryBox.style.marginBlock = "0.75rem 1.25rem";
  summaryBox.append(
    createEl("h2", "card-title", "Overview (Non-Diagnostic)"),
    createEl("p", "", analysis.summary)
  );
  container.appendChild(summaryBox);

  if (analysis.emergency_warning_signs?.length) {
    const warnCard = createEl("div", "alert alert-error");
    warnCard.appendChild(createEl("strong", "", "Seek Immediate Emergency Care If You Notice:"));
    const ul = createEl("ul");
    ul.style.paddingInlineStart = "1.25rem";
    ul.style.margin = "0.4rem 0 0";
    for (const sign of analysis.emergency_warning_signs) {
      ul.appendChild(createEl("li", "", sign));
    }
    warnCard.appendChild(ul);
    container.appendChild(warnCard);
  }

  if (analysis.possible_explanations?.length) {
    const h3 = createEl("h3", "card-title", "General Possible Explanations");
    h3.style.marginBlock = "1rem 0.6rem";
    container.appendChild(h3);

    const list = createEl("div");
    list.style.display = "grid";
    list.style.gap = "0.75rem";
    for (const exp of analysis.possible_explanations) {
      const box = createEl("div");
      box.style.padding = "0.9rem";
      box.style.borderRadius = "var(--radius-sm)";
      box.style.border = "1px solid var(--border-subtle)";
      box.style.background = "var(--bg-surface-subtle)";
      box.append(
        createEl("h4", "card-title", exp.topic),
        createEl("p", "", exp.overview)
      );
      if (exp.common_considerations?.length) {
        const ul = createEl("ul");
        ul.style.paddingInlineStart = "1.2rem";
        ul.style.margin = "0.35rem 0 0";
        for (const item of exp.common_considerations) {
          ul.appendChild(createEl("li", "", item));
        }
        box.appendChild(ul);
      }
      list.appendChild(box);
    }
    container.appendChild(list);
  }

  if (analysis.self_care_and_next_steps?.length) {
    const h3 = createEl("h3", "card-title", "General Care & Next Steps");
    h3.style.marginBlock = "1.25rem 0.5rem";
    const ul = createEl("ul");
    ul.style.paddingInlineStart = "1.25rem";
    for (const step of analysis.self_care_and_next_steps) {
      ul.appendChild(createEl("li", "", step));
    }
    container.append(h3, ul);
  }

  const seekTitle = createEl("h3", "card-title", "When to Seek Medical Care");
  seekTitle.style.marginBlock = "1rem 0.35rem";
  const seekText = createEl("p", "", analysis.when_to_seek_care);
  container.append(seekTitle, seekText);

  const disclaimer = createEl("div", "disclaimer-banner", record.disclaimer);
  disclaimer.style.marginBlockStart = "1rem";
  container.appendChild(disclaimer);
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();

  if (entryInput.value.trim()) {
    addSymptom(entryInput.value);
  }

  if (selectedSymptoms.length === 0) {
    showError("Please add at least one symptom.");
    entryInput.focus();
    return;
  }

  if (!durationSelect.value) {
    showError("Please select how long the symptoms have lasted.");
    durationSelect.focus();
    return;
  }

  const severity = form.querySelector('input[name="severity"]:checked')?.value || "mild";
  const original = submitBtn.textContent;
  submitBtn.disabled = true;
  submitBtn.textContent = "Generating Guidance...";

  try {
    const record = await apiRequest("/api/symptoms/analyze", {
      method: "POST",
      body: JSON.stringify({
        symptoms: selectedSymptoms,
        duration: durationSelect.value,
        severity,
        age_group: ageGroupSelect.value || null,
        additional_notes: notesInput.value.trim() || null,
      }),
    });
    emptyEl.hidden = true;
    resultEl.hidden = false;
    renderSymptomDetail(resultEl, record);
  } catch (err) {
    showError(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = original;
  }
});
