# Course Waitlist

This project handles enrollment, dropping and first-come-first-served (FIFO) waitlist promotion for **one course offering**. No starter project was supplied, so it follows the brief's fallback: an in-memory Python service with an interactive CLI and a minimal web UI.

| Deliverable | Where |
|---|---|
| Service code | [waitlist/](waitlist/): `service.py` holds all the rules; `models.py`, `cli.py`, `web.py`, `seed.py` |
| Automated tests | [tests/](tests/): 97 test cases |
| Design specification | [DESIGN.md](DESIGN.md) |
| AI prompt and use record | [AI_USE_RECORD.md](AI_USE_RECORD.md): one entry per step, each with the candidate's Accepted/Edited/Rejected decision and verification evidence |
| Setup, run and test commands | This file |
| Limitations and follow-up risks | [Limitations](#limitations-and-follow-up-risks) below |

## Policy

- **Prerequisites:** a learner is eligible only if they have completed **every** listed prerequisite. The demo course is CS201 (capacity 2), which requires CS101.
- **Ineligible learners can't enroll.** They are neither enrolled nor waitlisted (`PREREQ_NOT_MET`).
- **Full course:** an eligible learner joins the end of the waitlist. Repeat requests change nothing.
- **When a seat opens, it goes to the earliest waitlisted learner who is eligible at that moment.** A waitlisted learner who has since become ineligible is **skipped but keeps their place**. Eligibility is re-checked at every promotion.
- **Changing a learner's completed courses can trigger a promotion** if a seat is open. It never removes a learner who is already enrolled.
- **`drop` works for enrolled and waitlisted learners.** Dropping a seat promotes the next eligible learner. Dropping from the waitlist just removes the learner. A repeated drop returns `NOT_ENROLLED` and changes nothing.

DESIGN.md has the full rules (R1–R12), invariants (I1–I6) and trade-offs.

## Setup

Requires **Python 3.9+**. Development and testing used 3.14.4. Runtime code uses only the standard library; pytest is the only dev dependency.

The virtual environment lives **outside OneDrive**, so sync doesn't churn through thousands of package files.

**PowerShell:**
```powershell
python -m venv $HOME\.venvs\course-waitlist
& $HOME\.venvs\course-waitlist\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```
If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

**Git Bash / macOS / Linux:**
```bash
python -m venv ~/.venvs/course-waitlist
source ~/.venvs/course-waitlist/Scripts/activate   # macOS/Linux: ~/.venvs/course-waitlist/bin/activate
pip install -r requirements-dev.txt
```

Run every command below from the project root, with the venv active.

## Run the tests

```bash
python -m pytest            # whole suite (97 cases, about 1.5 s)
python -m pytest -v         # one line per test
python -m pytest tests/test_concurrency.py tests/test_web.py -v   # concurrency only
```

| File | Covers |
|---|---|
| `test_enroll.py` | Seats available, full course, duplicate requests, prerequisite failure, re-enrolling |
| `test_drop_promote.py` | FIFO promotion, skip-but-keep-place, promotion on eligibility change, leaving the waitlist |
| `test_invalid.py` | Invalid or unknown IDs, repeated drops, bad course lists, bad capacity. Each checks that state is unchanged. |
| `test_concurrency.py` | 50 threads enrolling at once, 20 duplicate enrolls, simultaneous drops. All guarded by the service lock. |
| `test_review_gaps.py` | Tests added during the independent review (Step 5), plus constructor validation |
| `test_cli.py`, `test_web.py` | The CLI and HTTP adapters, including 40 simultaneous HTTP enrolls |

## Run the CLI

```bash
python -m waitlist
```
```
waitlist> enroll alice
[ENROLLED] alice enrolled.
waitlist> status
CS201 Data Structures | capacity 2 | seats available 1
...
```
Commands:
- `enroll <id>`
- `drop <id>`
- `completed <id> [course ...]`: replaces the learner's completed courses. With no courses, it clears them.
- `status`
- `learners`
- `help`
- `quit`

Demo learners:
- `alice`, `bob`, `carol` and `dave` are eligible.
- `erin` and `frank` aren't.

The CLI also accepts piped input, for scripted runs:
```bash
printf 'enroll alice\nenroll bob\nenroll carol\ndrop alice\nstatus\n' | python -m waitlist
```

## Run the web UI

```bash
python -m waitlist.web               # http://127.0.0.1:8000/
python -m waitlist.web --port 8765   # another port
```

The web UI is one page with forms and live tables, plus a JSON API:
- `GET /state`
- `POST /enroll`, `POST /drop` with body `{"learner_id": "alice"}`
- `POST /completed` with body `{"learner_id": "carol", "courses": ["CS101"]}`

Responses use HTTP 200 for success, 400 for invalid requests, 404 for unknown learners and 409 for conflicts such as already enrolled, not enrolled or missing prerequisites.

The server listens on localhost only by default. Stop it with Ctrl+C. The CLI and the web server each keep their **own** in-memory state, which resets when they exit.

> **Note:** the brief says not to add a frontend. The candidate chose to add this minimal web UI anyway. It uses only the standard library and contains no business logic, and deleting `waitlist/web.py` affects nothing else. See DESIGN.md §1.

## Limitations and follow-up risks

These were found within scope during the work.

**Persistence and concurrency**
1. **In-memory only.** All state is lost on restart, and the CLI and web server don't share state.
2. **The lock only works inside one process.** A `threading.Lock` makes each command atomic within one process. Running several workers or instances would need database transactions (for example, locking the offering row with `SELECT … FOR UPDATE`, or a version check), plus a uniqueness constraint on (offering, learner).
3. **Concurrency tests show the lock is needed but can't prove there are no races.** They depend on how threads happen to be scheduled. Removing the lock made all three service-level concurrency tests fail (AI_USE_RECORD Entry 5). Still, a passing run doesn't guarantee that no possible thread ordering is wrong.

**Waitlist policy**

4. **Skip-but-keep-place can leave a seat empty while learners are waiting**, when everyone waiting is ineligible (invariant I5). A learner who never becomes eligible stays in the queue forever. There is no expiry or review, and promotion re-checks them on every opening. Promotion scans the queue, which is fine for one course but O(n) per promotion.
5. **Promotion is immediate and automatic.** There is no notification, no offer to accept or decline within a deadline, and no record of when it happened. A real system would probably need an offer step and a way to notify learners.
6. **Eligibility comes from `set_completed_courses`.** That stands in for a real transcript or records system. There's no history of changes and no audit log.

**Interfaces**

7. **No login or authorisation.** Any caller can enroll, drop or change completed courses for any learner. The web UI has no CSRF protection and listens on localhost only for this reason. Don't expose it with `--host 0.0.0.0` outside a trusted machine.
8. **`ThreadingHTTPServer` is a demo server.** It has no TLS, no rate limiting and no production-grade request handling.
9. **Learner IDs are case-sensitive and trimmed only by the CLI and web UI.** `Alice` and `alice` are different learners.

**Verification gaps**

10. **Only run on Python 3.14.4.** The code avoids features newer than 3.9, but it hasn't been run on 3.9.
11. **The CLI was only exercised with piped input**, never with someone typing at the keyboard. Both modes use the same command handlers.
12. **The web page was verified by one scripted headless-browser run and a screenshot** (AI_USE_RECORD Entry 9). There are no automated browser tests in the suite.

## Repository history

Each step is one commit, and each commit message names its AI_USE_RECORD entry:

```bash
git log --oneline
```
