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

**Decision: Accepted** (checkpoint 1, no changes).

---

## Entry 3: Step 2, design specification

**Activity:** Design and specification, written before any code.

**Prompt:** "Accepted" at checkpoint 1, which approved moving to Step 2 of the plan: write DESIGN.md covering the service boundary, data/API design, invariants, the promotion rule, concurrency/persistence and assumptions, following the decisions in Entry 1.

**AI output:** `DESIGN.md`, containing:
- Service boundary, with the web UI listed as a documented deviation from the brief.
- Data model.
- Rules R1–R12.
- Service, HTTP and CLI APIs, including the status → HTTP code mapping.
- Promotion pseudo-code.
- Invariants I1–I6, with I5 weakened to match skip-and-keep.
- Lock-based concurrency.
- Seed data and trade-offs.

**AI self-review before the checkpoint:**
- Rewrote the "skipped" definition in the pseudo-code, which was unclear in the first draft.
- Added R11 (prerequisite changes never remove an enrolled learner), which the plan hadn't covered.
- Added explicit rejection of a bare string for `courses`.

**Decision: Accepted** (checkpoint 2, no changes; R11, the HTTP code mapping and the seed data were explicitly accepted).

---

## Entry 4: Step 3, tests first

**Activity:** Writing tests from the spec, before any implementation exists.

**Prompt:** "Accepted" at checkpoint 2, which approved Step 3: write focused pytest tests from DESIGN.md rules R1–R12 and invariants I1–I6 before writing the implementation.

**AI output:**
- `pyproject.toml`: pytest config (`pythonpath`, `testpaths`).
- `tests/conftest.py`:
  - a `make_service` factory and the `svc2` fixture
  - an **independent invariant checker** that recomputes eligibility in test code from raw snapshot data
  - an `assert_rejected_without_change` helper for I6
- `tests/test_enroll.py` (10 tests): AC1, AC2, AC4, R1–R5, R9.
- `tests/test_drop_promote.py` (9 tests): AC3, AC4, FIFO order, skip-but-keep-place, R7, R10, R11.
- `tests/test_invalid.py` (11 functions, 29 cases with parametrisation): AC5, R8, I6, bad IDs, bad course lists, bad capacity, duplicate learner IDs.
- `tests/test_concurrency.py` (3 tests, each starting all threads at once with a `threading.Barrier`):
  - 50 enrolls against capacity 10
  - 20 duplicate enrolls of the same learner
  - 5 concurrent drops, which must promote exactly the first 5 waiters
- One design addition:
  - `Snapshot` now includes `prerequisites` and per-learner `learners` data, so the invariant checker doesn't rely on the service's own eligibility logic.
  - DESIGN.md §4 was updated to match.

**AI-suggested test choices worth reviewing:**
- Bad capacity includes `True` and `1.5`. `bool` is a subclass of `int` in Python, so `capacity=True` would otherwise silently mean 1.
- A bare string passed as `courses` is invalid.
- Concurrent drops assert the *set* of promoted learners, not the order, because thread scheduling order isn't deterministic. The waitlist that remains is still checked in exact FIFO order.

**Decision: Accepted** (checkpoint 3, no changes; the unrequested test choices were explicitly accepted).

**Verification (red phase):**
```
$ ~/.venvs/course-waitlist/Scripts/python.exe -m pytest -q
ImportError while loading conftest 'tests\conftest.py'.
E   ModuleNotFoundError: No module named 'waitlist'
```
This failure is expected: the tests were written before the implementation. They must pass in Step 4 without being weakened.

---

## Entry 5: Step 4, implementation

**Activity:** Code generation against the tests from Step 3, which were frozen.

**Prompt:** "Accepted" at checkpoint 3, which approved Step 4: implement `waitlist/models.py` and `waitlist/service.py` until every test passes, without changing any test.

