"""Shared fixtures and an independent invariant checker (DESIGN.md §6).

The checker recomputes eligibility in test code from the snapshot's raw data
rather than trusting any eligibility logic in the service.
"""
from typing import Dict, Iterable

import pytest

from waitlist.models import Learner, Offering, Status
from waitlist.service import EnrollmentService

SUCCESS = {
    Status.ENROLLED,
    Status.WAITLISTED,
    Status.DROPPED,
    Status.LEFT_WAITLIST,
    Status.UPDATED,
}


def make_service(
    capacity: int,
    learners: Dict[str, Iterable[str]],
    prerequisites: Iterable[str] = ("CS101",),
) -> EnrollmentService:
    """Build a service. `learners` maps learner_id to completed course codes."""
    offering = Offering(
        code="CS201",
        title="Data Structures",
        capacity=capacity,
        prerequisites=frozenset(prerequisites),
    )
    people = [
        Learner(learner_id=lid, name=lid.title(), completed=frozenset(done))
        for lid, done in learners.items()
    ]
    return EnrollmentService(offering, people)


def eligible_ids(snap) -> set:
    return {
        lid for lid, done in snap.learners.items() if snap.prerequisites <= done
    }


def assert_invariants(svc: EnrollmentService) -> None:
    snap = svc.snapshot()
    enrolled, waitlist = list(snap.enrolled), list(snap.waitlist)

    # I1 capacity bounds, and seats_available is consistent
    assert 0 <= len(enrolled) <= snap.capacity
    assert snap.seats_available == snap.capacity - len(enrolled)
    # I2 disjoint
    assert not set(enrolled) & set(waitlist)
    # I3 no duplicates
    assert len(enrolled) == len(set(enrolled))
    assert len(waitlist) == len(set(waitlist))
    # I4 only known learners
    assert set(enrolled) | set(waitlist) <= set(snap.learners)
    # I5 if a seat is open, nobody waiting is currently eligible
    if snap.seats_available > 0:
        assert not set(waitlist) & eligible_ids(snap)


def state(svc: EnrollmentService):
    """The parts of state that I6 says must not change on a failed command."""
    snap = svc.snapshot()
    return (tuple(snap.enrolled), tuple(snap.waitlist), snap.seats_available)


def assert_rejected_without_change(svc, action, expected_status):
    """Run `action`, expect `expected_status`, and check I6 (no state change)."""
    before = state(svc)
    result = action()
    assert result.status is expected_status, result
    assert result.promoted == ()
    assert state(svc) == before
    assert_invariants(svc)
    return result


@pytest.fixture
def svc2():
    """Capacity 2; alice..dave eligible, erin/frank ineligible."""
    return make_service(
        2,
        {
            "alice": {"CS101"},
            "bob": {"CS101"},
            "carol": {"CS101"},
            "dave": {"CS101"},
            "erin": set(),
            "frank": {"MATH100"},
        },
    )
