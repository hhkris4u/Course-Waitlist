# Session Log: Course Waitlist assessment

- **Dates:** 2026-12-14 to 2026-12-15
- **AI assistant:** Claude Code (Claude Opus 5.5), running in VS Code
- **Purpose:** a chronological, human-readable record of the whole working session.
- **Companion files:**
  - [AI_USE_RECORD.md](AI_USE_RECORD.md) is the formal per-step record of each prompt and the Accepted/Edited/Rejected decision.
  - This file is the narrative of the session, in order.
- **Raw transcript:** the machine-readable transcript is kept locally by Claude Code at `~/.claude/projects/c--Users-Ramya-OneDrive-Course-Waitlist/50f4ef17-bad5-4914-9eea-f93d4bc76ac3.jsonl`. It isn't copied into this repository because it contains system context and account details that don't belong in a submission.

Candidate prompts are quoted **verbatim**. AI responses are summarised.

---

## 1. Planning (no code written)

### Prompt 1 (assessment PDF attached)
> I'm completing the attached AI-assisted engineering assessment. No starter project was provided, so use the brief's fallback a minimal in-memory service with a small UI/CLI. Use Python 3.9+ and pytest.
> Stay in plan mode, do NOT write or edit any code yet. Produce a plan only.
> A list of deliverables: code, tests, DESIGN.md, README with run commands, AI_USE_RECORD.md, and a limitations section.
> Ask me clarifying questions about anything ambiguous or missing, and wait for my answers. List every assumption you make as a list
> List every assumption you make as a numbered list, and mark each one as
> "needs my confirmation" or "safe default".
> After each step, log the prompt and whether accepted, edited or rejected the output in AI_USE_RECORD.md.

**AI actions and response:**
- **Inspected the environment:**
  - The project folder was empty: no starter project and no rubric file.
  - Python 3.14.4 was installed. pytest was not.
  - The folder was not a git repo.
- **Proposed a plan:**
  - 7 deliverables.
  - An `EnrollmentService` that returns `Result` values instead of raising.
  - Enrolled learners in a set and the waitlist in an `OrderedDict`.
  - One `threading.Lock` per service.
  - 7 steps, each ending with a checkpoint.
- **Listed 17 assumptions:** 10 marked "safe default" and 7 marked "needs my confirmation".
- **Asked 7 questions:**
  1. What happens to an ineligible learner at the front of the waitlist?
  2. What is the prerequisite rule?
  3. Should `drop` also remove a waitlisted learner?
  4. What kind of UI?
  5. May I create a venv?
  6. Should I use git?
  7. How should the checkpoint record be kept?
- No files were written.

### Prompt 2
> here are my answers
> 1. Skip but keep their place (re-check at each promotion).
> 2. Yes: must have completed all listed courses. Yes to the promotion-time re-check and set_completed_courses.

**AI response:**
- Updated the policy to skip-but-keep-place.
- Explained the consequence: an invariant had to be weakened. The old rule was "nobody waitlisted while a seat is free". The new one is "no *eligible* learner waitlisted while a seat is free".
- Raised a new **question 8**: when a skipped learner becomes eligible while a seat is open, should `set_completed_courses` promote them right away? Recommended (a) yes.
- Repeated open questions 3–7.

### Prompt 3
> 3.Yes, drop also removes a waitlisted learner
> 4. I need Interactive CLI and web UI
> 5. Yes, but create .venv outside OneDrive (e.g. in my home folder) and tell me how to activate it.
> 6. Yes, git init, one commit per step.
> 7. i need all options at checkpoints.

**AI response:**
- **Flagged a conflict with the brief.** The brief says "Do not add a frontend… unless the starter project requires it". Recommended a minimal web UI built only on the standard library, documented as a deviation.
- Gave the venv location `~/.venvs/course-waitlist`, with activation commands for PowerShell and Git Bash.
- Mentioned the risk of OneDrive syncing a `.git` folder.
- Asked three follow-ups:
  - **A:** confirm the web UI.
  - **B:** what does "all options" mean at checkpoints?
  - **C:** the answer to question 8.

### Prompt 4
> A. build the minimal standard-library web UI
> B. show me the options to pick and if needed i'll offer alternative approaches
> C. a

**AI response:** All decisions were in, so work began. From here on, each step ended with a multiple-choice checkpoint (Accepted / Edited / Rejected).

---

## 2. Implementation steps and checkpoints