**AI output:**
- `waitlist/models.py`:
  - `Status` enum with an `ok` property.
  - Frozen dataclasses `Offering` (capacity is validated and `bool` is rejected), `Learner`, `Result` and `Snapshot`, each with a `to_dict()` for the web UI.
- `waitlist/service.py`: `EnrollmentService`.
  - One `threading.Lock` is held for the whole of each public method.
  - Enrolled learners are kept in an ordered `dict` (seat order). The waitlist is an `OrderedDict`.
  - `_fill_open_seats()` implements the promotion rule in DESIGN §5: the earliest currently eligible waiter gets the seat, and anyone ineligible is skipped but keeps their place.
  - `_normalise_courses()` rejects a bare string, anything that isn't iterable, and empty or non-string course codes.
- `waitlist/__init__.py`: public exports.

**Design points the AI chose during implementation:**
- Duplicate checks happen **before** the prerequisite check. A learner who is enrolled but no longer eligible (R11) therefore gets `ALREADY_ENROLLED`, not `PREREQ_NOT_MET`.
- Course codes are stripped of surrounding whitespace before they're stored. Learner IDs are **not** stripped: `" alice "` gives `UNKNOWN_LEARNER`. Trimming input is left to the CLI and web layers.
- `PREREQ_NOT_MET` messages name the missing courses. `ALREADY_WAITLISTED` messages give the learner's queue position.

**Decision: Accepted** (checkpoint 4, no changes; the check order and trimming choices were explicitly accepted).

**Verification:**
1. **The tests weren't changed.** `git diff --stat HEAD -- tests` printed nothing.
2. **Full suite:**
   ```
   $ ~/.venvs/course-waitlist/Scripts/python.exe -m pytest -q
   51 passed in 0.14s
   ```
3. **Flakiness:** `tests/test_concurrency.py` was run 30 times in a row and passed 3/3 every time.
4. **Mutation check (do the concurrency tests actually detect races?).** A throwaway pytest plugin, kept outside the repo, replaced the service lock with a no-op. It also added a 1 ms pause between checking capacity and acting on it, to widen the race window. Results:
   ```
   FAILED test_concurrent_enrolls_never_exceed_capacity          -> {ENROLLED: 50} != {ENROLLED: 10, WAITLISTED: 40}
   FAILED test_concurrent_duplicate_enrolls_create_one_record    -> {ENROLLED: 20} != {ENROLLED: 1, ALREADY_ENROLLED: 19}
   FAILED test_concurrent_drops_promote_each_waiter_exactly_once_in_fifo_order
   3 failed
   ```
   - Sanity check: the other 48 tests still pass with the same plugin, so the failures come from the missing lock and not from the patch itself.
   - Conclusion: the lock is necessary, and the tests detect its absence.
5. **Not verified (Python versions):** the code was only run on Python 3.14.4. It's written to be 3.9-compatible (`typing` generics, no `match`, no `X | Y` type syntax) but was not run on 3.9. This will be listed under Limitations.

**Verification:**
- Cross-checked by hand: each acceptance criterion maps to a rule or invariant.
  - AC1 → R1, R3
  - AC2 → R4, R5
  - AC3 → R6, §5
  - AC4 → R2, §5
  - AC5 → R8, I6, invalid-request rules
  - AC6 → §7 concurrency test
- Executable verification comes in Step 3: tests will be written from these rules.

**Verification:**
- `~/.venvs/course-waitlist/Scripts/python.exe -m pytest --version` printed `pytest 9.2.0`.
- `git log` shows the Step 1 commit.

---

## Entry 6: Step 5, independent review

**Activity:** Code and test review: tracing each acceptance criterion, mutation testing, gap tests.

**Prompt:** "Accepted" at checkpoint 4, which approved Step 5: review the code and tests against each acceptance criterion, add tests for any gaps found, and propose code changes for the candidate to decide on.

**AI output:**

