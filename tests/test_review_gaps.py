"""Gap tests added during the Step 5 independent review (AI_USE_RECORD entry 6)."""
import pytest

from waitlist.models import Status

from conftest import assert_invariants


def test_snapshot_is_a_point_in_time_copy(svc2):  # G1
    svc2.enroll("alice")
    snap = svc2.snapshot()
    svc2.enroll("bob")
    svc2.set_completed_courses("alice", [])
    assert snap.enrolled == ("alice",)
    assert snap.seats_available == 1
    assert snap.learners["alice"] == frozenset({"CS101"})
    with pytest.raises(TypeError):
        snap.learners["alice"] = frozenset()  # read-only mapping


def test_eligible_waiter_ahead_of_ineligible_one_is_promoted_without_skips(svc2):  # G2
    for lid in ["alice", "bob", "carol", "dave"]:
        svc2.enroll(lid)  # waitlist: carol, dave
    svc2.set_completed_courses("dave", [])  # the one *behind* becomes ineligible
    r = svc2.drop("alice")
    assert r.promoted == ("carol",)
    assert r.skipped == ()  # dave was never examined
    assert svc2.snapshot().waitlist == ("dave",)
    assert_invariants(svc2)


def _all_outcomes(svc):
    """Produce at least one result of every status (G3)."""
    return [
        svc.enroll("alice"),                     # ENROLLED
        svc.enroll("bob"),                       # ENROLLED
        svc.enroll("carol"),                     # WAITLISTED
        svc.enroll("alice"),                     # ALREADY_ENROLLED
        svc.enroll("carol"),                     # ALREADY_WAITLISTED
        svc.enroll("erin"),                      # PREREQ_NOT_MET
        svc.enroll("zoe"),                       # UNKNOWN_LEARNER
        svc.enroll(""),                          # INVALID_REQUEST
        svc.drop("dave"),                        # NOT_ENROLLED
        svc.drop("carol"),                       # LEFT_WAITLIST
        svc.drop("bob"),                         # DROPPED
        svc.set_completed_courses("erin", ["CS101"]),  # UPDATED
    ]


def test_every_result_is_clear(svc2):  # G3, AC5 "clear results"
    results = _all_outcomes(svc2)
    assert {r.status for r in results} == set(Status)  # every status exercised
    for r in results:
        assert r.message.strip(), r
        assert r.ok is r.status.ok
        assert r.to_dict()["status"] == r.status.value
    assert [r.ok for r in results if not r.ok] == [False] * 6


def test_enrolled_learner_who_lost_eligibility_can_still_drop(svc2):  # G5, R11 + R6
    for lid in ["alice", "bob", "carol"]:
        svc2.enroll(lid)
    svc2.set_completed_courses("alice", [])
    r = svc2.drop("alice")
    assert r.status is Status.DROPPED
    assert r.promoted == ("carol",)
    assert_invariants(svc2)


# G4: constructors must not silently split a bare string into characters.
@pytest.mark.parametrize("bad", ["CS101", b"CS101", [""], ["  "], [None], [1], None, 5])
def test_offering_rejects_bad_prerequisites(bad):
    from waitlist.models import Offering

    with pytest.raises(ValueError):
        Offering(code="CS201", title="DS", capacity=1, prerequisites=bad)


@pytest.mark.parametrize("bad", ["CS101", b"CS101", [""], ["  "], [None], [1], None, 5])
def test_learner_rejects_bad_completed_courses(bad):
    from waitlist.models import Learner

    with pytest.raises(ValueError):
        Learner(learner_id="x", name="X", completed=bad)


def test_constructors_strip_and_accept_valid_course_lists():
    from waitlist.models import Learner, Offering

    assert Offering("CS201", "DS", 1, [" CS101 "]).prerequisites == frozenset({"CS101"})
    assert Learner("x", "X", ("CS101", "MATH100")).completed == frozenset({"CS101", "MATH100"})
    assert Learner("x", "X").completed == frozenset()
