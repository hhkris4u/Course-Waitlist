"""Dropping and FIFO promotion under the skip-but-keep-place policy (AC3, AC4)."""
from waitlist.models import Status

from conftest import assert_invariants, make_service


def fill(svc, ids):
    for lid in ids:
        svc.enroll(lid)


def test_drop_enrolled_opens_seat_when_no_waitlist(svc2):  # AC3, R6
    fill(svc2, ["alice"])
    r = svc2.drop("alice")
    assert r.status is Status.DROPPED
    assert r.promoted == ()
    assert svc2.snapshot().seats_available == 2
    assert_invariants(svc2)


def test_drop_promotes_earliest_waitlisted_learner(svc2):  # AC3, FIFO
    fill(svc2, ["alice", "bob", "carol", "dave"])
    r = svc2.drop("bob")
    assert r.status is Status.DROPPED
    assert r.promoted == ("carol",)
    snap = svc2.snapshot()
    assert set(snap.enrolled) == {"alice", "carol"}
    assert snap.waitlist == ("dave",)
    assert snap.seats_available == 0
    assert_invariants(svc2)


def test_successive_drops_promote_in_fifo_order():  # AC3, FIFO
    ids = [f"l{i}" for i in range(6)]
    svc = make_service(2, {lid: {"CS101"} for lid in ids})
    fill(svc, ids)  # l0,l1 enrolled; l2..l5 waiting
    promoted = []
    for lid in ["l0", "l1", "l2", "l3"]:
        promoted += svc.drop(lid).promoted
        assert_invariants(svc)
    assert promoted == ["l2", "l3", "l4", "l5"]


def test_ineligible_front_learner_is_skipped_and_keeps_place(svc2):  # AC4, §5
    fill(svc2, ["alice", "bob", "carol", "dave"])  # waitlist: carol, dave
    svc2.set_completed_courses("carol", [])  # carol now ineligible
    r = svc2.drop("alice")
    assert r.promoted == ("dave",)
    assert r.skipped == ("carol",)
    snap = svc2.snapshot()
    assert set(snap.enrolled) == {"bob", "dave"}
    assert snap.waitlist == ("carol",)  # not enrolled, not removed
    assert_invariants(svc2)


def test_skipped_learner_still_first_in_line_at_next_opening(svc2):  # §5
    fill(svc2, ["alice", "bob", "carol", "dave"])
    svc2.set_completed_courses("carol", [])
    svc2.drop("alice")  # dave promoted, carol skipped
    svc2.enroll("alice")  # rejoins behind carol
    assert svc2.snapshot().waitlist == ("carol", "alice")
    r = svc2.set_completed_courses("carol", ["CS101"])  # no open seat: no promotion
    assert r.status is Status.UPDATED and r.promoted == ()
    r = svc2.drop("bob")
    assert r.promoted == ("carol",)
    assert svc2.snapshot().waitlist == ("alice",)
    assert_invariants(svc2)


def test_all_waitlisted_ineligible_leaves_seat_open(svc2):  # I5, §5
    fill(svc2, ["alice", "bob", "carol"])
    svc2.set_completed_courses("carol", [])
    r = svc2.drop("alice")
    assert r.promoted == ()
    assert r.skipped == ("carol",)
    snap = svc2.snapshot()
    assert snap.seats_available == 1
    assert snap.waitlist == ("carol",)
    assert_invariants(svc2)
    # an eligible newcomer takes the open seat directly (R3)
    assert svc2.enroll("dave").status is Status.ENROLLED
    assert svc2.snapshot().waitlist == ("carol",)
    assert_invariants(svc2)


def test_becoming_eligible_while_seat_open_promotes_immediately(svc2):  # R10, Q8(a)
    fill(svc2, ["alice", "bob", "carol"])
    svc2.set_completed_courses("carol", [])
    svc2.drop("alice")  # seat open, carol skipped
    r = svc2.set_completed_courses("carol", ["CS101"])
    assert r.status is Status.UPDATED
    assert r.promoted == ("carol",)
    snap = svc2.snapshot()
    assert set(snap.enrolled) == {"bob", "carol"}
    assert snap.waitlist == ()
    assert_invariants(svc2)


def test_prereq_change_never_unenrolls(svc2):  # R11
    fill(svc2, ["alice"])
    r = svc2.set_completed_courses("alice", [])
    assert r.status is Status.UPDATED
    assert svc2.snapshot().enrolled == ("alice",)
    assert_invariants(svc2)


def test_drop_waitlisted_learner_leaves_waitlist_without_promotion(svc2):  # R7
    fill(svc2, ["alice", "bob", "carol", "dave"])
    r = svc2.drop("carol")
    assert r.status is Status.LEFT_WAITLIST
    assert r.promoted == ()
    snap = svc2.snapshot()
    assert snap.enrolled == ("alice", "bob")
    assert snap.waitlist == ("dave",)
    assert_invariants(svc2)
