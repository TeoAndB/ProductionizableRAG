"use strict";
// Every text from the server is inserted with textContent (never innerHTML), so it can never run as code.
const messages = document.getElementById("messages");
const form = document.getElementById("ask-form");
const question = document.getElementById("question");

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (response.status === 401) {
    window.location.replace("/login");
    throw new Error("signed out");
  }
  return response;
}

function addQuestion(text) {
  messages.appendChild(el("div", "msg question", text));
}

function addAnswer(body) {
  const box = el("div", "msg answer " + body.answer_source);
  const labels = {
    documents: "From internal documents",
    general_knowledge: "General knowledge, not from internal documents",
    refused: "Refused",
  };
  box.appendChild(el("div", "source", labels[body.answer_source] || body.answer_source));
  box.appendChild(el("p", "text", body.answer));
  if (body.citations && body.citations.length) {
    const list = el("ol", "citations");
    for (const c of body.citations) {
      const pages = c.page_start === c.page_end ? `p. ${c.page_start}` : `pp. ${c.page_start}-${c.page_end}`;
      const item = el("li");
      item.value = c.n;
      item.appendChild(el("strong", "", `${c.document_title}, ${pages}`));
      item.appendChild(el("div", "snippet", c.snippet));
      list.appendChild(item);
    }
    box.appendChild(list);
  }
  const seconds = body.timings_ms && body.timings_ms.total ? (body.timings_ms.total / 1000).toFixed(1) : "?";
  box.appendChild(el("div", "meta", `${body.model_used || "-"} · ${seconds} s`));
  messages.appendChild(box);
}

function addError(text) {
  messages.appendChild(el("div", "msg error", text));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (text.length < 3) return;
  addQuestion(text);
  question.value = "";
  const button = form.querySelector("button");
  button.disabled = true;
  const waiting = el("div", "msg waiting", "Thinking…");
  messages.appendChild(waiting);
  waiting.scrollIntoView({ behavior: "smooth" });
  try {
    const response = await api("/api/v1/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: text }),
    });
    const body = await response.json().catch(() => ({}));
    if (response.ok) addAnswer(body);
    else addError(typeof body.detail === "string" ? body.detail : `Error ${response.status}`);
  } catch (err) {
    if (err.message !== "signed out") addError("The assistant cannot be reached.");
  } finally {
    waiting.remove();
    button.disabled = false;
    messages.lastElementChild.scrollIntoView({ behavior: "smooth" });
  }
});

question.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

document.getElementById("logout").addEventListener("click", async () => {
  await fetch("/logout", { method: "POST" });
  window.location.replace("/login");
});

(async () => {
  try {
    const me = await (await api("/api/v1/me")).json();
    document.getElementById("user").textContent = `${me.username} (${me.groups.join(", ")})`;
    const topics = await (await api("/api/v1/topics")).json();
    const list = document.getElementById("topics");
    for (const title of topics.documents) list.appendChild(el("li", "", title));
  } catch {
    /* the page still works without these */
  }
})();
