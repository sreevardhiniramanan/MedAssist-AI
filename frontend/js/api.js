/**
 * MedAssist AI Shared Frontend Client
 * Handles authentication, API calls, sidebar/drawer navigation, safe DOM rendering, and logout.
 */

const TOKEN_KEY = "medassist_access_token";
const USER_KEY = "medassist_user";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export async function apiRequest(path, options = {}) {
  const token = getToken();
  const headers = new Headers(options.headers || {});

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response;
  try {
    response = await fetch(path, {
      ...options,
      headers,
    });
  } catch {
    throw new Error("Unable to reach the MedAssist server. Please ensure the FastAPI backend is running.");
  }

  if (response.status === 401 && !options.skipAuthRedirect) {
    clearSession();
    window.location.href = "/index.html";
    throw new Error("Your session has expired. Redirecting to sign in...");
  }

  if (response.status === 204) {
    return null;
  }

  let payload = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    payload = await response.json();
  } else {
    payload = await response.text();
  }

  if (!response.ok) {
    const detail =
      (payload && typeof payload === "object" && (payload.detail || payload.message)) ||
      (typeof payload === "string" && payload) ||
      `Request failed with status ${response.status}`;
    throw new Error(detail);
  }

  return payload;
}

export function requireAuth() {
  const token = getToken();
  if (!token) {
    window.location.href = "/index.html";
    return false;
  }
  return true;
}

export async function logoutUser() {
  try {
    await fetch("/api/auth/logout", { method: "POST" });
  } catch {
    // Ignore network failures during client logout
  }
  clearSession();
  window.location.href = "/index.html";
}

export function formatDateTime(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function createEl(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined && text !== null) el.textContent = String(text);
  return el;
}

/**
 * Safely render simple markdown-like AI responses (headings, bullet lists, bold)
 * without using innerHTML to prevent XSS.
 */
export function renderFormattedText(container, rawText) {
  container.textContent = "";
  const lines = String(rawText || "").split(/\r?\n/);
  let currentList = null;

  const appendInline = (parent, text) => {
    const parts = text.split(/(\*\*[^*]+\*\*)/g);
    for (const part of parts) {
      if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
        const strong = document.createElement("strong");
        strong.textContent = part.slice(2, -2);
        parent.appendChild(strong);
      } else if (part) {
        parent.appendChild(document.createTextNode(part));
      }
    }
  };

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) {
      currentList = null;
      continue;
    }

    if (trimmed.startsWith("- ") || trimmed.startsWith("* ") || /^\d+\.\s+/.test(trimmed)) {
      if (!currentList) {
        currentList = document.createElement("ul");
        currentList.style.paddingInlineStart = "1.25rem";
        currentList.style.marginBlock = "0.4rem";
        container.appendChild(currentList);
      }
      const li = document.createElement("li");
      const content = trimmed.replace(/^(-|\*|\d+\.)\s+/, "");
      appendInline(li, content);
      currentList.appendChild(li);
      continue;
    }

    currentList = null;
    if (trimmed.startsWith("### ") || trimmed.startsWith("## ") || trimmed.startsWith("# ")) {
      const heading = document.createElement("p");
      heading.style.fontWeight = "700";
      heading.style.marginBlock = "0.6rem 0.25rem";
      appendInline(heading, trimmed.replace(/^#{1,3}\s+/, ""));
      container.appendChild(heading);
    } else {
      const p = document.createElement("p");
      p.style.marginBlock = "0.4rem";
      appendInline(p, trimmed);
      container.appendChild(p);
    }
  }
}

