"""Interactive CLI: a thin adapter over EnrollmentService (no business rules here)."""
import cmd
import sys
from typing import Optional, TextIO

from waitlist.models import Result
from waitlist.seed import demo_service
from waitlist.service import EnrollmentService


class WaitlistShell(cmd.Cmd):
    intro = (
        "Course waitlist demo. Type 'help' for commands, 'status' to see state, 'quit' to exit.\n"
        "State is in memory only and resets when you quit."
    )
    prompt = "waitlist> "

    def __init__(
        self,
        service: Optional[EnrollmentService] = None,
        stdin: Optional[TextIO] = None,
        stdout: Optional[TextIO] = None,
    ) -> None:
        super().__init__(stdin=stdin, stdout=stdout)
        if stdin is not None:
            self.use_rawinput = False  # read from the given stream (scripts/tests)
        self.service = service or demo_service()

    # ------------------------------------------------------------------ commands

    def do_enroll(self, arg: str) -> None:
        """enroll <learner_id>   Enroll, or join the waitlist if the course is full."""
        lid = self._one_arg(arg, "enroll <learner_id>")
        if lid is not None:
            self._show(self.service.enroll(lid))

    def do_drop(self, arg: str) -> None:
        """drop <learner_id>     Drop a seat (promotes from the waitlist) or leave the waitlist."""
        lid = self._one_arg(arg, "drop <learner_id>")
        if lid is not None:
            self._show(self.service.drop(lid))

    def do_completed(self, arg: str) -> None:
        """completed <learner_id> [course ...]   Replace a learner's completed courses (none = clear)."""
        parts = arg.split()
        if not parts:
            self._say("Usage: completed <learner_id> [course ...]")
            return
        self._show(self.service.set_completed_courses(parts[0], parts[1:]))

    def do_status(self, arg: str) -> None:
        """status                Show capacity, enrolled learners and the waitlist."""
        s = self.service.snapshot()
        prereqs = ", ".join(sorted(s.prerequisites)) or "none"
        self._say(f"{s.offering_code} {s.title} | capacity {s.capacity} | seats available {s.seats_available}")
        self._say(f"Prerequisites: {prereqs}")
        self._say(f"Enrolled ({len(s.enrolled)}): {', '.join(s.enrolled) or '-'}")
        if s.waitlist:
            queue = ", ".join(f"{i}. {lid}" for i, lid in enumerate(s.waitlist, 1))
        else:
            queue = "-"
        self._say(f"Waitlist ({len(s.waitlist)}): {queue}")

    def do_learners(self, arg: str) -> None:
        """learners              List learners, their completed courses and eligibility."""
        s = self.service.snapshot()
        position = {lid: i for i, lid in enumerate(s.waitlist, 1)}
        self._say(f"{'id':<10}{'completed':<22}{'eligible':<10}state")
        for lid, done in s.learners.items():
            if lid in s.enrolled:
                state = "enrolled"
            elif lid in position:
                state = f"waitlisted #{position[lid]}"
            else:
                state = "-"
            eligible = "yes" if s.prerequisites <= done else "no"
            self._say(f"{lid:<10}{', '.join(sorted(done)) or '-':<22}{eligible:<10}{state}")

    def do_quit(self, arg: str) -> bool:
        """quit                  Exit (state is discarded)."""
        return True

    do_exit = do_quit

    def do_EOF(self, arg: str) -> bool:
        self._say("")
        return True

    # ------------------------------------------------------------------ cmd hooks

    def emptyline(self) -> None:
        pass  # default would repeat the last command, e.g. a second drop

    def default(self, line: str) -> None:
        self._say(f"Unknown command: {line.split()[0]!r}. Type 'help'.")

    # ------------------------------------------------------------------ helpers

    def _one_arg(self, arg: str, usage: str) -> Optional[str]:
        parts = arg.split()
        if len(parts) != 1:
            self._say(f"Usage: {usage}")
            return None
        return parts[0]

    def _show(self, result: Result) -> None:
        self._say(f"[{result.status.value}] {result.message}")

    def _say(self, text: str) -> None:
        self.stdout.write(text + "\n")


def main() -> None:
    interactive = sys.stdin.isatty()
    shell = WaitlistShell() if interactive else WaitlistShell(stdin=sys.stdin)
    if not interactive:
        shell.prompt = ""
        shell.intro = None
    shell.cmdloop()


if __name__ == "__main__":
    main()
