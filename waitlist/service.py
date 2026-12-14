"""EnrollmentService: the only place holding rules and state (DESIGN.md §1, §3, §5).

Every public method holds one lock for its whole check-then-act sequence (§7),
so commands are atomic and snapshots are consistent.
"""
import dataclasses
import threading
from collections import OrderedDict
from types import MappingProxyType
from typing import Any, Dict, Iterable, List, Optional, Tuple

from waitlist.models import Learner, Offering, Result, Snapshot, Status


class EnrollmentService:
    def __init__(self, offering: Offering, learners: Iterable[Learner]) -> None:
        self._offering = offering
        self._learners: Dict[str, Learner] = {}
        for learner in learners:
            if learner.learner_id in self._learners:
                raise ValueError(f"duplicate learner id {learner.learner_id!r}")
            self._learners[learner.learner_id] = learner
        # dict, not set, so snapshot() can report the order seats were taken
        self._enrolled: Dict[str, None] = {}
        self._waitlist: "OrderedDict[str, None]" = OrderedDict()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ commands

    def enroll(self, learner_id: Any) -> Result:
        with self._lock:
            error = self._check_learner(learner_id)
            if error:
                return error
            if learner_id in self._enrolled:
                return Result(Status.ALREADY_ENROLLED, learner_id, f"{learner_id} is already enrolled.")
            if learner_id in self._waitlist:
                pos = self._waitlist_position(learner_id)
                return Result(
                    Status.ALREADY_WAITLISTED, learner_id,
                    f"{learner_id} is already on the waitlist (position {pos}).",
                )
            missing = self._missing_prerequisites(learner_id)
            if missing:
                return Result(
                    Status.PREREQ_NOT_MET, learner_id,
                    f"{learner_id} is missing prerequisite(s): {', '.join(sorted(missing))}.",
                )
            if self._seats_available() > 0:
                self._enrolled[learner_id] = None
                return Result(Status.ENROLLED, learner_id, f"{learner_id} enrolled.")
            self._waitlist[learner_id] = None
            return Result(
                Status.WAITLISTED, learner_id,
                f"Course full; {learner_id} waitlisted at position {len(self._waitlist)}.",
            )

    def drop(self, learner_id: Any) -> Result:
        with self._lock:
            error = self._check_learner(learner_id)
            if error:
                return error
            if learner_id in self._enrolled:
                del self._enrolled[learner_id]
                promoted, skipped = self._fill_open_seats()
                return Result(
                    Status.DROPPED, learner_id,
                    f"{learner_id} dropped." + _promotion_note(promoted, skipped),
                    promoted, skipped,
                )
            if learner_id in self._waitlist:
                del self._waitlist[learner_id]
                return Result(Status.LEFT_WAITLIST, learner_id, f"{learner_id} left the waitlist.")
            return Result(
                Status.NOT_ENROLLED, learner_id,
                f"{learner_id} is not enrolled or waitlisted; nothing to drop.",
            )

    def set_completed_courses(self, learner_id: Any, courses: Any) -> Result:
        with self._lock:
            error = self._check_learner(learner_id)
            if error:
                return error
            normalised = _normalise_courses(courses)
            if normalised is None:
                return Result(
                    Status.INVALID_REQUEST, learner_id,
                    "courses must be a list of non-empty course codes.",
                )
            self._learners[learner_id] = dataclasses.replace(
                self._learners[learner_id], completed=normalised
            )
            # R11: enrolled learners are never removed. R10: this may promote.
            promoted, skipped = self._fill_open_seats()
            return Result(
                Status.UPDATED, learner_id,
                f"{learner_id} completed courses set to {sorted(normalised) or 'none'}."
                + _promotion_note(promoted, skipped),
                promoted, skipped,
            )

    # ------------------------------------------------------------------ queries

    def snapshot(self) -> Snapshot:
        with self._lock:
            return Snapshot(
                offering_code=self._offering.code,
                title=self._offering.title,
                capacity=self._offering.capacity,
                seats_available=self._seats_available(),
                prerequisites=self._offering.prerequisites,
                enrolled=tuple(self._enrolled),
                waitlist=tuple(self._waitlist),
                learners=MappingProxyType(
                    {lid: l.completed for lid, l in self._learners.items()}
                ),
            )

    # ------------------------------------------------------------------ internals
    # All helpers below assume the caller already holds self._lock.

    def _check_learner(self, learner_id: Any) -> Optional[Result]:
        if not isinstance(learner_id, str) or not learner_id.strip():
            return Result(
                Status.INVALID_REQUEST, None,
                f"learner_id must be a non-empty string, got {learner_id!r}.",
            )
        if learner_id not in self._learners:
            return Result(Status.UNKNOWN_LEARNER, learner_id, f"Unknown learner {learner_id!r}.")
        return None

    def _seats_available(self) -> int:
        return self._offering.capacity - len(self._enrolled)

    def _missing_prerequisites(self, learner_id: str):
        return self._offering.prerequisites - self._learners[learner_id].completed

    def _waitlist_position(self, learner_id: str) -> int:
        return list(self._waitlist).index(learner_id) + 1

    def _fill_open_seats(self) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
        """DESIGN.md §5: promote the earliest *currently eligible* waiter per open seat.

        Ineligible waiters are skipped but keep their place in the queue.
        """
        promoted: List[str] = []
        skipped: Dict[str, None] = {}  # ordered set: each skipped learner once
        while self._seats_available() > 0:
            candidate = None
            for lid in self._waitlist:
                if not self._missing_prerequisites(lid):
                    candidate = lid
                    break
                skipped[lid] = None
            if candidate is None:
                break  # only ineligible learners waiting: the seat stays open
            del self._waitlist[candidate]
            self._enrolled[candidate] = None
            promoted.append(candidate)
        return tuple(promoted), tuple(skipped)


def _normalise_courses(courses: Any):
    """Return a frozenset of stripped course codes, or None if the input is invalid."""
    if isinstance(courses, (str, bytes)):
        return None  # a bare "CS101" must not become {"C", "S", "1", "0"}
    try:
        items = list(courses)
    except TypeError:
        return None
    if not all(isinstance(c, str) and c.strip() for c in items):
        return None
    return frozenset(c.strip() for c in items)


def _promotion_note(promoted: Tuple[str, ...], skipped: Tuple[str, ...]) -> str:
    note = ""
    if promoted:
        note += f" Promoted from waitlist: {', '.join(promoted)}."
    if skipped:
        note += f" Skipped (prerequisites not met, kept in place): {', '.join(skipped)}."
    return note