export function initNavigationShell(activePage) {
  if (!requireAuth()) return;

  const user = getStoredUser();
  const initials = (user?.full_name || "U")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");

  document.querySelectorAll("[data-user-name]").forEach((el) => {
    el.textContent = user?.full_name || "MedAssist User";
  });
  document.querySelectorAll("[data-user-email]").forEach((el) => {
    el.textContent = user?.email || "";
  });
  document.querySelectorAll("[data-user-avatar]").forEach((el) => {
    el.textContent = initials || "M";
  });

  document.querySelectorAll(`[data-nav="${activePage}"]`).forEach((link) => {
    link.setAttribute("aria-current", "page");
  });

  document.querySelectorAll("[data-logout-btn]").forEach((btn) => {
    btn.addEventListener("click", logoutUser);
  });

  // Sync user info and status badges
  apiRequest("/api/auth/me")
    .then((freshUser) => {
      localStorage.setItem(USER_KEY, JSON.stringify(freshUser));
      document.querySelectorAll("[data-user-name]").forEach((el) => {
        el.textContent = freshUser.full_name;
      });
      document.querySelectorAll("[data-user-email]").forEach((el) => {
        el.textContent = freshUser.email;
      });
    })
    .catch(() => {
      // Handled by apiRequest 401 redirect
    });

  apiRequest("/api/health", { skipAuthRedirect: true })
    .then((health) => {
      const aiBadge = document.getElementById("ai-status-badge");
      if (aiBadge) {
        if (health.gemini_configured) {
          aiBadge.className = "badge badge-teal";
          aiBadge.textContent = "Gemini AI Ready";
        } else {
          aiBadge.className = "badge badge-warn";
          aiBadge.textContent = "Gemini API Key Missing";
        }
      }
      const dbBadge = document.getElementById("db-status-badge");
      if (dbBadge) {
        if (health.database_connected) {
          dbBadge.className = "badge badge-blue";
          dbBadge.textContent = "PostgreSQL Connected";
        } else {
          dbBadge.className = "badge badge-danger";
          dbBadge.textContent = "Database Offline";
        }
      }
    })
    .catch(() => {});

  // Mobile swipeable navigation drawer (follows modern-web-guidance navigation-drawer)
  const drawer = document.getElementById("mobile-drawer");
  const openBtn = document.getElementById("drawer-open");
  const closeBtn = document.getElementById("drawer-close");
  if (!drawer || !openBtn || !closeBtn) return;

  const scroller = drawer.querySelector(".Drawer-scroller");
  const sheet = drawer.querySelector(".Drawer-sheet");

  if (!CSS.supports("animation-timeline: scroll()")) {
    scroller.addEventListener("scroll", () => {
      const ratio = Math.max(0, Math.min(1, 1 - scroller.scrollLeft / (sheet.offsetWidth || 1)));
      drawer.style.setProperty("--drawer-backdrop", String(ratio));
    });
  }

  async function openDrawer() {
    drawer.showModal();
    if (!CSS.supports("scroll-initial-target", "nearest")) {
      scroller.scrollTo({ left: scroller.offsetWidth, behavior: "instant" });
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    }
    scroller.scrollTo({ left: 0, behavior: "auto" });
  }

  function closeDrawer() {
    scroller.scrollTo({ left: scroller.offsetWidth, behavior: "auto" });
  }

  const visibleThreshold = 1 / Math.max(window.innerWidth, 320);
  const observer = new IntersectionObserver(
    (entries) => {
      const entry = entries.at(-1);
      if (!entry) return;
      if (entry.intersectionRatio < visibleThreshold && drawer.open) {
        drawer.close();
        openBtn.setAttribute("aria-expanded", "false");
      }
      if (entry.intersectionRatio >= 0.99) {
        openBtn.setAttribute("aria-expanded", "true");
      }
    },
    { root: drawer, threshold: [visibleThreshold, 1] }
  );
  observer.observe(sheet);

  openBtn.addEventListener("click", openDrawer);
  closeBtn.addEventListener("click", closeDrawer);
  drawer.addEventListener("click", (event) => {
    if (!sheet.contains(event.target)) closeDrawer();
  });
  drawer.addEventListener("cancel", (event) => {
    if (event.cancelable) {
      event.preventDefault();
      closeDrawer();
    }
  });
}
