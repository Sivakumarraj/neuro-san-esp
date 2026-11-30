"use strict";

const el = id => document.getElementById(id);
const models = {
  gemini: "Gemini 3.5 Flash-Lite",
  openai: "GPT-5.4 Mini",
  anthropic: "Claude Sonnet",
  openrouter: "OpenRouter free router"
};
const updateModel = () => {
  el("model").textContent = "Configured model: " + models[el("provider").value];
};
el("provider").addEventListener("change", updateModel);
updateModel();
el("example").onclick = async () => {
  const response = await fetch("/api/reviewer-example");
  if (!response.ok) return;
  el("question").value = (await response.json()).question;
  el("question").focus();
};
el("review").onsubmit = async event => {
  event.preventDefault();
  const submit = el("run");
  submit.disabled = true;
  el("result").hidden = true;
  el("status").textContent = "Running the selected network…";
  const body = JSON.stringify({
    provider: el("provider").value, network: el("network").value,
    question: el("question").value, key: el("key").value.trim()
  });
  el("key").value = "";
  try {
    const response = await fetch("/ask", {
      method: "POST",
      headers: {"Content-Type": "application/json", Authorization: "Bearer " + el("access").value.trim()},
      body,
      cache: "no-store"
    });
    const data = await response.json();
    if (!response.ok) {
      el("status").textContent = data.error || "The run did not complete.";
      return;
    }
    el("answer").textContent = data.answer;
    const facts = [data.model, `${data.tokens} tokens`, `${data.model_calls} model calls`, `${data.seconds} s`];
    if (data.expected) facts.push(`Expected ${data.expected} (${data.correct ? "correct" : "wrong"})`);
    el("metrics").textContent = facts.join(" · ");
    el("result").hidden = false;
    el("status").textContent = "Run complete.";
  } catch {
    el("status").textContent = "The page could not reach the demo server.";
  } finally {
    submit.disabled = false;
  }
};
