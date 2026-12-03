/* Unit tests for static/logic.js.
 * Runs with Node (`node tests/js/logic.test.js`) or macOS JavaScriptCore (`jsc tests/js/logic.test.js`),
 * from the repository root. No dependencies. */
"use strict";

const isNode = typeof require === "function" && typeof module !== "undefined";
const L = isNode ? require("../../static/logic.js") : (load("static/logic.js"), globalThis.CareerLogic);
const out = isNode ? console.log : print;

let passed = 0;
const failures = [];

function test(name, fn) {
  try {
    fn();
    passed += 1;
  } catch (err) {
    failures.push(`${name}: ${err.message}`);
  }
}

function eq(actual, expected, msg) {
  const a = JSON.stringify(actual);
  const e = JSON.stringify(expected);
  if (a !== e) throw new Error(`${msg || "values differ"}: expected ${e}, got ${a}`);
}

function ok(value, msg) {
  if (!value) throw new Error(msg || "expected truthy");
}

const meta = {
  levels: { class10: "Class 10", intermediate: "Intermediate", degree: "Degree", working: "Working" },
  inter_groups: { inter_bipc: "BiPC", inter_mpc: "MPC" },
  degrees: { bcom: "B.Com" },
  statuses: { studying: "Studying", completed: "Completed" },
  marks: { unknown: "Prefer not to say" },
  domains: { health: "Medicine", agri: "Agriculture" },
  activities: { helping: "Helping" },
  priorities: {}, environments: {},
  subjects: { biology: "Biology", maths: "Maths" },
  strengths: { empathy: "Empathy" },
  study_years: { long: "6+ years" }, budgets: { medium: "Medium" },
};

function answers(extra) {
  return Object.assign(L.emptyAnswers(), extra || {});
}

test("questions branch on the student's level", () => {
  const ids = (a) => L.visibleQuestions(a).map((q) => q.id);
  const class10 = ids(answers({ level: "class10" }));
  ok(class10.indexOf("group") === -1 && class10.indexOf("status") === -1, "class 10 has no course questions");
  const inter = ids(answers({ level: "intermediate" }));
  ok(inter.indexOf("group") !== -1 && inter.indexOf("status") !== -1);
  const working = ids(answers({ level: "working" }));
  ok(working.indexOf("degree") !== -1 && working.indexOf("status") === -1, "working asks degree only");
  eq(ids(answers({ level: "iti" })).indexOf("trade") !== -1, true);
});

test("every part A-D is asked", () => {
  const parts = L.visibleQuestions(answers({ level: "degree" })).map((q) => q.part);
  eq(Array.from(new Set(parts)), ["A", "B", "C", "D"]);
});

test("validateAnswer enforces required, min and max", () => {
  const level = L.QUESTIONS.find((q) => q.id === "level");
  const acts = L.QUESTIONS.find((q) => q.id === "activities");
  const goal = L.QUESTIONS.find((q) => q.id === "goal");
  ok(L.validateAnswer(level, answers()).length > 0);
  eq(L.validateAnswer(level, answers({ level: "class10" })), "");
  ok(L.validateAnswer(acts, answers()).includes("at least"));
  ok(L.validateAnswer(acts, answers({ activities: ["a", "b", "c", "d", "e", "f"] })).includes("at most"));
  ok(L.validateAnswer(goal, answers({ goal: "x".repeat(301) })).length > 0);
});

test("firstInvalid points at the earliest unanswered question", () => {
  eq(L.firstInvalid(answers()), 0);
  const a = answers({ level: "intermediate", status: "studying", activities: ["helping"] });
  eq(L.visibleQuestions(a)[L.firstInvalid(a)].id, "group");
  eq(L.firstInvalid(Object.assign(a, { group: "inter_bipc" })), -1);
});

test("toggleChoice adds, removes and caps", () => {
  eq(L.toggleChoice(["a"], "b", 2).list, ["a", "b"]);
  eq(L.toggleChoice(["a", "b"], "a", 2).list, ["b"]);
  const capped = L.toggleChoice(["a", "b"], "c", 2);
  eq(capped.list, ["a", "b"]);
  ok(capped.error.includes("at most 2"));
});

test("buildProfile sends only fields for this level, with every rating", () => {
  const a = answers({ level: "intermediate", group: "inter_bipc", degree: "bcom", status: "studying",
    activities: ["helping"], subjects: { biology: 5 } });
  const p = L.buildProfile(a, meta);
  eq(p.group, "inter_bipc");
  eq(p.degree, undefined);
  eq(p.status, "studying");
  eq(p.skills, { biology: 5, maths: 3, empathy: 3 });
  const working = L.buildProfile(answers({ level: "working", degree: "bcom", status: "studying" }), meta);
  eq([working.degree, working.status], ["bcom", undefined]);
});

test("rating falls back to 3 for missing or invalid values", () => {
  eq(L.rating(answers({ subjects: { maths: 9 } }), "subjects", "maths"), 3);
  eq(L.rating(answers({ subjects: { maths: 4 } }), "subjects", "maths"), 4);
});

test("summarise describes every visible answer", () => {
  const a = answers({ level: "intermediate", group: "inter_bipc", status: "studying", domains: ["health"],
    activities: ["helping"], subjects: { biology: 5 }, goal: "vet" });
  const lines = L.summarise(a, meta);
  const byId = Object.fromEntries(lines.map((l) => [l.id, l.text]));
  eq(byId.group, "BiPC");
  eq(byId.domains, "Medicine");
  eq(byId.priorities, "Skipped");
  eq(byId.goal, "“vet”");
  eq(byId.subjects, "Strong in Biology");
  eq(byId.strengths, "No subject rated 4 or 5 yet");
});

test("demo answers are complete and valid", () => {
  eq(L.firstInvalid(Object.assign(L.emptyAnswers(), L.DEMO_ANSWERS)), -1);
});

test("progressPercent clamps", () => {
  eq(L.progressPercent(0, 10), 0);
  eq(L.progressPercent(5, 10), 50);
  eq(L.progressPercent(20, 10), 100);
  eq(L.progressPercent(1, 0), 100);
});

test("formatYears, scoreBand and confidenceLabel", () => {
  eq(L.formatYears(0), "Ready now");
  eq(L.formatYears(1), "1 year");
  eq(L.formatYears(5.5), "5.5 years");
  eq(L.scoreBand(80), "Strong fit");
  eq(L.scoreBand(60), "Good fit");
  eq(L.scoreBand(30), "Possible fit");
  ok(L.confidenceLabel("high").length > 0);
  eq(L.confidenceLabel("nope"), "");
});

test("changesFrom returns only changed what-if fields", () => {
  const p = { study_years: "long", budget: "medium", marks: "unknown", level: "class10" };
  eq(L.changesFrom(p, Object.assign({}, p, { budget: "low", level: "degree" })), { budget: "low" });
  eq(L.changesFrom(p, p), {});
});

test("trimHistory keeps the most recent items", () => {
  eq(L.trimHistory([1, 2, 3, 4], 2), [3, 4]);
  eq(L.trimHistory([1], 5), [1]);
});

out(`${passed} passed, ${failures.length} failed`);
failures.forEach((f) => out(`FAIL ${f}`));
if (failures.length) {
  if (isNode) process.exitCode = 1;
  else throw new Error("JS tests failed");
}
