import { apiRequest, getToken, saveSession } from "/js/api.js";

if (getToken()) {
  window.location.href = "/dashboard.html";
}

const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const loginForm = document.getElementById("panel-login");
const registerForm = document.getElementById("panel-register");
const errorBox = document.getElementById("auth-error");
const demoBtn = document.getElementById("demo-login-btn");

function showError(msg) {
  errorBox.textContent = msg;
  errorBox.hidden = false;
}

function clearError() {
  errorBox.textContent = "";
  errorBox.hidden = true;
}

function switchTab(mode) {
  clearError();
  const isLogin = mode === "login";
  tabLogin.setAttribute("aria-selected", String(isLogin));
  tabRegister.setAttribute("aria-selected", String(!isLogin));
  loginForm.hidden = !isLogin;
  registerForm.hidden = isLogin;
}

tabLogin.addEventListener("click", () => switchTab("login"));
tabRegister.addEventListener("click", () => switchTab("register"));

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();
  if (!loginForm.reportValidity()) return;

  const btn = document.getElementById("login-submit");
  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Signing in...";

  try {
    const data = await apiRequest("/api/auth/login", {
      method: "POST",
      skipAuthRedirect: true,
      body: JSON.stringify({
        email: document.getElementById("login-email").value.trim(),
        password: document.getElementById("login-password").value,
      }),
    });
    saveSession(data.access_token, data.user);
    window.location.href = "/dashboard.html";
  } catch (err) {
    showError(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = originalText;
  }
});

registerForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();
  if (!registerForm.reportValidity()) return;

  const btn = document.getElementById("reg-submit");
  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Creating account...";

  try {
    const data = await apiRequest("/api/auth/register", {
      method: "POST",
      skipAuthRedirect: true,
      body: JSON.stringify({
        full_name: document.getElementById("reg-name").value.trim(),
        email: document.getElementById("reg-email").value.trim(),
        password: document.getElementById("reg-password").value,
      }),
    });
    saveSession(data.access_token, data.user);
    window.location.href = "/dashboard.html";
  } catch (err) {
    showError(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = originalText;
  }
});

demoBtn.addEventListener("click", async () => {
  clearError();
  const originalText = demoBtn.textContent;
  demoBtn.disabled = true;
  demoBtn.textContent = "Opening Demo Workspace...";

  try {
    const data = await apiRequest("/api/auth/demo", {
      method: "POST",
      skipAuthRedirect: true,
    });
    saveSession(data.access_token, data.user);
    window.location.href = "/dashboard.html";
  } catch (err) {
    showError(err.message);
  } finally {
    demoBtn.disabled = false;
    demoBtn.textContent = originalText;
  }
});