1. **Traceability from each acceptance criterion to tests.** Every criterion has at least one direct test:
   - AC1: `test_enroll_succeeds_when_capacity_remains`
   - AC2: `test_full_course_waitlists_eligible_learner`, plus the duplicate-enroll tests
   - AC3: `test_drop_promotes_earliest_waitlisted_learner`, `test_successive_drops_promote_in_fifo_order`
   - AC4: the prerequisite-failure tests, plus the skip-and-keep tests
   - AC5: all of `test_invalid.py`
   - AC6: all of the above, plus `test_concurrency.py`

2. **Mutation testing.** A scratch script (outside the repo) copied the project, injected one deliberate bug into `service.py` at a time, and ran pytest. **9/9 mutants were caught.**

   | Mutant | First test to fail |
   |---|---|
   | M1 skip-and-*remove* instead of skip-and-keep | `test_ineligible_front_learner_is_skipped_and_keeps_place` |
   | M2 LIFO instead of FIFO promotion | `test_concurrent_drops_promote_each_waiter_exactly_once_in_fifo_order` |
   | M3 no eligibility re-check at promotion | `test_ineligible_front_learner_is_skipped_and_keeps_place` |
   | M4 `set_completed_courses` never promotes | `test_becoming_eligible_while_seat_open_promotes_immediately` |
   | M5 duplicate waitlist check removed | `test_duplicate_enroll_of_waitlisted_learner_keeps_position` |
   | M6 capacity off-by-one | `test_concurrent_enrolls_never_exceed_capacity` |
   | M7 prerequisite check skipped at enroll | `test_prereq_failure_with_seats_available_is_not_enrolled` |
   | M8 dropping a waitlisted learner reports NOT_ENROLLED | `test_drop_waitlisted_learner_leaves_waitlist_without_promotion` |
   | M9 bare-string `courses` accepted | `test_set_completed_invalid_courses[CS101]` |

   The script ran with `-x`, so it stopped at the first failure and only that test is listed.

3. **Gap tests added** in `tests/test_review_gaps.py`:
   - **G1:** a snapshot is a point-in-time copy, and its `learners` mapping is read-only.
   - **G2:** an eligible waiter who is *ahead of* an ineligible one is promoted, and nobody is reported as skipped. This tests a part of the skip-and-keep rule that wasn't covered before.
   - **G3:** every `Status` value is produced at least once. Each result has a non-empty message, `ok` matches the status, and `to_dict()` works. This covers AC5's requirement for "clear results".
   - **G5:** an enrolled learner who later loses eligibility can still drop, and their seat is promoted as normal (R11 together with R6).

4. **G4, a problem found and proposed for a fix (code change; the candidate decides):**
   - `Offering(prerequisites="CS101")` and `Learner(completed="CS101")` silently turn the string into the character set `{'C','S','1','0'}`.
   - This makes eligibility silently wrong. The probe showed `{'C','S','1','0'} <= {'C','S','1','0'}`, so the learner is wrongly treated as eligible.
   - It can't be reached through the service API, because `set_completed_courses` already rejects a bare string. It can only be reached through constructors, meaning seed data and test setup.
   - Proposed fix: both constructors raise `ValueError` for a bare `str`/`bytes` or for empty or non-string course codes. A regression test would be added.

**Decision: Accepted** (checkpoint 5: review output and gap tests kept as is). **G4: candidate chose "Apply fix"**. See Entry 7.

**Verification:**
- `pytest -q` → `55 passed` (51 original + 4 gap tests). The original tests are unchanged.
- G4 was reproduced with:
  ```
  Offering.prerequisites = ['0', '1', 'C', 'S']
  Learner.completed       = ['0', '1', 'C', 'S']
  x eligible? True (silently true via character sets)
  ```

---

## Entry 7: Step 5b, G4 fix (constructor validation)

**Activity:** Bug fix, with the regression test written first.

