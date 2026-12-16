"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const names = {gemini:"Gemini", openai:"OpenAI", anthropic:"Anthropic", openrouter:"OpenRouter"};
  const token = new URLSearchParams(location.hash.slice(1)).get("invite");
  if (token) {
    history.replaceState(null, "", location.pathname);
    $("invite").hidden = true;
    $("access").required = false;
  }
  let examples = [], index = 0, download = null, busy = false;
  function report(title, status, badge = "Run report") {
    $("headline").textContent = title;
    $("status").textContent = status;
    $("badge").textContent = badge;
    $("result").hidden = true;
    if (download) URL.revokeObjectURL(download);
    download = null;
  }
  function selectExample() {
    $("question").value = examples[index];
    $("count").textContent = "Example " + (index + 1) + " of " + examples.length;
  }
  $("example").onclick = () => {
    index = (index + 1) % examples.length;
    selectExample();
  };
  function configure() {
    const mode = $("provider").value, local = mode === "local", search = mode === "search";
    const cloud = !local && !search;
    $("cloud").hidden = !cloud;
    $("local").hidden = !local;
    $("ask").hidden = search;
    $("key").value = "";
    $("key").required = cloud;
    $("question").required = !search;
    $("hint").textContent = search
      ? "Uses 12 saved evaluations to propose up to 200 new designs. No API key or paid calls."
      : local ? "One small reader runs on the server CPU. It struggles with multi-step questions. No API key needed."
      : "This server receives your key and sends requests to the provider. Use only on a trusted machine. One question can incur multiple charges.";
    report("Ready to run", search ? "Press Start to train the predictor and generate candidates."
      : local ? "Press Start to run FLAN-T5 Small through Neuro-SAN. Compare its answer with the reference."
      : "Enter a key with access to the selected model. This runs one network on one question.");
  }
  $("provider").onchange = configure;
  function show(data, mode, question) {
    if (mode === "search") {
      const leaders = data.ranked ? data.tied + " at the highest predicted score" : "No reliable ranking";
      report(data.candidates + " new designs", leaders, "Search / predictions");
      $("answer").textContent = data.ranked ? "These designs still need live evaluation. Showing " + data.examples.length + " examples." : "Showing generation order.";
      $("reference").textContent = data.excluded.length ? "Excluded from ranking: " + data.excluded.join(", ") : "";
      $("details").textContent = data.examples.map(e => e.genome.slice(0,8) + "  /  " + e.agents + " agents  /  " +
        (e.prediction ?? "unranked")).join("\n");
    } else {
      const title = data.correct == null ? "No reference available" : data.correct ? (data.answer.trim().toLowerCase() === data.expected?.trim().toLowerCase() ? "Matched the reference" : "Passed with different wording") : "Missed the reference";
      report(title, data.network + "  /  " + data.model, mode === "local" ? "Local inference" : "Provider run / configured model");
      $("answer").textContent = data.answer;
      $("reference").textContent = data.expected ? "Reference answer: " + data.expected : "";
      $("details").textContent = data.documents ? "Retrieved: " + data.documents.join(", ") : "Provider usage reported by Neuro-SAN. Model metadata: " + (data.reported_models?.join(", ") || "unavailable");
    }
    $("stats").textContent = data.model_calls + (data.model_calls === 1 ? " call  /  " : " calls  /  ") +
      (data.tokens ? data.tokens + " tokens  /  " : "") + Number(data.seconds).toFixed(2) + " s";
    download = URL.createObjectURL(new Blob([JSON.stringify({...data, question}, null, 2)], {type:"application/json"}));
    $("save").href = download;
    $("result").hidden = false;
  }
  $("review").onsubmit = async event => {
    event.preventDefault();
    if (busy) return;
    const mode = $("provider").value, search = mode === "search", local = mode === "local";
    const question = search ? undefined : $("question").value.trim();
    if (!search && !question) return report("Question needed", "Enter a question first.");
    const width = $("width").value;
    const payload = search ? {} : local ? {question, width:width === "linked" ? width : Number(width)}
      : {question, provider:mode, network:$("network").value, key:$("key").value.trim()};
    $("key").value = "";
    const invite = token || $("access").value.trim();
    const controls = Array.from($("review").elements);
    busy = true;
    controls.forEach(c => c.disabled = true);
    report(search ? "Searching designs" : "Waiting for an answer", "Keep this page open.");
    let elapsed = 0;
    const timer = setInterval(() => $("run").textContent = "Running  /  " + (++elapsed) + " s", 1000);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 210000);
    try {
      const res = await fetch(search ? "/api/search" : local ? "/api/local" : "/ask", {
        method:"POST", headers:{"Content-Type":"application/json", Authorization:"Bearer " + invite},
        cache:"no-store", body:JSON.stringify(payload), signal:controller.signal
      });
      const data = await res.json();
      if (!res.ok) report("Run stopped", res.status === 401 ? "Check the invitation or reopen Start-ESP.cmd." : data.error);
      else show(data, mode, question);
    } catch {
      report("Connection interrupted", "Check the server before retrying. A provider may have processed the request.");
    } finally {
      clearTimeout(timeout);
      clearInterval(timer);
      controls.forEach(c => c.disabled = false);
      $("run").textContent = "Start";
      busy = false;
    }
  };
  async function load() {
    try {
      const response = await fetch("/api/reviewer-example", {cache:"no-store"});
      if (!response.ok) throw new Error();
      const info = await response.json();
      const add = (label, value) => $("provider").add(new Option(label, value));
      add("ESP search  /  No key", "search");
      if (info.local) add("Local reader  /  FLAN-T5 Small", "local");
      for (const [name, model] of Object.entries(info.providers)) add(names[name] + "  /  " + model, name);
      examples = info.examples;
      selectExample();
      configure();
      $("provider").disabled = $("run").disabled = false;
    } catch {
      report("Cannot load experiments", "Restart ESP and try again.");
    }
  }
  load();
})();
