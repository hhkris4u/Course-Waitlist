"""Data model (DESIGN.md §2). Immutable value objects; Python 3.9 compatible."""
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, FrozenSet, Mapping, Optional, Tuple


class Status(str, Enum):
    # success outcomes
    ENROLLED = "ENROLLED"
    WAITLISTED = "WAITLISTED"
    DROPPED = "DROPPED"
    LEFT_WAITLIST = "LEFT_WAITLIST"
    UPDATED = "UPDATED"
    # rejected outcomes: state is unchanged (I6)
    ALREADY_ENROLLED = "ALREADY_ENROLLED"
    ALREADY_WAITLISTED = "ALREADY_WAITLISTED"
    PREREQ_NOT_MET = "PREREQ_NOT_MET"
    NOT_ENROLLED = "NOT_ENROLLED"
    UNKNOWN_LEARNER = "UNKNOWN_LEARNER"
    INVALID_REQUEST = "INVALID_REQUEST"

    @property
    def ok(self) -> bool:
        return self in _SUCCESS


_SUCCESS = frozenset(
    {Status.ENROLLED, Status.WAITLISTED, Status.DROPPED, Status.LEFT_WAITLIST, Status.UPDATED}
)


def normalise_courses(courses: Any) -> Optional[FrozenSet[str]]:
    """Return a frozenset of stripped course codes, or None if the input is invalid.

    Shared by the constructors and EnrollmentService.set_completed_courses (G4).
    """
    if isinstance(courses, (str, bytes)):
        return None  # a bare "CS101" must not become {"C", "S", "1", "0"}
    try:
        items = list(courses)
    except TypeError:
        return None
    if not all(isinstance(c, str) and c.strip() for c in items):
        return None
    return frozenset(c.strip() for c in items)


def _require_courses(value: Any, field_name: str) -> FrozenSet[str]:
    courses = normalise_courses(value)
    if courses is None:
        raise ValueError(f"{field_name} must be a collection of non-empty course codes, got {value!r}")
    return courses


@dataclass(frozen=True)
class Offering:
    code: str
    title: str
    capacity: int
    prerequisites: FrozenSet[str] = frozenset()

    def __post_init__(self) -> None:
        # bool is a subclass of int, so it is rejected explicitly.
        if isinstance(self.capacity, bool) or not isinstance(self.capacity, int):
            raise ValueError(f"capacity must be an int, got {self.capacity!r}")
        if self.capacity < 1:
            raise ValueError(f"capacity must be >= 1, got {self.capacity}")
        object.__setattr__(
            self, "prerequisites", _require_courses(self.prerequisites, "prerequisites")
        )


@dataclass(frozen=True)
class Learner:
    learner_id: str
    name: str
    completed: FrozenSet[str] = frozenset()

    def __post_init__(self) -> None:
        object.__setattr__(self, "completed", _require_courses(self.completed, "completed"))


@dataclass(frozen=True)
class Result:
    status: Status
    learner_id: Optional[str]
    message: str
    promoted: Tuple[str, ...] = ()
    skipped: Tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.status.ok

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "status": self.status.value,
            "learner_id": self.learner_id,
            "message": self.message,
            "promoted": list(self.promoted),
            "skipped": list(self.skipped),
        }


@dataclass(frozen=True)
class Snapshot:
    """A consistent, read-only copy of the service state."""

    offering_code: str
    title: str
    capacity: int
    seats_available: int
    prerequisites: FrozenSet[str]
    enrolled: Tuple[str, ...]  # in the order seats were taken
    waitlist: Tuple[str, ...]  # FIFO
    learners: Mapping[str, FrozenSet[str]]  # learner_id -> completed courses

    def to_dict(self) -> Dict[str, Any]:
        return {
            "offering": {"code": self.offering_code, "title": self.title},
            "capacity": self.capacity,
            "seats_available": self.seats_available,
            "prerequisites": sorted(self.prerequisites),
            "enrolled": list(self.enrolled),
            "waitlist": list(self.waitlist),
            "learners": {
                lid: {
                    "completed": sorted(done),
                    "eligible": self.prerequisites <= done,
                }
                for lid, done in self.learners.items()
            },
        }