**Prompt:** At checkpoint 5 the candidate chose "Apply fix (Recommended)" for G4: the constructors must raise `ValueError` for a bare string, or for empty or non-string course codes.

**AI output:**
- **Red:** 17 regression cases were added to `tests/test_review_gaps.py`. Bad `prerequisites` and bad `completed` values (8 each, including `"CS101"`, `b"CS101"`, `[""]`, `[None]`, `None`, `5`) must raise `ValueError`. Valid lists must be accepted, with whitespace stripped. Before the fix, 17 failed and 4 passed.
- **Green:**
  - `normalise_courses` moved from `service.py` to `models.py`, so the two constructors and `set_completed_courses` share one validation rule.
  - `Offering.__post_init__` and `Learner.__post_init__` now raise `ValueError` for invalid input.
- DESIGN.md §2 notes the constructor validation.

**Decision: Accepted** (checkpoint 5b, no changes).

**Verification:**
- `pytest -q` → **72 passed** (55 + 17 new). No earlier test was changed.
- Probe: `Offering(..., prerequisites='CS101')` → `ValueError: prerequisites must be a collection of non-empty course codes, got 'CS101'`.
- Mutation check re-run after the refactor: **9/9 mutants still caught**. M9 now targets the shared helper in `models.py`, and the script was updated to find each pattern in either file.

---

## Entry 8: Step 6, interactive CLI and seed data

**Activity:** Code generation for a thin adapter, with adapter tests and a manual smoke test.

**Prompt:** "Accepted" at checkpoint 5b, which approved Step 6: an interactive CLI over `EnrollmentService` with the commands in DESIGN §4, plus the demo data in DESIGN §8.

**AI output:**
- `waitlist/seed.py`: `demo_service()` with CS201, capacity 2, prerequisite CS101, and learners alice–frank.
- `waitlist/cli.py`: `WaitlistShell` built on the standard library's `cmd.Cmd`.
  - Commands: `enroll`, `drop`, `completed`, `status`, `learners`, `help`, `quit`/`exit`/EOF.
  - Input is split on whitespace, so learner IDs are trimmed here, as agreed at checkpoint 4.
  - The CLI checks usage and argument counts and prints `[STATUS] message`. It contains no business rules.
  - In non-interactive mode (piped input) it hides the prompt and intro so transcripts stay clean.
- `waitlist/__main__.py`: lets you start the CLI with `python -m waitlist`.
- `tests/test_cli.py` (8 tests): the full flow, the prerequisite failure and the `completed` command, clearing courses, usage errors not reaching the service, unknown commands, the learners table, results matching the service's statuses, and `quit`.

**AI-chosen details worth reviewing:**
- `emptyline()` is overridden. By default `cmd.Cmd` **repeats the last command** when you press Enter on an empty line, which would silently send a second `drop`. A test covers this.
- `completed <id>` with no courses clears the learner's completed courses.

**Decision: Accepted.** At checkpoint 6 the candidate first selected "Edited". When asked what to change, they replied "It looks good lets move to next step". No edits were made, so this is recorded as Accepted.

**Verification:**
- `pytest -q` → **80 passed** (72 + 8 CLI tests).
- Manual smoke run: piped commands through `python -m waitlist`. Excerpt:
  ```
  [UPDATED] carol completed courses set to ['MATH100'].
  [DROPPED] alice dropped. Promoted from waitlist: dave. Skipped (prerequisites not met, kept in place): carol.
  Enrolled (2): bob, dave
  Waitlist (1): 1. carol
  [UPDATED] carol completed courses set to ['CS101'].
  [DROPPED] bob dropped. Promoted from waitlist: carol.
  [NOT_ENROLLED] bob is not enrolled or waitlisted; nothing to drop.
  [UNKNOWN_LEARNER] Unknown learner 'zoe'.
  Usage: enroll <learner_id>
  ```
- **Not verified:** interactive (TTY) mode with a real keyboard. Only piped-stdin mode was exercised. Both use the same command handlers; only the prompt and intro text differ.

