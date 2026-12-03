/* CareerOS front-end controller.
 * Security: renders with textContent / DOM nodes only, never by parsing HTML strings.
 * Data: answers live in localStorage on this device; the server keeps nothing. */
(function () {
  "use strict";

  const L = window.CareerLogic;
  const STORAGE_KEY = "careeros.answers.v3";
  const MAX_HISTORY = 12;
  const SECTIONS = ["intro", "interview", "review", "loading", "results", "error-panel"];
  const RATING_WORDS = { 1: "Weak", 2: "Below average", 3: "Average", 4: "Good", 5: "Excellent" };

  const state = {
    meta: null,
    answers: L.emptyAnswers(),
    index: 0,
    returnToReview: false,
    profile: null,
    result: null,
    history: [],
  };

  // ------------------------------------------------------------------ helpers
  const $ = (id) => document.getElementById(id);

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([key, value]) => {
      if (value === undefined || value === null || value === false) return;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else node.setAttribute(key, value === true ? "" : String(value));
    });
    (children || []).forEach((child) => {
      if (child !== null && child !== undefined) {
        node.append(typeof child === "string" ? document.createTextNode(child) : child);
      }
    });
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
    return node;
  }

  function show(id) {
    SECTIONS.forEach((s) => { $(s).hidden = s !== id; });
    window.scrollTo(0, 0);
  }

  async function api(path, body) {
    const options = body === undefined ? {} : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    };
    const response = await fetch(path, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = Array.isArray(data.details) ? data.details.join(" ") : "";
      throw new Error(detail || data.error || `Request failed (${response.status}).`);
    }
    return data;
  }

  function showGlobalError(message) {
    $("global-error").textContent = message;
    show("error-panel");
  }

  // ------------------------------------------------------------------ storage
  function save() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.answers));
    } catch (err) { /* storage may be disabled; the app still works */ }
  }

  function load() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (!raw || typeof raw !== "object") return null;
      const answers = L.emptyAnswers();
      Object.keys(answers).forEach((key) => {
        if (raw[key] !== undefined && typeof raw[key] === typeof answers[key]) answers[key] = raw[key];
      });
      return answers;
    } catch (err) {
      return null;
    }
  }

  function options(source) {
    return Object.entries((state.meta && state.meta[source]) || {});
  }

  // ------------------------------------------------------------------ interview
  function currentQuestions() {
    return L.visibleQuestions(state.answers);
  }

  function renderParts(list) {
    const current = list[state.index] ? list[state.index].part : "D";
    const parts = clear($("parts-list"));
    Object.entries(L.PARTS).forEach(([letter, name]) => {
      const done = letter < current;
      parts.append(el("li", { class: done ? "done" : letter === current ? "current" : "", "aria-current": letter === current ? "step" : null }, [
        el("span", { class: "letter", text: letter }),
        el("span", { text: name }),
      ]));
    });
    const pct = L.progressPercent(state.index, list.length);
    $("progress").setAttribute("aria-valuenow", String(pct));
    $("progress-fill").style.width = `${pct}%`;
    $("progress-text").textContent = `Question ${state.index + 1} of ${list.length}`;
  }

  function choiceInput(question, id, label, type) {
    const value = state.answers[question.id];
    const checked = type === "radio" ? value === id : value.indexOf(id) !== -1;
    const input = el("input", { type: type, name: question.id, value: id, checked: checked });
    input.addEventListener("change", () => onChoice(question, id, input));
    return el("label", { class: "choice" }, [input, el("span", { text: label })]);
  }

  function onChoice(question, id, input) {
    $("question-error").textContent = "";
    if (question.type === "single") {
      state.answers[question.id] = id;
    } else {
      const result = L.toggleChoice(state.answers[question.id], id, question.max);
      if (result.error) {
        input.checked = false;
        $("question-error").textContent = result.error;
      }
      state.answers[question.id] = result.list;
      updateCount(question);
    }
    save();
  }

  function updateCount(question) {
    const count = $("q-count");
    if (count) count.textContent = `${state.answers[question.id].length} of up to ${question.max} chosen`;
  }

  function questionTitle(question) {
    if (question.id === "degree" && state.answers.level === "working") return "Which degree did you complete?";
    return question.title;
  }

  function renderChoices(question, body) {
    const type = question.type === "single" ? "radio" : "checkbox";
    const group = el("fieldset", { "aria-labelledby": "q-title", "aria-describedby": "q-help" });
    if (question.max) group.append(el("p", { class: "q-count", id: "q-count" }));
    group.append(el("div", { class: "choices" }, options(question.source).map(([id, label]) => choiceInput(question, id, label, type))));
    body.append(group);
    if (question.max) updateCount(question);
  }

  function renderText(question, body) {
    const input = el("textarea", {
      id: "goal-input", class: "text-answer", maxlength: question.maxLength,
      "aria-labelledby": "q-title", "aria-describedby": "q-help goal-count",
    });
    input.value = state.answers.goal;
    const count = el("p", { class: "char-count", id: "goal-count" });
    const update = () => { count.textContent = `${input.value.length} / ${question.maxLength}`; };
    input.addEventListener("input", () => { state.answers.goal = input.value; update(); save(); });
    update();
    body.append(input, count);
  }

  function renderRatings(question, body) {
    const rows = options(question.source).map(([key, label]) => {
      const current = L.rating(state.answers, question.id, key);
      const word = el("p", { class: "rating-word", id: `word-${key}`, text: RATING_WORDS[current] });
      const scale = el("div", { class: "rating-scale" }, [1, 2, 3, 4, 5].map((n) => {
        const input = el("input", { type: "radio", name: `${question.id}-${key}`, value: n, checked: n === current,
          "aria-label": `${label}: ${n}, ${RATING_WORDS[n]}` });
        input.addEventListener("change", () => {
          state.answers[question.id] = Object.assign({}, state.answers[question.id], { [key]: n });
          word.textContent = RATING_WORDS[n];
          save();
        });
        return el("label", {}, [input, el("span", { text: String(n), "aria-hidden": "true" })]);
      }));
      return el("fieldset", { class: "rating-row", "aria-describedby": `word-${key}` }, [
        el("legend", { text: label }), scale, word,
      ]);
    });
    body.append(el("p", { class: "rating-key", text: "1 = weak · 3 = average · 5 = excellent" }),
      el("div", { class: "ratings", role: "group", "aria-labelledby": "q-title" }, rows));
  }

  function renderQuestion(focus) {
    const list = currentQuestions();
    state.index = Math.min(Math.max(state.index, 0), list.length - 1);
    const question = list[state.index];
    renderParts(list);
    $("question-part").textContent = `Part ${question.part} · ${L.PARTS[question.part]}`;
    $("question-error").textContent = "";

    const body = clear($("question-body"));
    body.append(el("h2", { class: "q-title", id: "q-title", tabindex: "-1", text: questionTitle(question) }),
      el("p", { class: "q-help", id: "q-help", text: question.help }));
    if (question.type === "text") renderText(question, body);
    else if (question.type === "rating") renderRatings(question, body);
    else renderChoices(question, body);

    $("skip-btn").hidden = question.required !== false || question.type === "rating";
    const last = state.index === list.length - 1;
    $("next-btn").textContent = state.returnToReview ? "Save and review" : last ? "Review my answers" : "Continue";
    if (focus) $("q-title").focus();
  }

  function startInterview(index) {
    state.index = index || 0;
    show("interview");
    renderQuestion(true);
  }

  function next(skip) {
    const list = currentQuestions();
    const question = list[state.index];
    if (skip) {
      if (question.type === "multi") state.answers[question.id] = [];
      if (question.type === "text") state.answers.goal = "";
      if (question.id === "marks") state.answers.marks = "unknown";
      save();
    }
    const error = L.validateAnswer(question, state.answers);
    if (error) {
      $("question-error").textContent = error;
      return;
    }
    if (state.returnToReview && L.firstInvalid(state.answers) === -1) {
      showReview();
      return;
    }
    if (state.index >= list.length - 1) {
      showReview();
      return;
    }
    state.index += 1;
    renderQuestion(true);
  }

  function back() {
    if (state.index === 0) {
      show("intro");
      return;
    }
    state.index -= 1;
    renderQuestion(true);
  }

  // ------------------------------------------------------------------ review
  function showReview() {
    const invalid = L.firstInvalid(state.answers);
    if (invalid !== -1) {
      startInterview(invalid);
      return;
    }
    state.returnToReview = false;
    const list = clear($("review-list"));
    let part = "";
    L.summarise(state.answers, state.meta).forEach((line, index) => {
      if (line.part !== part) {
        part = line.part;
        list.append(el("h3", { class: "review-part", text: `Part ${part} · ${L.PARTS[part]}` }));
      }
      const edit = el("button", { type: "button", class: "btn btn-link", text: "Edit",
        "aria-label": `Edit: ${line.title}` });
      edit.addEventListener("click", () => {
        state.returnToReview = true;
        startInterview(index);
      });
      list.append(el("div", { class: "review-row" }, [
        el("p", { class: "q", text: line.title }), el("p", { class: "a", text: line.text }), edit,
      ]));
    });
    show("review");
    $("review-title").focus();
  }

  // ------------------------------------------------------------------ results
  async function buildPlan() {
    const profile = L.buildProfile(state.answers, state.meta);
    show("loading");
    try {
      const result = await api("/api/assess", profile);
      state.profile = profile;
      state.result = result;
      state.history = [];
      renderResults(result);
      show("results");
      $("results-title").focus();
    } catch (err) {
      showGlobalError(`Could not build your plan: ${err.message}`);
    }
  }

  function renderSummary(result) {
    const s = result.profile_summary;
    const rows = [
      ["You are", s.stage],
      ["How you like to work", s.personality ? `${s.personality} (${s.personality_code})` : "Not enough answers yet"],
      ["Strongest at", s.strengths.join(", ")],
      ["Fields you chose", s.fields.length ? s.fields.join(", ") : "Open to all fields"],
      ["Your limits", s.limits],
    ];
    clear($("profile-summary")).append(...rows.flatMap(([k, v]) => [
      el("div", {}, [el("dt", { text: k }), el("dd", { text: v })]),
    ]));
    $("confidence").textContent = L.confidenceLabel(result.confidence);
    $("summary-text").textContent = result.summary;
    const badge = $("ai-badge");
    badge.textContent = result.ai_powered ? "Written by Gemini" : "Offline summary";
    badge.className = result.ai_powered ? "tag ai" : "tag";

    const notes = clear($("goal-notes"));
    (result.goal_check || []).forEach((note) => {
      const alt = note.alternatives.length ? ` Closest options open to you: ${note.alternatives.join(", ")}.` : "";
      notes.append(el("div", { class: "callout", role: "note" }, [
        el("strong", { text: `About your goal: ${note.title}` }), `${note.message}${alt}`,
      ]));
    });
  }

  function renderOptions(result) {
    $("options-heading").textContent = `Your options after ${result.profile_summary.stage.replace(" (studying)", "")}`;
    clear($("next-options")).append(...result.next_options.map((o) => el("li", {}, [
      el("p", { class: "option-name", text: o.name }),
      el("p", { class: "option-meta", text: [o.years ? L.formatYears(o.years) : "", o.entrance].filter(Boolean).join(" · ") || "No course needed" }),
      el("p", { class: "option-meta", text: "Leads to" }),
      el("ul", { class: "option-leads" }, o.leads_to.slice(0, 4).map((t) => el("li", { text: t }))),
    ])));
  }

  function list(className, items, empty) {
    if (!items.length) return el("p", { class: "block-help", text: empty });
    return el("ul", { class: className }, items.map((t) => el("li", { text: t })));
  }

  function scoreBlock(match) {
    const fill = el("span");
    fill.style.width = `${Math.max(0, Math.min(100, match.score))}%`;
    return el("div", { class: "score" }, [
      el("p", { class: "score-num" }, [String(match.score), el("small", { text: " / 100" })]),
      el("p", { class: "score-band", text: L.scoreBand(match.score) }),
      el("div", { class: "score-bar", "aria-hidden": "true" }, [fill]),
    ]);
  }

  function planBlock(match, open) {
    const plan = match.plan;
    const route = plan.route.length ? plan.route.join(" → ") : "no further course needed";
    return el("details", { class: "plan", open: open }, [
      el("summary", { text: `Your plan, year by year (${route})` }),
      el("ol", { class: "timeline" }, plan.steps.map((s) => el("li", { class: `k-${s.kind}` }, [
        el("p", { class: "t-when", text: s.when }),
        el("p", { class: "t-title", text: s.title }),
        el("p", { class: "t-detail", text: s.detail }),
      ]))),
      el("p", {}, [el("strong", { text: "Try it this week: " }), plan.try_it]),
    ]);
  }

  function matchCard(match, index) {
    const field = el("p", { class: "match-field" }, [match.domain_label]);
    if (match.named_in_goal) field.append(el("span", { class: "tag goal", text: "Your goal" }));
    const gaps = match.skill_gaps.map((g) => `${g.label}: ${g.have} → ${g.need}`);
    return el("article", { class: index === 0 ? "match first" : "match", "aria-labelledby": `m-${match.id}` }, [
      el("div", { class: "match-top" }, [
        el("span", { class: "rank", "aria-hidden": "true", text: String(index + 1) }),
        el("div", {}, [el("h4", { class: "match-title", id: `m-${match.id}`, text: `${index + 1}. ${match.title}` }), field]),
        scoreBlock(match),
      ]),
      el("dl", { class: "facts" }, [
        ["Study from now", L.formatYears(match.plan.total_years)],
        ["First job", match.entry_role],
        ["Starting pay (indicative)", match.salary_band],
        ["Entrance exams", match.plan.exams.join("; ") || "None: merit-based admission"],
      ].map(([k, v]) => el("div", {}, [el("dt", { text: k }), el("dd", { text: v })]))),
      el("div", { class: "match-cols" }, [
        el("div", {}, [el("h5", { text: "Why it fits you" }), list("reasons", match.reasons, "")]),
        el("div", {}, [
          el("h5", { text: "Watch out for" }), list("caveats", match.caveats, "Nothing major for your profile."),
          el("h5", { text: "Skills to build" }), list("gaps", gaps, "You already meet the core levels."),
        ]),
      ]),
      planBlock(match, index === 0),
    ]);
  }

  function renderFields(result) {
    clear($("by-field")).append(...result.by_field.map((f) => el("div", { class: "field-col" }, [
      el("h4", { text: f.label }),
      f.careers.length
        ? el("ol", {}, f.careers.map((c) => el("li", { text: `${c.title} (${c.score})` })))
        : el("p", { class: "empty", text: "No route is open to this field from your current course." }),
    ])));
  }

  function fillSelect(id, source, value) {
    const select = clear($(id));
    options(source).forEach(([key, label]) => select.append(el("option", { value: key, text: label, selected: key === value })));
  }

  function renderResults(result) {
    renderSummary(result);
    const ok = result.status === "ok";
    ["options-title", "matches-title", "fields-title", "whatif-title", "chat-title"].forEach((id) => {
      $(id).closest("section").hidden = !ok;
    });
    const follow = result.follow_up_questions || [];
    $("sharpen-block").hidden = !follow.length;
    clear($("follow-ups")).append(...follow.map((q) => el("li", { text: q })));
    if (!ok) return;

    renderOptions(result);
    clear($("matches")).append(...result.matches.map(matchCard));
    renderFields(result);
    fillSelect("wi-study_years", "study_years", state.profile.study_years);
    fillSelect("wi-budget", "budgets", state.profile.budget);
    fillSelect("wi-marks", "marks", state.profile.marks);
    clear($("whatif-result"));
    clear($("chat-log"));
    clear($("suggestions")).append(...result.suggested_questions.map((q) => {
      const b = el("button", { type: "button", text: q });
      b.addEventListener("click", () => ask(q));
      return b;
    }));
  }

  // ------------------------------------------------------------------ what-if
  async function whatIf(event) {
    event.preventDefault();
    const out = clear($("whatif-result"));
    const scenario = Object.assign({}, state.profile, {
      study_years: $("wi-study_years").value, budget: $("wi-budget").value, marks: $("wi-marks").value,
    });
    const changes = L.changesFrom(state.profile, scenario);
    if (!Object.keys(changes).length) {
      out.append(el("p", { text: "Change at least one value to compare." }));
      return;
    }
    try {
      const data = await api("/api/what-if", { profile: state.profile, changes: changes });
      const rows = data.rows.map((r) => {
        const diff = r.score_after - r.score_before;
        return el("tr", {}, [
          el("td", { text: r.title }),
          el("td", { text: `${r.score_before} → ${r.score_after}`, class: diff > 0 ? "up" : diff < 0 ? "down" : "" }),
          el("td", { text: `${L.formatYears(r.years_before)} → ${r.years_after === null ? "not open" : L.formatYears(r.years_after)}` }),
        ]);
      });
      out.append(el("p", { class: "insight", text: data.insight }),
        el("table", {}, [
          el("thead", {}, [el("tr", {}, ["Career", "Fit score", "Study time"].map((h) => el("th", { scope: "col", text: h })))]),
          el("tbody", {}, rows),
        ]));
      if (data.new_entries.length) {
        out.append(el("p", { text: `New in your top 3: ${data.new_entries.map((n) => `${n.title} (${n.score})`).join(", ")}.` }));
      }
    } catch (err) {
      out.append(el("p", { class: "error", text: err.message }));
    }
  }

  // ------------------------------------------------------------------ chat
  function addMessage(role, text) {
    const node = el("div", { class: `msg ${role === "user" ? "user" : "bot"}` }, [
      el("span", { class: "who", text: role === "user" ? "You" : "Counsellor" }), text,
    ]);
    $("chat-log").append(node);
    return node;
  }

  async function ask(message) {
    const text = (message || "").trim();
    if (!text) return;
    const input = $("chat-input");
    const form = $("chat-form");
    input.value = "";
    addMessage("user", text);
    const pending = addMessage("assistant", "Thinking…");
    form.querySelector("button").disabled = true;
    try {
      const data = await api("/api/chat", {
        profile: state.profile, message: text, history: L.trimHistory(state.history, MAX_HISTORY),
      });
      pending.lastChild.textContent = data.reply;
      state.history.push({ role: "user", text: text }, { role: "assistant", text: data.reply });
    } catch (err) {
      pending.lastChild.textContent = `Sorry, that failed: ${err.message}`;
    } finally {
      form.querySelector("button").disabled = false;
      input.focus();
    }
  }

  // ------------------------------------------------------------------ boot
  function restart() {
    try { localStorage.removeItem(STORAGE_KEY); } catch (err) { /* ignore */ }
    state.answers = L.emptyAnswers();
    state.returnToReview = false;
    $("resume-btn").hidden = true;
    show("intro");
  }

  function loadDemo() {
    state.answers = Object.assign(L.emptyAnswers(), JSON.parse(JSON.stringify(L.DEMO_ANSWERS)));
    save();
    showReview();
  }

  function bind() {
    $("start-btn").addEventListener("click", () => {
      state.answers = L.emptyAnswers();
      state.returnToReview = false;
      startInterview(0);
    });
    $("demo-btn").addEventListener("click", loadDemo);
    $("resume-btn").addEventListener("click", showReview);
    $("question-form").addEventListener("submit", (e) => { e.preventDefault(); next(false); });
    $("skip-btn").addEventListener("click", () => next(true));
    $("back-btn").addEventListener("click", back);
    $("review-back-btn").addEventListener("click", () => startInterview(currentQuestions().length - 1));
    $("build-btn").addEventListener("click", buildPlan);
    $("edit-btn").addEventListener("click", showReview);
    $("print-btn").addEventListener("click", () => window.print());
    $("restart-btn").addEventListener("click", restart);
    $("whatif-form").addEventListener("submit", whatIf);
    $("chat-form").addEventListener("submit", (e) => { e.preventDefault(); ask($("chat-input").value); });
  }

  async function boot() {
    bind();
    try {
      const [meta, health] = await Promise.all([api("/api/meta"), api("/api/health").catch(() => null)]);
      state.meta = meta;
      const status = $("ai-status");
      status.textContent = health && health.ai_enabled ? "Gemini counsellor on" : "Offline counsellor";
      status.classList.toggle("on", Boolean(health && health.ai_enabled));
    } catch (err) {
      showGlobalError("CareerOS could not load its question list. Please refresh the page.");
      return;
    }
    const saved = load();
    if (saved && saved.level) {
      state.answers = saved;
      $("resume-btn").hidden = false;
    }
    if (new URLSearchParams(window.location.search).has("demo")) loadDemo();
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
