"""Web adapter tests over real HTTP (ephemeral port), including a concurrent-request test."""
import json
import threading
import urllib.error
import urllib.request
from collections import Counter

import pytest

from waitlist.web import make_server

from conftest import assert_invariants, make_service


@pytest.fixture
def server_for():
    """Start a server around a given service; shut it down after the test."""
    started = []

    def start(service):
        srv = make_server(service, port=0, quiet=True)
        t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        t.start()
        started.append(srv)
        return f"http://127.0.0.1:{srv.server_address[1]}"

    yield start
    for srv in started:
        srv.shutdown()
        srv.server_close()


def call(base, method, path, body=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode()


def jcall(*args, **kwargs):
    code, text = call(*args, **kwargs)
    return code, json.loads(text)


@pytest.fixture
def base(svc2, server_for):
    return server_for(svc2)


def test_index_page_served(base):
    code, html = call(base, "GET", "/")
    assert code == 200 and "<title>Course Waitlist</title>" in html
    assert "innerHTML" not in html  # dynamic text is inserted with textContent only


def test_status_code_mapping_and_state(base, svc2):
    assert jcall(base, "POST", "/enroll", {"learner_id": "alice"})[0] == 200
    assert jcall(base, "POST", "/enroll", {"learner_id": "bob"})[0] == 200
    code, r = jcall(base, "POST", "/enroll", {"learner_id": "carol"})
    assert (code, r["status"]) == (200, "WAITLISTED")
    assert jcall(base, "POST", "/enroll", {"learner_id": "alice"})[0] == 409    # ALREADY_ENROLLED
    assert jcall(base, "POST", "/enroll", {"learner_id": "erin"})[0] == 409     # PREREQ_NOT_MET
    assert jcall(base, "POST", "/enroll", {"learner_id": "zoe"})[0] == 404      # UNKNOWN_LEARNER
    code, r = jcall(base, "POST", "/drop", {"learner_id": "alice"})
    assert (code, r["status"], r["promoted"]) == (200, "DROPPED", ["carol"])
    assert jcall(base, "POST", "/drop", {"learner_id": "alice"})[0] == 409      # NOT_ENROLLED
    code, s = jcall(base, "GET", "/state")
    assert code == 200
    assert s["enrolled"] == ["bob", "carol"] and s["seats_available"] == 0
    assert s["learners"]["erin"]["eligible"] is False
    assert_invariants(svc2)


def test_completed_endpoint_promotes_skipped_learner(base, svc2):
    for lid in ["alice", "bob", "carol"]:
        jcall(base, "POST", "/enroll", {"learner_id": lid})
    jcall(base, "POST", "/completed", {"learner_id": "carol", "courses": []})
    code, r = jcall(base, "POST", "/drop", {"learner_id": "alice"})
    assert r["skipped"] == ["carol"] and r["promoted"] == []
    code, r = jcall(base, "POST", "/completed", {"learner_id": "carol", "courses": ["CS101"]})
    assert (code, r["status"], r["promoted"]) == (200, "UPDATED", ["carol"])


def test_learner_id_is_trimmed_by_the_adapter(base, svc2):
    code, r = jcall(base, "POST", "/enroll", {"learner_id": "  alice "})
    assert (code, r["learner_id"]) == (200, "alice")


@pytest.mark.parametrize("raw", [b"", b"not json", b"[1,2]", b'"alice"', b"\xff\xfe"])
def test_malformed_bodies_are_400_and_change_nothing(base, svc2, raw):
    before = svc2.snapshot()
    code, r = jcall(base, "POST", "/enroll", raw=raw)
    assert (code, r["status"], r["ok"]) == (400, "INVALID_REQUEST", False)
    after = svc2.snapshot()
    assert (after.enrolled, after.waitlist) == (before.enrolled, before.waitlist)


@pytest.mark.parametrize("body", [{}, {"learner_id": None}, {"learner_id": 7}, {"learner_id": ""}])
def test_invalid_fields_are_400(base, body):
    assert jcall(base, "POST", "/drop", body)[0] == 400


def test_completed_rejects_bare_string_courses(base):
    code, r = jcall(base, "POST", "/completed", {"learner_id": "alice", "courses": "CS101"})
    assert (code, r["status"]) == (400, "INVALID_REQUEST")


def test_oversized_body_rejected(base):
    big = json.dumps({"learner_id": "a" * 20000}).encode()
    assert jcall(base, "POST", "/enroll", raw=big)[0] == 400


def test_unknown_paths_are_404(base):
    assert call(base, "GET", "/nope")[0] == 404
    assert call(base, "POST", "/nope", {"learner_id": "alice"})[0] == 404


def test_concurrent_http_enrolls_respect_capacity(server_for):
    ids = [f"l{i:02d}" for i in range(40)]
    svc = make_service(5, {lid: {"CS101"} for lid in ids})
    base = server_for(svc)
    barrier = threading.Barrier(len(ids))
    results, errors = {}, {}

    def worker(lid):
        barrier.wait()
        try:
            results[lid] = jcall(base, "POST", "/enroll", {"learner_id": lid})
        except Exception as exc:  # surface transport errors instead of losing them
            errors[lid] = repr(exc)

    threads = [threading.Thread(target=worker, args=(lid,)) for lid in ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=20)
    assert errors == {}, f"requests failed before reaching the service: {errors}"
    counts = Counter(r["status"] for _, r in results.values())
    assert counts == {"ENROLLED": 5, "WAITLISTED": 35}
    assert all(code == 200 for code, _ in results.values())
    assert_invariants(svc)
