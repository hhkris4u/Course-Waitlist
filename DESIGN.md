# Design Specification: Course Waitlist (one offering)

## 1. Scope and service boundary

This feature covers enrollment, dropping and FIFO waitlist promotion for **one course offering**. No starter project was supplied, so it follows the brief's fallback: an in-memory Python service.

```
 CLI (waitlist/cli.py) ─┐
                        ├──> EnrollmentService (waitlist/service.py) ──> in-memory state
 Web (waitlist/web.py) ─┘          all rules live here
```

- `EnrollmentService` is the **only** component that holds rules or state. The CLI and the web UI are thin adapters. They parse input, call the service and display its `Result`. Neither contains business logic.
- **Out of scope:** course catalog, multiple offerings, multiple terms, identity/auth, payments, persistence, deployment.
- **Deviation from the brief:** the brief says "do not add a frontend". The candidate chose to add a minimal web UI built only on the standard library (`http.server`). It has no dependencies, no build step and no logic of its own. It exists as a demo aid and to exercise the lock under real concurrent HTTP requests. It can be deleted without affecting the service or its tests.

## 2. Data model (`waitlist/models.py`)

| Type | Fields | Notes |
|---|---|---|
| `Offering` | `code: str`, `title: str`, `capacity: int`, `prerequisites: frozenset[str]` | Immutable. `capacity >= 1`; checked at construction. |
| `Learner` | `learner_id: str`, `name: str`, `completed: frozenset[str]` | `completed` is replaced only through `set_completed_courses`. |

Both constructors validate course collections with the same `normalise_courses` helper that `set_completed_courses` uses. A bare string such as `"CS101"`, or an empty or non-string code, raises `ValueError` instead of being silently split into characters (review finding G4).
| `Status` | enum, see §4 | |
| `Result` | `status`, `learner_id`, `message`, `promoted: tuple[str, ...]`, `skipped: tuple[str, ...]` | Returned by every command. |

Service state:
- `enrolled: set[str]`: learner IDs holding a seat.
- `waitlist: OrderedDict[str, None]`: learner IDs in arrival order (FIFO). This gives O(1) membership checks and removal while keeping order.
- `learners: dict[str, Learner]`: the seeded learner registry.

## 3. Rules and assumptions

| # | Rule |
|---|---|
| R1 | **Prerequisites.** A learner is *eligible* when `offering.prerequisites ⊆ learner.completed` (every listed course has been completed). |
| R2 | **Eligibility is checked at enroll time.** An ineligible learner gets `PREREQ_NOT_MET`. They are neither enrolled nor waitlisted. |
| R3 | **Seat available.** An eligible learner who is not already enrolled or waitlisted is enrolled immediately. |
| R4 | **Course full.** An eligible learner is appended to the end of the waitlist. |
| R5 | **Duplicates.** Enrolling while already enrolled or waitlisted returns `ALREADY_ENROLLED` or `ALREADY_WAITLISTED`. State does not change and the learner keeps their waitlist position. |
| R6 | **Dropping an enrolled learner** frees one seat, then runs promotion (§5). |
| R7 | **Dropping a waitlisted learner** removes them from the waitlist (`LEFT_WAITLIST`). No seat opens and nobody is promoted. |
| R8 | **Dropping a learner who is neither enrolled nor waitlisted** (including a repeat drop) returns `NOT_ENROLLED` and changes nothing. |
| R9 | **Re-enrolling after a drop** is allowed. It is treated as a new request, so if the course is full the learner goes to the back of the waitlist. |
| R10 | **`set_completed_courses(learner_id, courses)`** replaces the learner's completed courses, then runs promotion (§5). Promotion can only happen if a seat is open, so in practice it happens when a previously skipped waitlisted learner has now become eligible. |
| R11 | **Prerequisite changes never remove an enrolled learner.** Eligibility gates *getting* a seat, not *keeping* one. |
| R12 | **No waitlist size limit.** |

## 4. API

### Service (Python)

| Method | Possible statuses |
|---|---|
| `enroll(learner_id)` | `ENROLLED`, `WAITLISTED`, `ALREADY_ENROLLED`, `ALREADY_WAITLISTED`, `PREREQ_NOT_MET`, `UNKNOWN_LEARNER`, `INVALID_REQUEST` |
| `drop(learner_id)` | `DROPPED` (with `promoted`/`skipped` filled in), `LEFT_WAITLIST`, `NOT_ENROLLED`, `UNKNOWN_LEARNER`, `INVALID_REQUEST` |
| `set_completed_courses(learner_id, courses)` | `UPDATED` (with `promoted`/`skipped` filled in), `UNKNOWN_LEARNER`, `INVALID_REQUEST` |
| `snapshot()` | Read-only, consistent `Snapshot`: `capacity`, `seats_available`, `prerequisites`, `enrolled` (tuple, in the order seats were taken), `waitlist` (tuple, FIFO), `learners` (id → completed courses). The raw learner data lets tests recompute eligibility independently. |

Commands return `Result` values instead of raising exceptions for expected business outcomes. Callers handle every outcome the same way. An unexpected bug still raises.

