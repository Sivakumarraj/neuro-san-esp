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
  let exported = null;
  const pathsText = paths => paths.map(path => path.join(" → ")).join("\n");
  let examples = [], index = 0, download = null, busy = false;
  function report(title, status, badge = "Run report") {
    $("headline").textContent = title;
    $("status").textContent = status;
    $("badge").textContent = badge;
    $("result").hidden = true;
    $("export").hidden = true;
    if (exported) URL.revokeObjectURL(exported);
    exported = null;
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
    const pair = mode === "pair", qwen = mode === "qwen" || pair, cloud = !local && !search && !qwen;
    $("network").parentElement.hidden = pair;
    $("credential").hidden = !cloud;
    $("limit").required = cloud || qwen;
    $("cloud").hidden = local || search;
    $("local").hidden = !local;
    $("ask").hidden = search;
    $("key").value = "";
    $("key").required = cloud;
    $("question").required = !search;
    $("hint").textContent = search
      ? "Uses 12 saved evaluations to propose up to 200 new designs. No API key or paid calls."
      : local ? "One small reader runs on the server CPU. It struggles with multi-step questions. No API key needed."
      : pair ? "Run search, then test the first proposal and its parent locally. Each network gets its own attempt limit. Allow several minutes."
      : qwen ? "Local Qwen CPU test. No key required. Run search first to add candidate networks and their parents."
      : "The attempt limit counts ESP retries. SDK retries and charges may differ. This server receives your key and sends requests to the provider. Use only on a trusted machine. One question can incur multiple charges.";
    report("Ready to run", search ? "Press Start to train the predictor and generate candidates."
      : local ? "Press Start to run FLAN-T5 Small through Neuro-SAN. Compare its answer with the reference."
      : pair ? "Press Start to compare two networks on the same question with Qwen."
      : qwen ? "Choose a network. This small model can give wrong answers or fail to call tools."
      : "Enter a key with access to the selected model. This runs one network on one question.");
  }
  $("provider").onchange = configure;
  function show(data, mode, question) {
    if (mode === "search") {
      const menu = $("network");
      menu.length = 2;
      const parents = new Set();
      for (const e of data.examples) {
        menu.add(new Option(e.genome + " · " + e.mutation + " from " + e.parent.slice(0,8), e.genome));
        parents.add(e.parent);
      }
      for (const parent of parents) menu.add(new Option(parent + " · Parent", parent));
      if (data.examples.length) menu.value = data.examples[0].genome;
      const leaders = data.ranked ? data.tied + " at the highest predicted score" : "No reliable ranking";
      report(data.candidates + " new designs", leaders, "Search / predictions");
      $("answer").textContent = data.ranked ? "Choose a model in Experiment to run a design or its parent. Showing " + data.examples.length + " examples." : "Showing generation order.";
      $("reference").textContent = data.excluded.length ? "Excluded from ranking: " + data.excluded.join(", ") : "";
      $("details").textContent = data.examples.map(e => e.genome.slice(0,8) + "  /  " + e.agents + " agents  /  " +
        (e.prediction ?? "unranked")).join("\n");
    } else {
      const judged = data.benchmark_protocol ? data.benchmark_correct : data.correct;
      const title = judged == null ? "No reference available" :
        judged ? "Matched the reference" :
        data.benchmark_protocol && data.correct ? "Partial match only · strict check failed" : "Missed the reference";
      report(title, data.network + "  /  " + data.model, (mode === "local" || mode === "qwen" || mode === "pair") ? "Local inference" : "Provider run / configured model");
      $("answer").textContent = data.answer;
      $("reference").textContent = data.expected ? "Reference answer: " + data.expected : "";
      if (data.benchmark_protocol && judged != null) {
        $("reference").textContent += " · " + data.benchmark_protocol +
          " · Legacy check " + (data.correct ? "passed" : "failed");
      }
      $("details").textContent = data.documents ? "Retrieved: " + data.documents.join(", ") : "Provider usage reported by Neuro-SAN. Model metadata: " + (data.reported_models?.join(", ") || "unavailable");
    }
    if (data.hocon) {
      exported = URL.createObjectURL(new Blob([data.hocon], {type:"text/plain"}));
      $("export").href = exported;
      $("export").download = data.network + ".hocon";
      $("export").hidden = false;
      $("details").textContent += "\nSource: " + data.source_hash + "\nExecuted: " + data.genome_hash +
        "\nHOCON SHA-256: " + data.hocon_sha256 + "\nESP attempts: " + data.attempts + "/" + data.attempt_limit +
        "\nAgent paths\n" + (pathsText(data.trace) || "No paths reported");
    }
    $("stats").textContent = data.model_calls + (data.model_calls === 1 ? " call  /  " : " calls  /  ") +
      (data.tokens ? data.tokens + " tokens  /  " : "") + Number(data.seconds).toFixed(2) + " s";
    if (data.parent) {
      const base = data.parent;
      const verdict = data.correct == null || base.correct == null ? "Ungraded pair" :
        data.correct === base.correct ? (data.correct ? "Both passed" : "Both missed") :
        data.correct ? "Only the proposal passed" : "Only the parent passed";
      $("headline").textContent = verdict;
      $("status").textContent = "One question · " + data.proposal.mutation + " · " + data.tied + " tied for first";
      $("answer").textContent = "Proposal: " + data.answer + "\nParent: " + base.answer;
      $("stats").textContent = "Proposal: " + $("stats").textContent +
        " · Parent: " + base.model_calls + " calls / " + base.tokens + " tokens / " + base.seconds + " s";
      $("details").textContent += "\nParent: " + base.source_hash + "\n" + pathsText(base.trace);
      $("export").textContent = "Download proposal HOCON";
    } else $("export").textContent = "Download executed network";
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
    const pair = mode === "pair", qwen = mode === "qwen" || pair;
    const progress_id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2,"0")).join("");
    const payload = search ? {} : local ? {question, width:width === "linked" ? width : Number(width)}
      : {question, progress_id, attempt_limit:Number($("limit").value), network:$("network").value,
         ...(qwen ? {} : {provider:mode, key:$("key").value.trim()})};
    $("key").value = "";
    const invite = token || $("access").value.trim();
    const controls = Array.from($("review").elements);
    busy = true;
    controls.forEach(c => c.disabled = true);
    report(search ? "Searching designs" : "Waiting for an answer", "Keep this page open.");
    let elapsed = 0;
    const timer = setInterval(() => $("run").textContent = "Running  /  " + (++elapsed) + " s", 1000);
    const controller = new AbortController();
    const poll = local || search ? null : setInterval(async () => {
      try {
        const res = await fetch("/api/progress", {method:"POST", signal:controller.signal,
          headers:{"Content-Type":"application/json", Authorization:"Bearer " + invite},
          body:JSON.stringify({progress_id})});
        if (res.ok) {
          const {trace} = await res.json();
          if (trace.length && !controller.signal.aborted) $("status").textContent = pathsText(trace.slice(-1));
        }
      } catch { /* The main request owns the final status. */ }
    }, 2000);
    const timeout = setTimeout(() => controller.abort(), pair ? 480000 : 210000);
    async function post(path, body) {
      const res = await fetch(path, {
        method:"POST", headers:{"Content-Type":"application/json", Authorization:"Bearer " + invite},
        cache:"no-store", body:JSON.stringify(body), signal:controller.signal
      });
      const data = await res.json();
      if (!res.ok) {
        report("Run stopped", res.status === 401 ? "Check the invitation or reopen Start-ESP.cmd." : data.error);
        return null;
      }
      return data;
    }
    try {
      if (pair) {
        $("headline").textContent = "1 of 3 · Searching";
        const searchData = await post("/api/search", {});
        if (!searchData) return;
        const proposal = searchData.examples[0];
        if (!searchData.ranked || !proposal) return report("No ranked proposal", "No networks ran.");
        $("headline").textContent = "2 of 3 · Testing parent";
        const parent = await post("/api/candidate", {...payload, network:proposal.parent});
        if (!parent) return;
        $("headline").textContent = "3 of 3 · Testing proposal";
        $("status").textContent = "Parent completed. Waiting for the proposal.";
        const child = await post("/api/candidate", {...payload, network:proposal.genome});
        if (!child) return;
        if (child.inputs_sha256 !== parent.inputs_sha256 || child.hocon_sha256 === parent.hocon_sha256)
          return report("Invalid comparison", "Check the two network configurations.");
        show({...child, parent, proposal, tied:searchData.tied, seed:searchData.seed}, mode, question);
      } else {
        const path = search ? "/api/search" : local ? "/api/local" : qwen ? "/api/candidate" : "/ask";
        const data = await post(path, payload);
        if (data) show(data, mode, question);
      }
    } catch {
      report("Connection interrupted", "Check the server before retrying. A provider may have processed the request.");
    } finally {
      clearTimeout(timeout);
      clearInterval(poll);
      controller.abort();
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
      if (info.qwen) add("Search and compare  /  Local Qwen", "pair");
      if (info.qwen) add("Local networks  /  Qwen 0.5B", "qwen");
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
