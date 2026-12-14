# AI Prompt and Use Record

AI assistant: Claude Code (model: Claude Opus 5.5), used as an engineering assistant.
At each checkpoint the candidate chooses **Accepted / Edited / Rejected**, and the decision is recorded here.
Prompts contain no credentials, secrets or personal data.

Decision key:
- **Accepted**: used as proposed.
- **Edited**: used after the candidate changed it (the changes are listed).
- **Rejected**: not used (the reason is listed).

---

## Entry 1: Planning and assumptions

**Activity:** Task breakdown, listing assumptions, clarifying questions.

**Prompts (summarised from the original requests):**
1. "No starter project was provided, so use the brief's fallback: a minimal in-memory service with a small UI/CLI. Use Python 3.9+ and pytest. Stay in plan mode, do NOT write or edit any code yet. Produce a plan only. List the deliverables. Ask clarifying questions and wait. List every assumption as a numbered list marked 'needs my confirmation' or 'safe default'. After each step, log the prompt and the decision in AI_USE_RECORD.md." (Assessment PDF attached.)
2. Answers to questions 1–2: "Skip but keep their place (re-check at each promotion). Yes: must have completed all listed courses. Yes to the promotion-time re-check and set_completed_courses."
3. Answers to questions 3–7: "Drop also removes a waitlisted learner. I need an interactive CLI and a web UI. Create .venv outside OneDrive. git init, one commit per step. Show options at checkpoints."
4. Answers to A–C: "Build the minimal standard-library web UI. Show me the options to pick. C: a."

**AI response (summary):**
- Proposed 7 deliverables, an `EnrollmentService` that returns `Result` values, set/OrderedDict state, one `threading.Lock`, and an 8-step plan with a checkpoint after each step.
- Listed 17 assumptions: 10 safe defaults and 7 needing confirmation.
- Raised question 8 after the policy change: should changes to completed courses trigger promotion?
- Pointed out that a web UI goes against the brief's "no frontend" scope boundary, and recommended a minimal standard-library UI with the deviation documented.

**Decision: Edited.** The candidate made these changes to the AI's proposals:

| Item | AI proposal | Final decision |
|---|---|---|
| Ineligible learner at the front of the waitlist | Skip and remove | **Skip but keep their place**; re-check eligibility at every promotion |
| Prerequisite rule | Must have completed all listed courses | Accepted |
| Eligibility re-check at promotion, plus `set_completed_courses` | Proposed | Accepted |
| `drop` on a waitlisted learner | Removes them (`LEFT_WAITLIST`) | Accepted |
| UI | CLI only (follows the brief) | **CLI plus a minimal standard-library web UI**; deviation from the brief documented |
| Venv location | `.venv` in the project folder | **Outside OneDrive**: `~/.venvs/course-waitlist` |
| Version control | Offered `git init` | Accepted; one commit per step |
| Checkpoint format | AI proposes a status | **Candidate picks from options**; may offer alternative approaches |
| Question 8: promotion when eligibility changes | (a) `set_completed_courses` triggers promotion | Accepted (a) |

**Files/decisions informed:** whole plan, `DESIGN.md` policy section, test list.

**Verification:** No code yet. The plan was cross-checked by hand against acceptance criteria 1–7, the scope boundaries and the deliverables list in the brief.

---

## Entry 2: Step 1, project setup

**Activity:** Environment and repository scaffolding.

**Prompt:** Continuation of Entry 1 (approved plan, Step 1).

**AI output:**
- `git init`, `.gitignore`, `requirements-dev.txt` (pytest only) and this record file.
- Created a venv at `~/.venvs/course-waitlist` and installed pytest.

**Decision:** _Pending candidate choice at checkpoint 1._

**Verification:**
- `~/.venvs/course-waitlist/Scripts/python.exe -m pytest --version` printed `pytest 9.2.0`.
- `git log` shows the Step 1 commit.
