/* CareerOS questionnaire logic: pure functions and data, no DOM access, unit-tested in tests/js. */
(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.CareerLogic = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const PARTS = Object.freeze({
    A: "Where you are",
    B: "What you want",
    C: "What you know",
    D: "Your limits",
  });
  const COURSE_KEY = { intermediate: "group", diploma: "branch", iti: "trade", degree: "degree", working: "degree" };
  const STATUS_LEVELS = ["intermediate", "diploma", "iti", "degree"];
  const WHAT_IF_FIELDS = ["study_years", "budget", "marks"];
  const DEFAULT_RATING = 3;

  function isLevel(levels) {
    return function (a) { return levels.indexOf(a.level) !== -1; };
  }

  /* The interview, in order. `when` hides questions that don't apply; `source` names the /api/meta list. */
  const QUESTIONS = Object.freeze([
    { id: "level", part: "A", type: "single", source: "levels", required: true,
      title: "Where are you in your studies right now?",
      help: "Pick the stage you are in today. If you are waiting for results, pick the course you just finished." },
    { id: "group", part: "A", type: "single", source: "inter_groups", required: true, when: isLevel(["intermediate"]),
      title: "Which Intermediate group are you in?",
      help: "Your group decides which degrees are open next, so this matters a lot." },
    { id: "branch", part: "A", type: "single", source: "diploma_branches", required: true, when: isLevel(["diploma"]),
      title: "Which diploma branch are you in?",
      help: "Diploma holders can join B.Tech directly in the 2nd year (lateral entry)." },
    { id: "trade", part: "A", type: "single", source: "iti_trades", required: true, when: isLevel(["iti"]),
      title: "Which ITI trade are you in?", help: "ITI can lead to a job, a diploma (2nd year) or Class 12." },
    { id: "degree", part: "A", type: "single", source: "degrees", required: true, when: isLevel(["degree", "working"]),
      title: "Which degree are you doing, or have you done?",
      help: "Pick the closest match. Many careers are open to graduates of any stream." },
    { id: "status", part: "A", type: "single", source: "statuses", required: true, when: isLevel(STATUS_LEVELS),
      title: "Are you still studying it, or have you finished?",
      help: "If you are still studying, your plan includes finishing it first." },
    { id: "marks", part: "A", type: "single", source: "marks", required: false,
      title: "Roughly what marks do you usually score?",
      help: "Only used to judge how tough competitive entrance exams may feel. You can skip this." },
    { id: "domains", part: "B", type: "multi", source: "domains", max: 4, required: false,
      title: "Which fields would you like to work in?",
      help: "Pick up to 4. Not sure yet? Pick the ones you are curious about, or skip and we will use your activities." },
    { id: "activities", part: "B", type: "multi", source: "activities", max: 5, min: 1, required: true,
      title: "What do you genuinely enjoy doing?",
      help: "Think of what you do without being told to. Pick 1 to 5. This tells us your working personality." },
    { id: "priorities", part: "B", type: "multi", source: "priorities", max: 3, required: false,
      title: "What matters most to you in a future job?", help: "Pick up to 3." },
    { id: "environments", part: "B", type: "multi", source: "environments", max: 2, required: false,
      title: "Where would you like to work on most days?", help: "Pick up to 2." },
    { id: "goal", part: "B", type: "text", required: false, maxLength: 300,
      title: "Do you already have a dream job or goal in mind?",
      help: "Optional. Write it in your own words, for example \"I want to work with animals\" or \"become a CA\"." },
    { id: "subjects", part: "C", type: "rating", source: "subjects",
      title: "How strong are you in these subjects?",
      help: "Be honest: 1 is weak, 5 is excellent. Leave a subject on 3 if you never studied it." },
    { id: "strengths", part: "C", type: "rating", source: "strengths",
      title: "How would you rate these personal strengths?", help: "1 is weak, 5 is excellent." },
    { id: "study_years", part: "D", type: "single", source: "study_years", required: true,
      title: "How many more years are you willing to study?",
      help: "Count from today. Longer routes such as MBBS are still shown, with a warning." },
    { id: "budget", part: "D", type: "single", source: "budgets", required: true,
      title: "What can your family spend on education?",
      help: "Government colleges and scholarships keep most routes affordable." },
  ]);

  function emptyAnswers() {
    return {
      level: "", group: "", branch: "", trade: "", degree: "", status: "", marks: "unknown",
      domains: [], activities: [], priorities: [], environments: [], goal: "",
      subjects: {}, strengths: {}, study_years: "long", budget: "medium",
    };
  }

  const DEMO_ANSWERS = Object.freeze({
    level: "intermediate", group: "inter_bipc", status: "studying", marks: "75_90",
    domains: ["health", "agri"], activities: ["helping", "experiments", "outdoors"],
    priorities: ["helping", "security"], environments: ["hospital", "outdoors"],
    goal: "I like biology and animals, but I am not sure if I can crack NEET.",
    subjects: { biology: 5, chemistry: 3, physics: 2, maths: 2, english: 4 },
    strengths: { empathy: 5, communication: 4, fitness: 3, problem_solving: 3 },
    study_years: "long", budget: "low",
  });

  function visibleQuestions(answers) {
    return QUESTIONS.filter(function (q) { return !q.when || q.when(answers); });
  }

  /** Error message for one question, or "" when the answer is acceptable. */
  function validateAnswer(question, answers) {
    const value = answers[question.id];
    if (question.type === "single") {
      return question.required && !value ? "Please choose one option to continue." : "";
    }
    if (question.type === "multi") {
      const list = value || [];
      if (question.min && list.length < question.min) return "Pick at least " + question.min + " to continue.";
      if (question.max && list.length > question.max) return "Pick at most " + question.max + ".";
      return "";
    }
    if (question.type === "text") {
      return (value || "").length > question.maxLength ? "Keep it under " + question.maxLength + " characters." : "";
    }
    return "";
  }

  /** Index of the first visible question that fails validation, or -1. */
  function firstInvalid(answers) {
    const list = visibleQuestions(answers);
    for (let i = 0; i < list.length; i += 1) {
      if (validateAnswer(list[i], answers)) return i;
    }
    return -1;
  }

  function progressPercent(index, total) {
    const safeTotal = Math.max(1, total);
    return Math.round((Math.min(Math.max(index, 0), safeTotal) / safeTotal) * 100);
  }

  function toggleChoice(list, value, max) {
    const current = (list || []).slice();
    const at = current.indexOf(value);
    if (at !== -1) {
      current.splice(at, 1);
      return { list: current, error: "" };
    }
    if (max && current.length >= max) return { list: current, error: "You can pick at most " + max + "." };
    current.push(value);
    return { list: current, error: "" };
  }

  function rating(answers, group, key) {
    const value = (answers[group] || {})[key];
    return Number.isInteger(value) && value >= 1 && value <= 5 ? value : DEFAULT_RATING;
  }

  /** The JSON body for /api/assess: only the fields that apply to this student. */
  function buildProfile(answers, meta) {
    const profile = {
      level: answers.level,
      marks: answers.marks || "unknown",
      domains: answers.domains.slice(),
      activities: answers.activities.slice(),
      priorities: answers.priorities.slice(),
      environments: answers.environments.slice(),
      study_years: answers.study_years,
      budget: answers.budget,
      goal: (answers.goal || "").trim(),
      skills: {},
    };
    const key = COURSE_KEY[answers.level];
    if (key) profile[key] = answers[key];
    if (STATUS_LEVELS.indexOf(answers.level) !== -1) profile.status = answers.status;
    ["subjects", "strengths"].forEach(function (group) {
      Object.keys((meta && meta[group]) || answers[group] || {}).forEach(function (skill) {
        profile.skills[skill] = rating(answers, group, skill);
      });
    });
    return profile;
  }

  function labelOf(meta, source, id) {
    return (meta && meta[source] && meta[source][id]) || id;
  }

  /** "What you told us" lines for the review screen, grouped by part. */
  function summarise(answers, meta) {
    const lines = [];
    visibleQuestions(answers).forEach(function (q) {
      let text;
      if (q.type === "single") text = answers[q.id] ? labelOf(meta, q.source, answers[q.id]) : "Not answered";
      if (q.type === "multi") {
        text = answers[q.id].length ? answers[q.id].map(function (v) { return labelOf(meta, q.source, v); }).join(", ")
          : "Skipped";
      }
      if (q.type === "text") text = answers.goal ? "“" + answers.goal + "”" : "No specific goal yet";
      if (q.type === "rating") {
        const strong = Object.keys((meta && meta[q.source]) || {}).filter(function (k) {
          return rating(answers, q.id, k) >= 4;
        });
        text = strong.length ? "Strong in " + strong.map(function (k) { return labelOf(meta, q.source, k); }).join(", ")
          : "No subject rated 4 or 5 yet";
      }
      lines.push({ id: q.id, part: q.part, title: q.title, text: text });
    });
    return lines;
  }

  function formatYears(years) {
    if (!years) return "Ready now";
    const rounded = Math.round(years * 10) / 10;
    return rounded + (rounded === 1 ? " year" : " years");
  }

  function scoreBand(score) {
    if (score >= 75) return "Strong fit";
    if (score >= 55) return "Good fit";
    return "Possible fit";
  }

  function confidenceLabel(level) {
    return {
      high: "Clear direction: your answers point strongly to these paths.",
      medium: "A few good directions: compare them below.",
      low: "Early days: answer a little more to sharpen this.",
    }[level] || "";
  }

  /** Only the what-if fields that differ from the current profile. */
  function changesFrom(profile, scenario) {
    const changes = {};
    WHAT_IF_FIELDS.forEach(function (field) {
      if (scenario[field] !== undefined && scenario[field] !== profile[field]) changes[field] = scenario[field];
    });
    return changes;
  }

  function trimHistory(history, maxItems) {
    return history.slice(Math.max(0, history.length - maxItems));
  }

  return {
    PARTS: PARTS,
    QUESTIONS: QUESTIONS,
    DEMO_ANSWERS: DEMO_ANSWERS,
    WHAT_IF_FIELDS: WHAT_IF_FIELDS,
    emptyAnswers: emptyAnswers,
    visibleQuestions: visibleQuestions,
    validateAnswer: validateAnswer,
    firstInvalid: firstInvalid,
    progressPercent: progressPercent,
    toggleChoice: toggleChoice,
    rating: rating,
    buildProfile: buildProfile,
    summarise: summarise,
    formatYears: formatYears,
    scoreBand: scoreBand,
    confidenceLabel: confidenceLabel,
    changesFrom: changesFrom,
    trimHistory: trimHistory,
  };
});
