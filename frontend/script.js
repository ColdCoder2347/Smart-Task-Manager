/* Smart Task Analyzer – Updated for New Backend Response Format */

(() => {
  // ---------------- CONFIG ----------------
  const API_ANALYZE = "http://127.0.0.1:8000/api/tasks/analyze/";
  const API_SUGGEST = "http://127.0.0.1:8000/api/tasks/suggest/";

  // ---------------- DOM ----------------
  const $ = id => document.getElementById(id);

  const title = $("title"),
        due = $("due"),
        hours = $("hours"),
        importance = $("importance"),
        deps = $("deps"),
        bulk = $("bulk"),
        strategy = $("strategy");

  const btnAdd = $("btn-add"),
        btnClear = $("btn-clear"),
        btnAnalyze = $("btn-analyze"),
        btnSuggest = $("btn-suggest");

  const localList = $("local-list"),
        resultsNode = $("results"),
        statusNode = $("status"),
        formError = $("form-error");

  // ---------------- STATE ----------------
  let tasks = [];
  let nextId = 1;

  // ---------------- HELPERS ----------------
  const setStatus = msg => statusNode.textContent = msg || "";

  const showError = msg => {
    formError.classList.remove("hidden");
    formError.textContent = msg;
    setTimeout(() => formError.classList.add("hidden"), 3000);
  };

  const escapeHTML = s =>
    String(s).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));

  const parseDeps = raw =>
    raw.split(/[,\s]+/)
       .map(x => +x.trim())
       .filter(x => !isNaN(x));

  // ---------------- VALIDATION ----------------
  const validate = t => {
    if (!t.title.trim()) return "Task title required";
    if (t.importance < 1 || t.importance > 10) return "Importance must be 1–10";
    if (t.estimated_hours < 0) return "Hours cannot be negative";
    return null;
  };

  // ---------------- RENDER LOCAL TASKS ----------------
  function renderLocal() {
    if (!tasks.length) {
      localList.innerHTML = `<div class="empty-state">No tasks added.</div>`;
      return;
    }

    localList.innerHTML = tasks.map(t => `
      <div class="task-item">
        <div class="task-title">${escapeHTML(t.title)} (#${t.id})</div>
        <div class="task-meta">
          <span>Due: ${t.due_date || "None"}</span>
          <span>${t.estimated_hours}h</span>
          <span>Importance: ${t.importance}</span>
          <span>Deps: ${t.dependencies.join(", ") || "None"}</span>
        </div>
      </div>
    `).join("");
  }

  // ---------------- STRATEGY SORT ----------------
  function sortResults(results) {
    const strat = strategy.value;

    if (strat === "fast")
      return results.sort((a, b) => a.task.estimated_hours - b.task.estimated_hours);

    if (strat === "impact")
      return results.sort((a, b) => b.task.importance - a.task.importance);

    if (strat === "deadline") {
      const t = d => d ? new Date(d).getTime() : Infinity;
      return results.sort((a, b) => t(a.task.due_date) - t(b.task.due_date));
    }

    // NEW SCORING (Option B)
    return results.sort((a, b) => b.scores.final_score - a.scores.final_score);
  }

  // ---------------- RENDER RESULTS ----------------
  function renderResults(results) {
    if (!Array.isArray(results)) {
      resultsNode.innerHTML = `<div class="empty-state">No data.</div>`;
      return;
    }

    const sorted = sortResults(results);

    resultsNode.innerHTML = sorted.map(r => `
      <div class="task-item">
        <div class="task-title">${escapeHTML(r.task.title)} (#${r.task.id})</div>

        <div class="task-meta">
          <span><strong>Final:</strong> ${r.scores.final_score}</span>
          <span><strong>Imp:</strong> ${r.scores.importance}</span>
          <span><strong>Urg:</strong> ${r.scores.urgency}</span>
          <span><strong>Cmpx:</strong> ${r.scores.complexity}</span>
          <span><strong>Deps:</strong> ${r.scores.dependency_penalty}</span>
        </div>

        <div class="task-meta">
          <span><strong>Eisenhower:</strong> ${r.eisenhower}</span>
          <span><strong>Adjusted:</strong> ${r.deadline_adjusted || "N/A"}</span>
        </div>

        <div class="explain">${escapeHTML(r.explanation)}</div>
      </div>
    `).join("");

    setStatus(`Showing ${results.length} results.`);
  }

  // ---------------- NETWORK ----------------
  async function postJSON(url, body) {
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(body)
      });

      const data = await res.json();

      if (!res.ok) {
        showError(data.error || "Server error");
        return null;
      }

      return data;

    } catch (err) {
      showError("Network error");
      return null;
    }
  }

  async function getJSON(url) {
    try {
      const res = await fetch(url);
      const data = await res.json();

      if (!res.ok) {
        showError(data.error || "Server error");
        return null;
      }

      return data;

    } catch {
      showError("Network error");
      return null;
    }
  }

  // ---------------- EVENT HANDLERS ----------------
  btnAdd.onclick = () => {
    const t = {
      id: nextId++,
      title: title.value,
      due_date: due.value || null,
      estimated_hours: Number(hours.value),
      importance: Number(importance.value),
      dependencies: parseDeps(deps.value)
    };

    const err = validate(t);
    if (err) return showError(err);

    tasks.push(t);
    renderLocal();

    title.value = due.value = hours.value = importance.value = deps.value = "";
  };

  btnClear.onclick = () => {
    title.value = due.value = hours.value = importance.value = deps.value = "";
    setStatus("Cleared");
  };

  btnAnalyze.onclick = async () => {
    let payload = tasks;

    if (bulk.value.trim()) {
      try {
        payload = JSON.parse(bulk.value);
      } catch {
        return showError("Invalid JSON");
      }
    }

    const data = await postJSON(API_ANALYZE, payload);
    if (data) renderResults(data);
  };

  btnSuggest.onclick = async () => {
    const data = await getJSON(API_SUGGEST);
    if (data) renderResults(data);
  };

  // INIT
  renderLocal();
  setStatus("Ready");
})();
