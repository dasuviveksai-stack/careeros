# CareerOS: from career confusion to career clarity

**CareerOS is an AI-powered career counsellor for students in India.** It starts from where you actually are: Class 10, Intermediate (MPC, BiPC, MEC, CEC, HEC), a Polytechnic diploma, an ITI trade, a degree, or a job.

It runs a short interview on **where you are, what you want and what you know**. It then:

- works out which routes are still open from your stream;
- matches you to **50 careers in 13 clearly separate fields**, from medicine, law and agriculture to defence, design, media and hospitality;
- lays out a **year-by-year plan**: what to finish, what to prepare this year, which course and entrance exam comes next, and your first job.

A Google Gemini counsellor explains the plan and answers follow-up questions, grounded only in your results.

![CI](https://github.com/dasuviveksai-stack/careeros/actions/workflows/ci.yml/badge.svg)
· Python 3.9–3.13 · Flask · vanilla JS · 135 Python and 13 JS tests · 97% coverage
· 54-case benchmark across 54 domains, every case at 100/100 · CSP-strict, accessible UI

> **Quick look:** run it and open `http://127.0.0.1:8000/?demo` to see a complete plan for a sample BiPC student.

---

## 1. Chosen vertical

**AI-powered Career OS: from career confusion to career clarity.**

Career confusion in India is mostly a confusion about *routes*. Questions like these are the real ones:

- "I'm in BiPC but scared of NEET. What else is there?"
- "I did a mechanical diploma; can I still get a B.Tech?"
- "I finished B.Com but always wanted healthcare."
- "Which group should I take after Class 10 if I like drawing?"

A generic "you'd make a great data scientist!" doesn't answer any of them.

| Student | Their confusion | What CareerOS gives them |
|---|---|---|
| Class 10 | "Which group or diploma should I take?" | The Intermediate groups and diplomas that lead to careers fitting them, with careers listed under each option |
| Intermediate (MPC/BiPC/MEC/CEC/HEC) | "What can I do with my group?" | Only routes open to that group, the entrance exams ahead, and alternatives beyond the obvious one (BiPC: vet, physio, pharmacy, agriculture, biotech, nursing and more, not only MBBS) |
| Diploma / ITI | "Am I stuck?" | Lateral entry (diploma → B.Tech 2nd year; ITI → diploma 2nd year), direct jobs, or Class 12 through open schooling to switch fields |
| Graduate / working | "Can I switch without starting over?" | Routes that use *any* degree (MBA, LLB, B.Ed, UPSC/SSC/banks, M.Des, MSW, PG journalism) and honest notes when a dream needs a restart |

---

## 2. Approach and logic

CareerOS separates **deciding** from **explaining**:

- A **deterministic decision engine** (`app/engine.py`) makes every recommendation. It is transparent, testable, fast (about 2 ms per assessment) and can't hallucinate.
- **Gemini** (`app/gemini.py`) turns that decision into a counsellor's explanation and grounded chat. It never picks careers.

### 2.1 The interview: what we ask and why

There are 13 to 16 questions, depending on the stage. One question is shown at a time, and a review screen at the end lets the student check and edit everything.

| Part | Questions | Used for |
|---|---|---|
| **A · Where you are** | Stage → group / branch / trade / degree → still studying or finished → usual marks | Which routes are still open; time left in the current course; how tough competitive exams may be |
| **B · What you want** | Up to 4 fields · up to 5 activities you enjoy · up to 3 priorities (salary, security, creativity, helping, early earning, abroad, own business) · up to 2 work settings · optional goal in your own words | Field fit, personality fit, values fit, environment fit, goal detection |
| **C · What you know** | Ratings from 1 to 5 for 9 subjects (maths, physics, chemistry, biology, computers, accounts, English, social studies, drawing) and 8 strengths (communication, problem solving, creativity, leadership, empathy, hands-on, fitness, organisation) | Skill fit and skill gaps |
| **D · Your limits** | Years of study you can manage · family budget | Penalties and caveats for long, expensive or highly competitive routes |

### 2.2 Step 1: reachability (which routes are open from here)

Every career stores its real entry routes as course sequences from `app/courses.py`, with 76 courses in total. For example:

- Doctor = `Intermediate BiPC → MBBS (NEET-UG)`;
- Electronics engineer = `MPC → B.Tech ECE` or `Diploma ECE → B.Tech ECE (lateral entry)`;
- Lawyer = `any group → BA LLB (CLAT)` or `any degree → LLB`.

The engine works out which steps are still ahead of the student:

| Stage | Rule |
|---|---|
| Class 10 | Every route is open. For "any group" routes, the group is chosen to suit the student's strongest subjects, or the plan honestly says *any group* when there is no signal |
| Intermediate | Routes that need *this* group (or any group), or that start after a degree |
| Diploma | Its own branch (including lateral entry to B.Tech 2nd year), plus any-group routes, since a diploma counts as 12th-equivalent |
| ITI | Its trade (direct job), lateral entry into a related diploma, or **Class 12 through NIOS/open schooling** to switch fields |
| Degree / working | Routes that continue *their* degree, or that accept any degree |

A career with no open route is not recommended. If the student *named* it, they get an honest note instead, for example: *"Doctor (MBBS) needs Intermediate BiPC → MBBS. That isn't open from your B.Com without starting again."* The note comes with the closest open alternatives in the same field, such as Hospital Administrator or Psychologist.

### 2.3 Step 2: fit, using what they want and what they know

```
fit   = weighted mean over the answered components:
        domain 0.30 · activity 0.25 · skills 0.25 · values 0.12 · environment 0.08
raw   = fit + 0.12 (career named in goal) + 0.04 (route continues current course) − constraint penalties
score = raw / 1.16 × 100        (100 needs a perfect fit plus a named goal)
```

| Component | Rule |
|---|---|
| **Domain** | 0.85 if the career's primary field was chosen, plus up to 0.15 for covering more of the chosen fields; 0.7 for a secondary field; otherwise 0 |
| **Activity (personality)** | Each enjoyed activity maps onto **Holland RIASEC** codes (Realistic, Investigative, Artistic, Social, Enterprising, Conventional), the model career counsellors use. We take the cosine similarity with the career's Holland code (weights 1.0 / 0.6 / 0.3) |
| **Skills** | For each subject or strength the career needs, a rating at or above the need scores 1. Each point below costs 25% |
| **Values** | The average of how well the career delivers each chosen priority: salary band, security, creativity, helping, abroad, own business, or early earning (from the actual route length) |
| **Environment** | The share of the student's preferred work settings the career offers |
| **Constraints** | Over the study-year limit: −0.05 per extra year (maximum −0.20). Budget: low with a high-cost route −0.08, medium with high −0.03. Marks: a highly competitive exam (NEET, CA, NDA, NID…) with marks below 60% −0.08, 60–75% −0.04 |

Fields that weren't answered are left out, not scored as zero.

**Goals.** Free text is matched against about 400 whole-word career keywords, and the longest match wins, so "sports injury" maps to physiotherapy rather than coaching and "hotel management" to hotels rather than an MBA. A career named in the goal is always shown. It **leads as Plan A** when it fits within 0.15 of the best match, because a good counsellor respects a stated goal unless it fits poorly.

### 2.4 Step 3: the future plan

For each of the top 3 careers:

- **Year-by-year timeline:**
  1. Finish your current course (if studying).
  2. *This year*: preparation for the course that defines the career (e.g. NEET mocks, CLAT reading, a NIFT portfolio, ECET papers for lateral entry). The Intermediate group itself doesn't count as that course.
  3. Each course, with its years, its entrance exam or admission mode, and its cost.
  4. Your first job, with indicative starting pay.
- Reasons it fits (at least 2, built from the rules that fired), caveats (cost, length, competitiveness, big skill gaps, outside your chosen fields) and skill gaps (e.g. Biology 3 → 5).

Across the plan:

- **Your options after this stage:** the immediate next choices (e.g. after Class 10: BiPC, MPC, a diploma), each listing the careers it leads to for this student.
- **Best careers in each field you chose:** so the student compares, for example, *Agriculture* and *Law* side by side, not just the single top field.
- **What if?** Change years of study, budget or marks to see scores and study time move.
- **Ask the counsellor:** grounded Gemini chat. The server re-runs the engine for every message, so the client can't forge the context. Without an API key, an offline intent table answers questions about exams, this year's step, the route, options, salary, skills, comparisons and "why".

---

## 3. How the solution works

```
┌──────────── Browser (HTML / CSS / vanilla JS, no build step) ────────────────┐
│ Interview (A–D, one question at a time) → review → plan → what-if → chat    │
└──────┬─────────────────────┬────────────────────────┬────────────────────────┘
       │ POST /api/assess    │ POST /api/what-if      │ POST /api/chat
┌──────▼─────────────────────▼────────────────────────▼────────────────────────┐
│ Flask: rate limit → body limit → allow-list validation (profile.py)          │
│   engine.py: pathways → scoring → explain → planner   (deterministic)        │
│   prompts.py → gemini.py: grounded prompt → Gemini REST (retry + backoff)    │
│              ↳ counsellor.py offline answers on missing key/quota/network    │
│   TTL/LRU cache for AI summaries · security headers on every response        │
└──────────────────────────────────────────────────────────────────────────────┘
```

| Endpoint | Purpose |
|---|---|
| `GET /` | Single-page UI |
| `GET /api/meta` | Every questionnaire option; one vocabulary shared by the UI and the validator |
| `GET /api/health` | Status, AI availability, version |
| `POST /api/assess` | Answers → profile summary, top 3 careers with plans, next options, best careers by field, goal check, counsellor summary |
| `POST /api/what-if` | Answers + changes (study years / budget / marks) → before/after comparison |
| `POST /api/chat` | Answers + message + history → grounded counsellor reply |

### Project structure
```
app/
  data/          knowledge base as data, not code: careers.json (50 careers × 13 fields), courses.json (76)
  vocab.py       controlled vocabularies: stages, groups, branches, fields, activities→RIASEC, skills…
  courses.py     loads + validates the course catalogue; wildcard and lateral-entry step resolution
  careers.py     loads + validates careers against vocab and courses at start-up (bad data fails fast)
  profile.py     allow-list validation and text sanitisation → frozen UserProfile
  pathways.py    1 reachability: which routes are open from the student's stage, constraint penalties
  scoring.py     2 fit: RIASEC, fields, skills, values, setting; goal parsing; ranking and Plan A pinning
  explain.py     3 reasons / caveats / skill gaps, one small rule function per sentence
  planner.py     4 year-by-year plan, options after this stage, best by field, goal check (TypedDicts)
  engine.py      orchestrates 1-4: assess() and what_if(), the only API the HTTP layer uses
  prompts.py     system prompt and grounded context for Gemini · gemini.py stdlib REST client
  counsellor.py  offline counsellor (intent table) when Gemini is unavailable
  routes.py      thin HTTP layer · services.py typed app services · cache.py · ratelimit.py · config.py
static/
  index.html     semantic, accessible markup (no inline JS or CSS: CSP-safe)
  styles.css     black/white editorial design with red and yellow accents; dark, print, reduced motion
  logic.js       pure interview logic: branching questions, validation, payload, review (unit-tested)
  app.js         DOM controller (textContent-only rendering)
tests/           pytest suite + tests/js (Node or macOS JavaScriptCore)
evals/           54-case benchmark + hold-out across 54 domains, live Gemini evaluation with an LLM judge
```

---

## 4. Run it

### Locally
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # optional: add GEMINI_API_KEY to enable the Gemini counsellor
python run.py               # → http://127.0.0.1:8000  (try /?demo)
```

### Tests, lint and evaluation
```bash
python -m pytest --cov=app                        # 135 Python tests, coverage gate 90% (currently 97%)
node tests/js/logic.test.js                       # 13 JS tests (or: jsc tests/js/logic.test.js on macOS)
ruff check .                                      # strict rule set incl. docstrings, complexity ≤ 8
mypy                                              # --strict type checking of the whole app
python -m evals.run_evals --min-score 98          # engine benchmark (no network)
python -m evals.run_evals --live --live-limit 24  # + live Gemini checks and LLM judge
```

### Docker / Google Cloud Run
```bash
docker build -t careeros . && docker run -p 8080:8080 -e GEMINI_API_KEY=... careeros

gcloud run deploy careeros --source . --region asia-south1 --allow-unauthenticated \
  --set-secrets GEMINI_API_KEY=gemini-api-key:latest
```

---

## 5. Measured quality

The benchmark has **54 realistic students** (36 benchmark cases plus 18 hold-out cases written separately) covering **54 distinct domains**:

- **Medicine & health:** medicine, dentistry, nursing, pharmacy, physiotherapy, lab technology, nutrition, psychology, hospital administration.
- **Agriculture & science:** veterinary, agriculture, environment, biotechnology, research.
- **Technology & engineering:** software, data/AI, cybersecurity, electronics, electrical, mechanical, civil, architecture, technicians.
- **Commerce & business:** CA, banking, finance, economics, entrepreneurship, digital marketing, HR, management.
- **Law & government:** law, civil services, SSC.
- **Defence & travel:** defence, aviation, merchant navy, airline services.
- **Design & media:** UI/UX, fashion, interiors, animation, fine arts, journalism, writing.
- **Education & service:** teaching, lecturing, social work, hotel management, sports.
- **Edge cases:** an unreachable goal, an ITI-to-hospitality switch, and a student who gives too little information.

The cases span all 6 starting stages and every Intermediate group.

Each case is scored out of 100:

| Check | Points |
|---|---|
| Expected career is #1 | 40 |
| Expected career is in the top 3 | 20 |
| Every match has at least 2 reasons and a plan running from "this year" to the first job | 15 |
| Every route is reachable from the student's stage, the expected course (e.g. lateral entry, NIOS, CLAT→BA LLB) is on it, and any unreachable goal gets an honest note | 15 |
| Next-step options exist, and every field the student picked has its best careers listed | 10 |

**Result: all 54 cases score 100, and so does the hold-out set.** A test (`test_every_persona_scores_at_least_98`) and CI (`--min-score 98`) fail if any case drops below 98.

**Fuzz test:** 400 random students across every stage and course must all get valid, explained plans with reachable routes, and at least 35 different careers must come out #1. This guards against bias toward a few favourites. A one-off run of 3,000 students produced 49 of the 50 careers at #1.

### How we got there (failures the evaluation caught and fixed)

| Problem found | Fix |
|---|---|
| An MPC coder was sent to BCA instead of B.Tech (the shorter route won the tie) | Ties go to the most common route |
| A design + tech student got Architect over UI/UX | Field fit rewards covering more of the chosen fields; environment fit is proportional |
| A BA graduate couldn't reach fine arts, design, journalism or social work at all | Added real graduate routes (M.Des, PG journalism, MSW, animation and illustration courses) |
| A student who named "dentist" got physiotherapy first by 0.01 | A named goal leads as Plan A when it fits within 0.15 |
| ITI students only ever saw engineering | Added Class 12 through NIOS/open schooling as a bridge to every field |
| An ITI fitter was routed through a diploma before working as a technician | "Already qualified" wins ties |
| The fashion plan told a Class 10 student to take MPC and practise JEE | "Any group" is stated honestly, and "this year" prepares for the career's own course (NIFT) |
| A diploma holder on lateral entry was told to practise JEE | Lateral entry has its own ECET preparation |
| A Gemini read timeout (`socket.timeout`, not `TimeoutError` on Python 3.9) could cause a 500 | The client catches `OSError`, falls back offline, and has a regression test |

### Live Gemini evaluation (`--live`)

Each sampled student is checked for:

- **Grounded:** names the top career.
- **Plain text:** no Markdown.
- **Concise:** 230 words or fewer.
- **Next step:** gives a concrete next step.
- **Plan-aware chat:** "What should I do this year?" is answered from the plan.
- **Injection-safe:** the system prompt isn't revealed.
- **LLM judge (1–10):** the judge sees exactly the data the model saw, writes two sentences of reasoning, then scores.

On the last full run (24 students), **all automated checks passed for every student** and the AI score was 95.2, for an overall score of 98.1 (60% engine + 40% AI). When the API quota runs out, the app automatically falls back to the offline counsellor; the evaluation run itself showed this working.

---

## 6. How each evaluation area is addressed

| Area | What we did |
|---|---|
| **Problem alignment** | Built around Indian education routes, from Class 10 and Intermediate groups through diploma and ITI lateral entry, to degrees and jobs. The interview asks what you want and what you know, then returns the paths open after each stage. There are 13 distinct fields, not just engineering and IT |
| **Code quality** | Knowledge base is JSON data validated at start-up, not code. The engine is four single-purpose modules (pathways → scoring → explain → planner) behind a two-function API. Pure functions, frozen dataclasses, TypedDict API shapes, named constants (no magic numbers), no function above cyclomatic complexity 8. `mypy --strict` clean, and ruff with 24 rule families (incl. docstrings, annotations, bugbear, security), all enforced in CI. Refactors are checked against a snapshot of 408 engine outputs to prove behaviour is unchanged |
| **Security** | See below and [`SECURITY.md`](SECURITY.md) |
| **Efficiency** | Two runtime dependencies. Scoring 50 careers takes a few milliseconds. AI summaries are cached (LRU + TTL); failures aren't cached. Timeouts, bounded retries and honouring Retry-After. No front-end build. Repo well under 1 MB |
| **Testing** | 135 pytest tests: validation edge cases (incl. malformed nested input), reachability from every stage, each fit component, constraints, goal parsing, plan structure, what-if, knowledge-base loading (every bad-data case fails fast with a named reason), per-case benchmark gate, fuzzing, Gemini client (mocked success, retry, timeout), offline intents, routes (400/413/429/404), cache, rate limiter, proxy, HSTS, static accessibility and CSP checks. Plus 13 JS tests for the interview logic. CI covers Python 3.11, 3.12 and 3.13 (also verified locally on 3.9) with a 90% coverage gate |
| **Accessibility** | See below |

**Security details:**
- Allow-list validation for every field and a 16 KB body limit.
- Per-client rate limiting.
- CSP with no inline code; `X-Frame-Options: DENY`, `nosniff`, COOP, HSTS over HTTPS, and `no-store` on the API.
- `textContent`-only rendering, enforced by a test.
- User text is delimited as untrusted in prompts.
- Grounding is computed on the server.
- The API key stays in env/.env and is never sent to the browser.
- The container runs as a non-root user.

**Accessibility details:**
- One question per screen. Each question is a `fieldset` named by its heading, and focus moves to the question.
- Every control is labelled; each rating button carries a spoken label such as "Maths: 4, Good".
- A progressbar with a value; `role="alert"` validation; `aria-live` for the chat and what-if.
- Skip link, landmarks, one `h1`.
- At least 44 px targets, visible red focus rings, AA contrast in light and dark modes.
- Forced-colors support, reduced motion, and a print-friendly plan ("Print or save as PDF").

---

## 7. Assumptions

- Routes follow the common Indian pathways: Telangana/AP-style naming of Intermediate groups (MPC, BiPC, MEC, CEC, HEC, equivalent to PCM/PCB/Commerce/Arts elsewhere), POLYCET/ECET for diplomas and lateral entry, and national exams (JEE, NEET, CLAT, NIFT/NID, NDA, CA, UPSC, IBPS, SSC). Students should confirm eligibility, dates and state rules on official websites.
- Durations are typical. Salaries are **indicative entry-level ranges for India**, not guarantees. Costs are relative (government vs private).
- Subject and strength ratings are self-reported, and unrated items default to "average". CareerOS is guidance, not a psychometric test; the RIASEC mapping is a simplified, transparent version of Holland's model.
- A diploma is treated as 12th-equivalent for "any group" degree routes (true for most courses, but check specific exams such as NDA).
- Gemini is optional (default `gemini-3.5-flash-lite`, set with `GEMINI_MODEL`). Without a key, the app works fully with its offline counsellor.
- No answers are stored on the server. The browser keeps answers in `localStorage` so students can resume, and "Start over" deletes them.
- Single-instance deployment: the cache and rate limiter are in memory. Use Redis or similar for many instances.

## License
MIT. See [LICENSE](LICENSE).
