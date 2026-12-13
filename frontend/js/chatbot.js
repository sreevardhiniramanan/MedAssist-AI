import {
  apiRequest,
  createEl,
  formatDateTime,
  initNavigationShell,
  renderFormattedText,
} from "/js/api.js";

initNavigationShell("chatbot");

const sessionListEl = document.getElementById("session-list");
const messagesEl = document.getElementById("chat-messages");
const welcomeEl = document.getElementById("chat-welcome");
const titleEl = document.getElementById("active-session-title");
const deleteBtn = document.getElementById("delete-session-btn");
const newChatBtn = document.getElementById("new-chat-btn");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const sendBtn = document.getElementById("chat-send-btn");
const errorEl = document.getElementById("chat-error");

let activeSessionId = null;

function showChatError(msg) {
  errorEl.textContent = msg;
  errorEl.hidden = false;
}

function clearChatError() {
  errorEl.textContent = "";
  errorEl.hidden = true;
}

function appendBubble(role, content, timestamp) {
  if (welcomeEl) welcomeEl.hidden = true;

  const bubble = createEl("article", `chat-bubble ${role}`);
  const header = createEl(
    "div",
    "chat-role-label",
    `${role === "user" ? "You" : "MedAssist AI"}${timestamp ? " • " + formatDateTime(timestamp) : ""}`
  );
  const body = createEl("div");
  if (role === "assistant") {
    renderFormattedText(body, content);
  } else {
    body.textContent = content;
    body.style.whiteSpace = "pre-wrap";
  }

  bubble.append(header, body);
  messagesEl.appendChild(bubble);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return bubble;
}

function startNewChat() {
  activeSessionId = null;
  clearChatError();
  titleEl.textContent = "New Healthcare Consultation";
  deleteBtn.hidden = true;
  messagesEl.textContent = "";
  messagesEl.appendChild(welcomeEl);
  welcomeEl.hidden = false;
  document.querySelectorAll(".session-item").forEach((item) => item.classList.remove("active"));
  chatInput.focus();
}

async function loadSessions() {
  try {
    const sessions = await apiRequest("/api/chat/sessions");
    sessionListEl.textContent = "";

    if (!sessions.length) {
      sessionListEl.appendChild(
        createEl("p", "empty-state", "No saved conversations yet.")
      );
      return;
    }

    for (const session of sessions) {
      const btn = createEl("button", "session-item");
      btn.type = "button";
      if (session.id === activeSessionId) btn.classList.add("active");

      const inner = createEl("div");
      inner.style.minWidth = "0";
      const t = createEl("div", "user-name", session.title);
      const sub = createEl("div", "user-email", `${session.message_count} msgs • ${formatDateTime(session.updated_at)}`);
      inner.append(t, sub);
      btn.appendChild(inner);

      btn.addEventListener("click", () => loadSessionDetail(session.id));
      sessionListEl.appendChild(btn);
    }
  } catch (err) {
    sessionListEl.textContent = "";
    sessionListEl.appendChild(createEl("div", "alert alert-error", err.message));
  }
}

async function loadSessionDetail(sessionId) {
  clearChatError();
  try {
    const detail = await apiRequest(`/api/chat/sessions/${sessionId}`);
    activeSessionId = detail.id;
    titleEl.textContent = detail.title;
    deleteBtn.hidden = false;

    messagesEl.textContent = "";
    for (const msg of detail.messages) {
      appendBubble(msg.role, msg.content, msg.created_at);
    }
    await loadSessions();
  } catch (err) {
    showChatError(err.message);
  }
}

async function handleSendMessage(messageText) {
  clearChatError();
  const trimmed = messageText.trim();
  if (!trimmed) return;

  const userBubble = appendBubble("user", trimmed, null);

  // Add loading bubble
  const loadingBubble = createEl("article", "chat-bubble assistant");
  const loadingLabel = createEl("div", "chat-role-label", "MedAssist AI");
  const loadingBody = createEl("div");
  loadingBody.style.display = "flex";
  loadingBody.style.alignItems = "center";
  loadingBody.style.gap = "0.6rem";
  const spinner = createEl("span", "spinner");
  const loadingText = createEl("span", "", "Generating informational response...");
  loadingBody.append(spinner, loadingText);
  loadingBubble.append(loadingLabel, loadingBody);
  messagesEl.appendChild(loadingBubble);
  messagesEl.scrollTop = messagesEl.scrollHeight;

  sendBtn.disabled = true;
  chatInput.disabled = true;

  try {
    const reply = await apiRequest("/api/chat/message", {
      method: "POST",
      body: JSON.stringify({
        message: trimmed,
        session_id: activeSessionId,
      }),
    });

    loadingBubble.remove();
    userBubble.remove();

    activeSessionId = reply.session_id;
    titleEl.textContent = reply.session_title;
    deleteBtn.hidden = false;

    appendBubble("user", reply.user_message.content, reply.user_message.created_at);
    appendBubble("assistant", reply.assistant_message.content, reply.assistant_message.created_at);
    chatInput.value = "";
    await loadSessions();
  } catch (err) {
    loadingBubble.remove();
    userBubble.remove();
    if (!messagesEl.children.length) {
      messagesEl.appendChild(welcomeEl);
      welcomeEl.hidden = false;
    }
    showChatError(err.message);
  } finally {
    sendBtn.disabled = false;
    chatInput.disabled = false;
    chatInput.focus();
  }
}

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  handleSendMessage(chatInput.value);
});

// IME-safe Enter to send
chatInput.addEventListener("keydown", (e) => {
  if (e.isComposing || e.keyCode === 229) return;
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    handleSendMessage(chatInput.value);
  }
});

newChatBtn.addEventListener("click", startNewChat);

deleteBtn.addEventListener("click", async () => {
  if (!activeSessionId) return;
  try {
    await apiRequest(`/api/chat/sessions/${activeSessionId}`, { method: "DELETE" });
    startNewChat();
    await loadSessions();
  } catch (err) {
    showChatError(err.message);
  }
});

document.querySelectorAll("[data-prompt]").forEach((chip) => {
  chip.addEventListener("click", () => {
    const prompt = chip.getAttribute("data-prompt") || "";
    chatInput.value = prompt;
    handleSendMessage(prompt);
  });
});

// Support deep link ?session=<id>
const params = new URLSearchParams(window.location.search);
const initialSession = params.get("session");
if (initialSession) {
  loadSessionDetail(Number(initialSession));
} else {
  loadSessions();
}
