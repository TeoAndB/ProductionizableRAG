"use strict";
const form = document.getElementById("login-form");
const error = document.getElementById("error");
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  error.textContent = "";
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    const response = await fetch("/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.getElementById("username").value,
        password: document.getElementById("password").value,
      }),
    });
    if (response.status === 204) {
      window.location.replace("/");
      return;
    }
    const body = await response.json().catch(() => ({}));
    error.textContent = typeof body.detail === "string" ? body.detail : "Sign-in failed.";
  } catch {
    error.textContent = "The assistant cannot be reached.";
  } finally {
    button.disabled = false;
  }
});

// The running release (the git commit the deployer built), so each automatic deploy is visible here.
fetch("/api/v1/health/live")
  .then((r) => (r.ok ? r.json() : null))
  .then((live) => {
    if (live && live.release) document.getElementById("version").textContent = `Version ${live.release}`;
  })
  .catch(() => {});