---

## Entry 9: Step 7, minimal web UI (standard library)

**Activity:** Code generation for a thin HTTP adapter and page, debugging a flaky test, browser verification.

**Prompt:** "It looks good lets move to next step" after checkpoint 6, which approved Step 7: a minimal web UI using only the standard library, per DESIGN §1/§4, documented as a deviation from the brief.

**AI output:**
- `waitlist/web.py`:
  - `ThreadingHTTPServer` (subclassed as `WaitlistHTTPServer`).
  - Routes `GET /`, `GET /state`, `POST /enroll|/drop|/completed`.
  - Status → HTTP mapping: 200 for success, 400 INVALID_REQUEST, 404 UNKNOWN_LEARNER, 409 for the others.
  - Bodies over 16 KB are rejected, and the body must be a JSON object.
  - Learner IDs are trimmed in this adapter, not in the service.
  - Binds to `127.0.0.1` by default.
  - A single inline HTML/CSS/JS page. All dynamic text is inserted with `textContent`, never `innerHTML`, so learner IDs and echoed input can't inject markup.
- Run with `python -m waitlist.web [--host --port]`.
- `tests/test_web.py`: 10 tests (17 cases; checkpoint 7's question wrongly said 19, corrected in Step 8) over real HTTP on a port the OS assigns. They cover:
  - the page is served
  - the HTTP code mapping and the state
  - `/completed` promoting a skipped learner
  - learner ID trimming
  - 5 kinds of malformed body: 400, with no state change
  - invalid fields
  - a bare-string `courses`
  - an oversized body
  - unknown paths: 404
  - **40 simultaneous HTTP enrolls** against capacity 5

**Problem found during verification, then diagnosed and fixed:**
- **Symptom:** the HTTP concurrency test failed in about 1 of 4 full-suite runs but passed when run on its own. The failed run showed `{'ENROLLED': 5, 'WAITLISTED': <35}`.
- **Diagnosis:** the captured thread errors showed `ConnectionRefusedError: [WinError 10061]`. Python's `socketserver` default `request_queue_size` is **5**, so a burst of 40 connections overflowed the listen queue and some requests never reached the service. Capacity was never exceeded (still exactly 5 ENROLLED), so the enrollment logic was correct. The fault was in the transport layer.
- **Fix:**
  1. `WaitlistHTTPServer.request_queue_size = 128`.
  2. The test now records transport errors and asserts there are none, rather than letting worker threads die silently.
  3. Test servers poll with `poll_interval=0.05`, which cut the full suite from about 11 s to about 1.5 s.
- **Control check:** a throwaway plugin forced the backlog back to 5. The full suite then **failed 12 of 15 runs** (WinError 10061/10053). With the fix it **passed 10 of 10**. This confirms the diagnosis rather than just re-running until green.

**Browser verification (headless Chromium, browser-automation skill):**
- The page was driven through its own forms: enroll alice, bob, carol; drop alice twice. Results:
  - Messages shown, in order: `200 ENROLLED` ×2, `200 WAITLISTED … position 1`, `200 DROPPED … Promoted from waitlist: carol`, `409 NOT_ENROLLED`.
  - Tables after the drops: Enrolled = bob, carol; Waitlist empty; seats "0 of 2 seats open"; 6 learner rows.
- The screenshot was checked by eye. The layout was fine, but the courses placeholder was clipped. It was shortened, and the hint moved to a `title` tooltip.
- The console showed a 404 for `/favicon.ico` (confirmed in the server log). It was removed with `<link rel="icon" href="data:,">`. On re-run, the only console entry is the **intended** 409 from the repeated drop.

**Decision: Accepted** (checkpoint 7, no changes; localhost-only default and the 16 KB body limit were explicitly accepted).

**Verification:**
- `pytest -q` → **97 passed in 1.48s** (80 + 17 web cases).
- curl smoke against a real server process (`python -m waitlist.web --port 8765`). Every endpoint returned the expected status and body: skip-and-keep showed `"promoted": ["dave"], "skipped": ["carol"]`, a repeated drop gave 409, and a malformed body gave 400.
- Headless browser run as described above. The server processes were stopped afterwards.

---

## Entry 10: Step 8, README, limitations, final verification

**Activity:** Documentation, plus a final verification run of the documented commands.

**Prompt:** "Accepted" at checkpoint 7, which approved Step 8: a README with setup, run and test commands and a limitations section, then a final full test run as evidence.

**AI output:**
- `README.md`, containing:
  - a map of deliverables to files
  - the policy summary
  - venv setup outside OneDrive, for PowerShell and Git Bash
  - test commands and what each test file covers
  - how to run the CLI and the web UI, with the web UI's deviation from the brief stated
  - **12 limitations and follow-up risks**, grouped as persistence/concurrency, waitlist policy, interfaces and verification gaps
- Correction to Entry 9: the web test count is 17 cases, not 19 as stated in the checkpoint 7 question. The total of 97 was always correct.

**Decision:** _Pending candidate choice at checkpoint 8._

**Final verification evidence.** The commands were run exactly as written in the README, with the venv activated:
```
$ python --version
Python 3.14.4
$ python -m pytest -v        (cases per file)
   10 tests/test_enroll.py
    9 tests/test_drop_promote.py
   29 tests/test_invalid.py
    3 tests/test_concurrency.py
   21 tests/test_review_gaps.py
    8 tests/test_cli.py
   17 tests/test_web.py
============================= 97 passed in 1.44s ==============================
$ printf 'enroll alice\nenroll bob\nenroll carol\ndrop alice\nstatus\n' | python -m waitlist
[ENROLLED] alice enrolled.
[ENROLLED] bob enrolled.
[WAITLISTED] Course full; carol waitlisted at position 1.
[DROPPED] alice dropped. Promoted from waitlist: carol.
CS201 Data Structures | capacity 2 | seats available 0
Prerequisites: CS101
Enrolled (2): bob, carol
Waitlist (0): -
$ python -m waitlist.web --help
usage: python.exe -m waitlist.web [-h] [--host HOST] [--port PORT]
```

## Summary of AI contribution vs. candidate decisions

| Step | AI produced | Candidate decision |
|---|---|---|
| Plan | Plan, 17 assumptions, questions | **Edited**: skip-but-keep (not remove), web UI added, venv moved outside OneDrive, checkpoint format |
| 1 Setup | Repo, venv, record file | Accepted |
| 2 Design | DESIGN.md (R1–R12, I1–I6) | Accepted |
| 3 Tests | 51 test cases written before the code | Accepted |
| 4 Implementation | Service and models | Accepted |
| 5 Review | Mutation check (9/9 caught), 4 gap tests, G4 finding | Accepted; **chose to apply the G4 fix** |
| 5b G4 fix | Constructor validation, 17 regression cases | Accepted |
| 6 CLI | `cmd.Cmd` shell, 8 tests | Selected Edited, then confirmed no changes, so recorded as Accepted |
| 7 Web UI | Standard-library server and page, 17 cases, backlog fix, browser check | Accepted |
| 8 Docs | README and limitations | _pending_ |

**What the AI got wrong or missed and corrected itself, with evidence:**
- The first draft of DESIGN.md had an unclear definition of "skipped".
- The constructor bare-string bug (G4).
- The HTTP backlog flakiness, confirmed with a 12/15-failure control.
- A clipped placeholder and a favicon 404 on the web page.
- A miscounted test total in the checkpoint 7 question (said 19 web cases; there are 17).

**What the candidate changed:** the ineligible-learner policy (skip-but-keep instead of skip-and-remove), adding a web UI against the AI's scope warning, the venv location, and the checkpoint workflow.
