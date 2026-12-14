"""Invalid requests and repeated drops leave state untouched (AC5, I6)."""
import pytest

from waitlist.models import Learner, Offering, Status
from waitlist.service import EnrollmentService

from conftest import assert_rejected_without_change


@pytest.fixture
def busy(svc2):
    """Full course with one learner waiting, so any corruption is visible."""
    for lid in ["alice", "bob", "carol"]:
        svc2.enroll(lid)
    return svc2


BAD_IDS = ["", "   ", None, 123, ["alice"]]


@pytest.mark.parametrize("bad", BAD_IDS)
def test_enroll_invalid_id(busy, bad):
    assert_rejected_without_change(busy, lambda: busy.enroll(bad), Status.INVALID_REQUEST)


@pytest.mark.parametrize("bad", BAD_IDS)
def test_drop_invalid_id(busy, bad):
    assert_rejected_without_change(busy, lambda: busy.drop(bad), Status.INVALID_REQUEST)


def test_enroll_unknown_learner(busy):
    assert_rejected_without_change(busy, lambda: busy.enroll("zoe"), Status.UNKNOWN_LEARNER)


def test_drop_unknown_learner(busy):
    assert_rejected_without_change(busy, lambda: busy.drop("zoe"), Status.UNKNOWN_LEARNER)


def test_drop_known_learner_never_enrolled(busy):  # R8
    assert_rejected_without_change(busy, lambda: busy.drop("dave"), Status.NOT_ENROLLED)


def test_repeated_drop_is_rejected_and_promotes_nobody_twice(busy):  # AC5, R8
    first = busy.drop("alice")
    assert first.status is Status.DROPPED and first.promoted == ("carol",)
    assert_rejected_without_change(busy, lambda: busy.drop("alice"), Status.NOT_ENROLLED)


def test_repeated_drop_of_waitlisted_learner(busy):  # R7 then R8
    assert busy.drop("carol").status is Status.LEFT_WAITLIST
    assert_rejected_without_change(busy, lambda: busy.drop("carol"), Status.NOT_ENROLLED)


@pytest.mark.parametrize("bad", ["CS101", [""], ["  "], [None], [1], None, 5])
def test_set_completed_invalid_courses(busy, bad):
    before = busy.snapshot().learners["carol"]
    assert_rejected_without_change(
        busy, lambda: busy.set_completed_courses("carol", bad), Status.INVALID_REQUEST
    )
    assert busy.snapshot().learners["carol"] == before


def test_set_completed_unknown_learner(busy):
    assert_rejected_without_change(
        busy, lambda: busy.set_completed_courses("zoe", ["CS101"]), Status.UNKNOWN_LEARNER
    )


@pytest.mark.parametrize("capacity", [0, -1, 1.5, True, "2"])
def test_offering_rejects_bad_capacity(capacity):
    with pytest.raises(ValueError):
        Offering(code="CS201", title="DS", capacity=capacity, prerequisites=frozenset())


def test_service_rejects_duplicate_learner_ids():
    offering = Offering(code="CS201", title="DS", capacity=1, prerequisites=frozenset())
    twins = [Learner("x", "X", frozenset()), Learner("x", "X2", frozenset())]
    with pytest.raises(ValueError):
        EnrollmentService(offering, twins)
