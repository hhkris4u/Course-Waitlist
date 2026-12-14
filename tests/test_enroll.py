"""Enrollment: capacity, waitlisting, duplicates, prerequisites (AC1, AC2, AC4)."""
from waitlist.models import Status

from conftest import assert_invariants, assert_rejected_without_change, make_service


def test_enroll_succeeds_when_capacity_remains(svc2):  # AC1, R3
    r = svc2.enroll("alice")
    assert r.status is Status.ENROLLED
    snap = svc2.snapshot()
    assert snap.enrolled == ("alice",)
    assert snap.waitlist == ()
    assert snap.seats_available == 1
    assert_invariants(svc2)


def test_full_course_waitlists_eligible_learner(svc2):  # AC2, R4
    svc2.enroll("alice")
    svc2.enroll("bob")
    r = svc2.enroll("carol")
    assert r.status is Status.WAITLISTED
    snap = svc2.snapshot()
    assert snap.enrolled == ("alice", "bob")
    assert snap.waitlist == ("carol",)
    assert snap.seats_available == 0
    assert_invariants(svc2)


def test_waitlist_keeps_arrival_order(svc2):  # R4
    for lid in ["alice", "bob", "dave", "carol"]:
        svc2.enroll(lid)
    assert svc2.snapshot().waitlist == ("dave", "carol")


def test_duplicate_enroll_of_enrolled_learner_creates_no_record(svc2):  # AC2, R5
    svc2.enroll("alice")
    assert_rejected_without_change(
        svc2, lambda: svc2.enroll("alice"), Status.ALREADY_ENROLLED
    )
    assert svc2.snapshot().enrolled == ("alice",)


def test_duplicate_enroll_of_waitlisted_learner_keeps_position(svc2):  # AC2, R5
    for lid in ["alice", "bob", "carol", "dave"]:
        svc2.enroll(lid)
    assert_rejected_without_change(
        svc2, lambda: svc2.enroll("carol"), Status.ALREADY_WAITLISTED
    )
    assert svc2.snapshot().waitlist == ("carol", "dave")


def test_prereq_failure_with_seats_available_is_not_enrolled(svc2):  # AC4, R2
    r = assert_rejected_without_change(
        svc2, lambda: svc2.enroll("erin"), Status.PREREQ_NOT_MET
    )
    assert "CS101" in r.message  # tells the learner what is missing
    assert svc2.snapshot().seats_available == 2


def test_prereq_failure_when_full_is_not_waitlisted(svc2):  # AC4, R2
    svc2.enroll("alice")
    svc2.enroll("bob")
    assert_rejected_without_change(
        svc2, lambda: svc2.enroll("frank"), Status.PREREQ_NOT_MET
    )
    assert svc2.snapshot().waitlist == ()


def test_all_listed_prerequisites_are_required():  # R1
    svc = make_service(
        3,
        {"partial": {"CS101"}, "full": {"CS101", "MATH100", "EXTRA"}},
        prerequisites=("CS101", "MATH100"),
    )
    assert svc.enroll("partial").status is Status.PREREQ_NOT_MET
    assert svc.enroll("full").status is Status.ENROLLED
    assert_invariants(svc)


def test_offering_without_prerequisites_admits_anyone():  # R1 (empty set)
    svc = make_service(1, {"newbie": set()}, prerequisites=())
    assert svc.enroll("newbie").status is Status.ENROLLED


def test_reenroll_after_drop_is_a_new_request_at_back_of_queue(svc2):  # R9
    for lid in ["alice", "bob", "carol"]:
        svc2.enroll(lid)
    svc2.drop("alice")  # carol promoted; enrolled = bob, carol
    r = svc2.enroll("alice")
    assert r.status is Status.WAITLISTED
    svc2.enroll("dave")
    assert svc2.snapshot().waitlist == ("alice", "dave")
    assert_invariants(svc2)