| Step | What the AI did | Key evidence | Checkpoint answer |
|---|---|---|---|
| 1 Setup | Created the venv at `~/.venvs/course-waitlist` and installed pytest 9.2.0. Ran `git init`. Wrote `.gitignore`, `requirements-dev.txt` and `AI_USE_RECORD.md` (entries 1–2). Saved a project memory note. | `pytest 9.2.0` installed; commit `29d2060` | **Accepted** |
| 2 Design | Wrote `DESIGN.md`: rules R1–R12, invariants I1–I6, promotion pseudo-code, service/HTTP/CLI APIs, lock-based concurrency, seed data, trade-offs. Rewrote its own unclear "skipped" definition. | Each acceptance criterion traced to rules by hand; commit `af46d1f` | **Accepted** |
| 3 Tests first | Wrote 51 test cases before any implementation, including an independent invariant checker and three concurrency tests that start all threads together. Extended `Snapshot` so tests can check eligibility without trusting the service. | Red phase: `ModuleNotFoundError: No module named 'waitlist'`; commit `3d25ef4` | **Accepted** |
| 4 Implement | Wrote `models.py` and `service.py`. | 51 passed, tests unchanged. Ran the concurrency tests 30 times with no failures. **With the lock removed, all 3 concurrency tests failed** (50 enrolled into capacity 10; 20 duplicate enrollments). Commit `a4b94fa` | **Accepted** |
| 5 Review | Traced each acceptance criterion to tests. Mutation script planted 9 deliberate bugs; **all 9 caught**. Added 4 gap tests (G1–G3, G5). Found **G4**: the constructors silently split `"CS101"` into the characters C, S, 1, 0. | 55 passed; G4 reproduced; commit `b006cbf` | **Accepted**, and chose **"Apply fix"** for G4 |
| 5b G4 fix | 17 regression cases written first (17 failed). Then moved the shared `normalise_courses` check into `models.py`. | 72 passed; mutation check still 9/9; commit `bfc2c71` | **Accepted** |
| 6 CLI | Wrote `seed.py`, `cli.py` (based on `cmd.Cmd`) and `__main__.py`, plus 8 CLI tests. Pressing Enter on an empty line no longer repeats the last command. | 80 passed; a piped smoke run showed skip-and-keep end to end; commit `bacde92` | Selected **Edited**. When asked what to change, replied *"It looks good lets move to next step"*, so it was recorded as Accepted with that note. |
| 7 Web UI | Wrote `web.py` (`ThreadingHTTPServer` and one page) plus 17 HTTP test cases. **Flaky test diagnosed:** the default listen backlog of 5 caused `WinError 10061` under 40 simultaneous clients; raised to 128. Checked in a headless browser; fixed a clipped placeholder and a favicon 404. | Control with backlog 5: **12/15 full runs failed**. With the fix: 10/10 passed. 97 passed in 1.48 s. curl smoke run against the real server. Screenshot reviewed. Commit `dc255b6` | **Accepted** |
| 8 Docs | Wrote `README.md` (setup, test/CLI/web commands, 12 limitations). Corrected a miscount: 17 web cases, not 19 as stated at checkpoint 7. Ran every README command exactly as written. | 97 passed in 1.44 s; CLI example output matched; commit `599893f`, then `d9e14e2` | **Accepted** |

---

## 3. Notable moments where the AI's own output was corrected

These are listed for candour. Each one is also described in AI_USE_RECORD.md.

1. **Unclear spec wording.** The definition of "skipped" in the DESIGN.md pseudo-code was rewritten before checkpoint 2.
2. **Constructor bug G4.** Bare strings were silently split into characters. Found during the self-review, then fixed with regression tests.
3. **Flaky concurrency test.** The AI didn't just re-run until green. It captured the thread exceptions, identified the listen-backlog limit, and confirmed the fix with a control experiment.
4. **UI polish.** The headless-browser screenshot showed a clipped placeholder, and the console showed a favicon 404. Both were fixed and re-verified.
5. **Miscount.** The checkpoint 7 question said 19 web cases; there are 17. Corrected in the record.
6. **Process slip.** The checkpoint 3 decision was committed together with Step 4 instead of in its own commit. The record content is correct.

## 4. Decisions the candidate made that changed the AI's proposals

- Ineligible learner at the front of the queue: **skip but keep their place**. The AI had proposed skip and remove.
- **Add a web UI**, despite the AI pointing out it goes against the brief's "no frontend" rule.
- **Venv outside OneDrive.** The AI had proposed `.venv` in the project.
- **Checkpoints as multiple choice for the candidate to pick**, rather than the AI proposing a status.
- **Apply the G4 fix**, rather than only documenting it.

## 5. Final state

- **97 tests passing:** enroll 10, drop/promote 9, invalid 29, concurrency 3, review gaps 21, CLI 8, web 17.
- **Git history:** one commit per step (`git log --oneline`), from `29d2060` (Step 1) to `d9e14e2` (checkpoint 8).
- **Deliverables:** code (`waitlist/`), tests (`tests/`), `DESIGN.md`, `README.md` (including limitations), `AI_USE_RECORD.md`, and this log.
- **Open offer:** the throwaway verification scripts (mutation check, no-lock and backlog-5 controls) are in a temporary folder outside the repo. They could be copied into `tools/` so reviewers can re-run them.

## 6. After the session

### Prompt 5
> save this Session to a file

**AI response:** Wrote this file (`SESSION_LOG.md`). The raw JSONL transcript was deliberately left out of the repo because it contains system context and account details.
