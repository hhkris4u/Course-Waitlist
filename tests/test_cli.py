"""CLI adapter tests: parsing, output and the fact that it delegates to the service."""
import io

from waitlist.cli import WaitlistShell
from waitlist.models import Status
from waitlist.seed import demo_service


def run(*lines):
    """Feed commands to a fresh shell and return (output, service)."""
    service = demo_service()
    out = io.StringIO()
    shell = WaitlistShell(service=service, stdin=io.StringIO("\n".join(lines) + "\n"), stdout=out)
    shell.prompt = ""
    shell.cmdloop(intro="")
    return out.getvalue(), service


def test_enroll_waitlist_drop_promote_flow():
    out, svc = run("enroll alice", "enroll bob", "enroll carol", "drop alice", "status")
    assert "[ENROLLED] alice enrolled." in out
    assert "[WAITLISTED] Course full; carol waitlisted at position 1." in out
    assert "[DROPPED] alice dropped. Promoted from waitlist: carol." in out
    assert "Enrolled (2): bob, carol" in out
    assert "Waitlist (0): -" in out
    assert set(svc.snapshot().enrolled) == {"bob", "carol"}


def test_prereq_failure_and_completed_command():
    out, svc = run("enroll erin", "completed erin CS101", "enroll erin")
    assert "[PREREQ_NOT_MET] erin is missing prerequisite(s): CS101." in out
    assert "[UPDATED]" in out
    assert "[ENROLLED] erin enrolled." in out


def test_completed_with_no_courses_clears_them():
    _, svc = run("completed alice")
    assert svc.snapshot().learners["alice"] == frozenset()


def test_usage_errors_do_not_reach_the_service():
    out, svc = run("enroll", "enroll alice bob", "drop", "completed")
    assert out.count("Usage:") == 4
    snap = svc.snapshot()
    assert snap.enrolled == () and snap.waitlist == ()


def test_unknown_command_and_empty_line_do_nothing():
    out, svc = run("enroll alice", "drop alice", "", "frobnicate")
    # an empty line must NOT repeat the previous 'drop alice'
    assert "[NOT_ENROLLED]" not in out
    assert "Unknown command: 'frobnicate'" in out


def test_learners_table_shows_eligibility_and_state():
    out, _ = run("enroll alice", "enroll bob", "enroll carol", "learners")
    lines = {line.split()[0]: line for line in out.splitlines() if line.strip()}
    assert "enrolled" in lines["alice"]
    assert "waitlisted #1" in lines["carol"]
    assert lines["erin"].split()[2] == "no"


def test_cli_results_match_service_results():
    out, _ = run("drop zoe", "enroll alice", "enroll alice")
    assert f"[{Status.UNKNOWN_LEARNER.value}]" in out
    assert f"[{Status.ALREADY_ENROLLED.value}]" in out


def test_quit_stops_reading_further_commands():
    _, svc = run("enroll alice", "quit", "enroll bob")
    assert svc.snapshot().enrolled == ("alice",)
