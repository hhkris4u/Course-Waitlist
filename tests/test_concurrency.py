"""Focused concurrency tests: the service lock keeps check-then-act atomic (DESIGN §7)."""
import threading
from collections import Counter

from waitlist.models import Status

from conftest import assert_invariants, make_service


def run_concurrently(fn, args_list):
    """Start all calls at the same moment (Barrier) and collect the results."""
    barrier = threading.Barrier(len(args_list))
    results = [None] * len(args_list)

    def worker(i, arg):
        barrier.wait()
        results[i] = fn(arg)

    threads = [threading.Thread(target=worker, args=(i, a)) for i, a in enumerate(args_list)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert all(not t.is_alive() for t in threads), "deadlock or hang"
    return results


def test_concurrent_enrolls_never_exceed_capacity():
    ids = [f"l{i:02d}" for i in range(50)]
    svc = make_service(10, {lid: {"CS101"} for lid in ids})
    results = run_concurrently(svc.enroll, ids)
    counts = Counter(r.status for r in results)
    assert counts == {Status.ENROLLED: 10, Status.WAITLISTED: 40}
    snap = svc.snapshot()
    assert len(snap.enrolled) == 10 and len(snap.waitlist) == 40
    assert_invariants(svc)


def test_concurrent_duplicate_enrolls_create_one_record():
    svc = make_service(5, {"alice": {"CS101"}})
    results = run_concurrently(svc.enroll, ["alice"] * 20)
    counts = Counter(r.status for r in results)
    assert counts == {Status.ENROLLED: 1, Status.ALREADY_ENROLLED: 19}
    assert svc.snapshot().enrolled == ("alice",)
    assert_invariants(svc)


def test_concurrent_drops_promote_each_waiter_exactly_once_in_fifo_order():
    ids = [f"l{i:02d}" for i in range(25)]
    svc = make_service(5, {lid: {"CS101"} for lid in ids})
    for lid in ids:  # sequential, so the waitlist order is known: l05..l24
        svc.enroll(lid)
    results = run_concurrently(svc.drop, ids[:5])
    assert all(r.status is Status.DROPPED for r in results)
    promoted = [p for r in results for p in r.promoted]
    assert sorted(promoted) == ids[5:10]  # exactly the first five waiters
    snap = svc.snapshot()
    assert set(snap.enrolled) == set(ids[5:10])
    assert snap.waitlist == tuple(ids[10:])
    assert_invariants(svc)
