"""Demo data (DESIGN.md §8). Used by the CLI and web UI only; tests build their own."""
from waitlist.models import Learner, Offering
from waitlist.service import EnrollmentService


def demo_service() -> EnrollmentService:
    offering = Offering(
        code="CS201", title="Data Structures", capacity=2, prerequisites={"CS101"}
    )
    learners = [
        Learner("alice", "Alice", {"CS101"}),
        Learner("bob", "Bob", {"CS101"}),
        Learner("carol", "Carol", {"CS101"}),
        Learner("dave", "Dave", {"CS101"}),
        Learner("erin", "Erin", set()),           # ineligible: no courses
        Learner("frank", "Frank", {"MATH100"}),   # ineligible: wrong course
    ]
    return EnrollmentService(offering, learners)