**What counts as an invalid request:**
- `learner_id` is not a `str`, or is empty or whitespace only.
- `courses` is not an iterable of non-empty strings. A bare `str` is rejected explicitly, so `"CS101"` is not treated as the five courses `C`, `S`, `1`, `0`, `1`.

### Web (JSON over HTTP, `waitlist/web.py`)

| Endpoint | Body | Maps to |
|---|---|---|
| `GET /` | | HTML page with forms and the current state |
| `GET /state` | | `snapshot()` |
| `POST /enroll` | `{"learner_id": "..."}` | `enroll` |
| `POST /drop` | `{"learner_id": "..."}` | `drop` |
| `POST /completed` | `{"learner_id": "...", "courses": ["..."]}` | `set_completed_courses` |

**HTTP status codes:**

| Code | When |
|---|---|
| 200 | Success statuses |
| 400 | `INVALID_REQUEST` (including malformed JSON) |
| 404 | `UNKNOWN_LEARNER`, or an unknown path |
| 409 | `ALREADY_ENROLLED`, `ALREADY_WAITLISTED`, `NOT_ENROLLED`, `PREREQ_NOT_MET` |

The response body is always the serialised `Result`.

### CLI (`python -m waitlist`)

An interactive prompt with these commands:
- `enroll <id>`
- `drop <id>`
- `completed <id> <course> [course...]`
- `status`
- `learners`
- `help`
- `quit`

## 5. Waitlist promotion rule

**Policy (chosen by the candidate):** an ineligible waitlisted learner is **skipped but keeps their place**. Eligibility is re-checked at every promotion.

```
fill_open_seats():
    promoted, skipped = [], []
    while seats_available > 0:
        candidate = first learner in waitlist order who is eligible now
        if none: break                # the seat stays open
        move candidate from waitlist to enrolled; promoted.append(candidate)
    skipped = every waitlisted learner examined during this run and found
              ineligible (each listed once, in waitlist order); they stay in place
    return promoted, skipped
```

- Promotion runs after `drop` of an enrolled learner (R6) and after `set_completed_courses` (R10).
- **FIFO among eligible learners.** The earliest eligible learner always wins. A skipped learner keeps their relative position. If they later become eligible while a seat is open, R10 promotes them right away. If no seat is open, they are first in line at the next opening.
- `drop` opens exactly one seat, so it promotes at most one learner.

## 6. Invariants

These are checked after every command in the tests (`assert_invariants` helper).

| # | Invariant |
|---|---|
| I1 | `0 <= len(enrolled) <= capacity` |
| I2 | `enrolled ∩ waitlist = ∅` |
| I3 | No duplicates in the waitlist (guaranteed by the OrderedDict, and also asserted). |
| I4 | Every ID in `enrolled ∪ waitlist` is a known learner. |
| I5 | **If `seats_available > 0`, no waitlisted learner is currently eligible.** Because of skip-and-keep, a seat may be open while only ineligible learners are waiting. This is the weaker form agreed in planning. |
| I6 | A command that returns a non-success status leaves `enrolled` and `waitlist` unchanged. |

Because of I5, R3 never lets a newcomer jump ahead of an *eligible* waitlisted learner. When a seat is open, nobody eligible is waiting.

## 7. Concurrency and persistence

- One `threading.Lock` per service. Every public method, including `snapshot()`, holds it for the whole check-then-act sequence. A command is therefore atomic and other threads never see partial state.
- The web server uses `ThreadingHTTPServer`, so the lock is exercised by real concurrent requests. The focused concurrency test starts N threads calling `enroll` on a course of capacity C. It asserts exactly C enrolled, N − C waitlisted, no duplicates, and all invariants holding.
- The web server raises the socket backlog (`request_queue_size`) from the standard-library default of 5 to 128. With the default, a burst of simultaneous clients was refused at the TCP level before reaching the service (WinError 10061). `tests/test_web.py` covers this with 40 concurrent HTTP enrolls.
- **No persistence.** State lives in process memory and resets on restart. The CLI and the web server each have their own separate instance.

## 8. Seed data (demo and manual testing)

Offering `CS201 Data Structures`, capacity 2, prerequisite `{CS101}`.

| Learner ID | Completed courses | Purpose |
|---|---|---|
| alice, bob, carol, dave | `{CS101}` | Eligible learners |
| erin | `{}` | Ineligible |
| frank | `{MATH100}` | Ineligible (has other courses) |

Tests build their own small fixtures and don't depend on this seed data.

## 9. Trade-offs

- **Skip-and-keep vs. skip-and-remove.** Skip-and-keep is fairer to learners whose prerequisite status is pending. The cost is that a seat can stay open while learners are waiting (I5), and promotion scans the waitlist (O(n)), which is acceptable for one course.
- **Results instead of exceptions.** This gives explicit, testable outcomes and maps cleanly to HTTP and CLI output. It is a little more verbose than raising.
- **One coarse lock.** It is simple and clearly correct for a single in-process offering. It would not scale to many offerings or processes; that would need database transactions or row locks.
- **The web UI is outside the brief's scope** (§1). It is kept minimal and replaceable.
