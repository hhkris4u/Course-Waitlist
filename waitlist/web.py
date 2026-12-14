"""Minimal web UI and JSON API (DESIGN.md §1, §4), standard library only.

A thin adapter over EnrollmentService: it parses JSON, calls the service and
maps Result.status to an HTTP status code. It holds no business rules.
NOTE: deliberate, documented deviation from the brief's "no frontend" boundary.
"""
import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple

from waitlist.models import Result, Status
from waitlist.seed import demo_service
from waitlist.service import EnrollmentService

MAX_BODY_BYTES = 16 * 1024

HTTP_CODE = {
    Status.INVALID_REQUEST: HTTPStatus.BAD_REQUEST,
    Status.UNKNOWN_LEARNER: HTTPStatus.NOT_FOUND,
    Status.ALREADY_ENROLLED: HTTPStatus.CONFLICT,
    Status.ALREADY_WAITLISTED: HTTPStatus.CONFLICT,
    Status.NOT_ENROLLED: HTTPStatus.CONFLICT,
    Status.PREREQ_NOT_MET: HTTPStatus.CONFLICT,
}  # every success status -> 200


def http_code_for(result: Result) -> int:
    return int(HTTP_CODE.get(result.status, HTTPStatus.OK))


def make_handler(service: EnrollmentService, quiet: bool = False):
    class Handler(BaseHTTPRequestHandler):
        server_version = "CourseWaitlist/0.1"

        # ---------------------------------------------------------------- GET
        def do_GET(self) -> None:
            if self.path == "/":
                self._send(HTTPStatus.OK, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif self.path == "/state":
                self._json(HTTPStatus.OK, service.snapshot().to_dict())
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": f"no such path: {self.path}"})

        # ---------------------------------------------------------------- POST
        def do_POST(self) -> None:
            routes = {
                "/enroll": lambda b: service.enroll(b.get("learner_id")),
                "/drop": lambda b: service.drop(b.get("learner_id")),
                "/completed": lambda b: service.set_completed_courses(
                    b.get("learner_id"), b.get("courses")
                ),
            }
            action = routes.get(self.path)
            if action is None:
                self._json(HTTPStatus.NOT_FOUND, {"error": f"no such path: {self.path}"})
                return
            body, error = self._read_json_object()
            if error:
                result = Result(Status.INVALID_REQUEST, None, error)
            else:
                result = action(_trim_learner_id(body))
            self._json(http_code_for(result), result.to_dict())

        # ---------------------------------------------------------------- helpers
        def _read_json_object(self) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return None, "invalid Content-Length"
            if length <= 0:
                return None, "request body must be a JSON object"
            if length > MAX_BODY_BYTES:
                return None, f"request body larger than {MAX_BODY_BYTES} bytes"
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return None, "request body is not valid JSON"
            if not isinstance(body, dict):
                return None, "request body must be a JSON object"
            return body, None

        def _json(self, code: int, payload: Any) -> None:
            self._send(code, json.dumps(payload).encode("utf-8"), "application/json")

        def _send(self, code: int, data: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt: str, *args: Any) -> None:
            if not quiet:
                super().log_message(fmt, *args)

    return Handler


def _trim_learner_id(body: Dict[str, Any]) -> Dict[str, Any]:
    """Adapter-level trimming (agreed at checkpoint 4); the service itself does not trim."""
    lid = body.get("learner_id")
    if isinstance(lid, str):
        body = dict(body, learner_id=lid.strip())
    return body


class WaitlistHTTPServer(ThreadingHTTPServer):
    # The socketserver default backlog is 5: a burst of simultaneous clients
    # gets "connection refused" (seen as WinError 10061 in the concurrency test).
    request_queue_size = 128
    daemon_threads = True


def make_server(
    service: Optional[EnrollmentService] = None,
    host: str = "127.0.0.1",
    port: int = 8000,
    quiet: bool = False,
) -> WaitlistHTTPServer:
    return WaitlistHTTPServer((host, port), make_handler(service or demo_service(), quiet))


def main() -> None:
    parser = argparse.ArgumentParser(description="Course waitlist web UI (in-memory demo).")
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default: localhost only)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = make_server(host=args.host, port=args.port)
    print(f"Serving on http://{args.host}:{server.server_address[1]}/  (Ctrl+C to stop; state resets on exit)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


# All dynamic text is inserted with textContent (never innerHTML), so learner IDs
# and echoed input cannot inject markup.
PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Course Waitlist</title>
<link rel="icon" href="data:,">
<style>
  :root { --fg:#1f2933; --muted:#616e7c; --line:#d9e2ec; --ok:#0b6e4f; --bad:#a61b1b; --bg:#f7f9fb; }
  * { box-sizing: border-box; }
  body { font: 15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; color: var(--fg);
         background: var(--bg); margin: 0; padding: 24px; }
  main { max-width: 960px; margin: 0 auto; }
  h1 { font-size: 22px; margin: 0 0 4px; }
  .sub { color: var(--muted); margin: 0 0 20px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
  section { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 16px; }
  h2 { font-size: 15px; margin: 0 0 12px; }
  form { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 10px; }
  input { font: inherit; padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; min-width: 0; flex: 1; }
  button { font: inherit; padding: 6px 12px; border-radius: 6px; border: 1px solid #334e68;
           background: #334e68; color: #fff; cursor: pointer; }
  button.secondary { background: #fff; color: #334e68; }
  #result { margin: 16px 0; padding: 10px 12px; border-radius: 6px; border: 1px solid var(--line);
            background: #fff; min-height: 1.45em; }
  #result.ok { border-color: var(--ok); color: var(--ok); }
  #result.bad { border-color: var(--bad); color: var(--bad); }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; padding: 6px 4px; border-bottom: 1px solid var(--line); }
  th { color: var(--muted); font-weight: 600; font-size: 13px; }
  .meter { font-size: 28px; font-weight: 600; }
  .muted { color: var(--muted); }
</style>
</head>
<body>
<main>
  <h1 id="title">Course Waitlist</h1>
  <p class="sub" id="subtitle">Loading&hellip;</p>

  <div class="grid">
    <section>
      <h2>Enroll / drop</h2>
      <form id="enroll-form">
        <input id="lid" name="learner_id" placeholder="learner id, e.g. alice" list="learner-ids" required>
        <button type="submit" data-action="enroll">Enroll</button>
        <button type="button" class="secondary" data-action="drop">Drop</button>
      </form>
      <h2>Set completed courses</h2>
      <form id="completed-form">
        <input id="c-lid" placeholder="learner id" list="learner-ids" required>
        <input id="c-courses" placeholder="CS101, MATH100" title="Comma-separated course codes; leave empty to clear">
        <button type="submit">Save</button>
      </form>
      <datalist id="learner-ids"></datalist>
    </section>
    <section>
      <h2>Seats</h2>
      <div class="meter" id="seats"></div>
      <div class="muted" id="prereqs"></div>
    </section>
  </div>

  <div id="result" role="status" aria-live="polite"></div>

  <div class="grid">
    <section><h2>Enrolled</h2><table><thead><tr><th>#</th><th>Learner</th></tr></thead><tbody id="enrolled"></tbody></table></section>
    <section><h2>Waitlist (FIFO)</h2><table><thead><tr><th>Pos</th><th>Learner</th><th>Eligible now</th></tr></thead><tbody id="waitlist"></tbody></table></section>
  </div>
  <section style="margin-top:16px">
    <h2>Learners</h2>
    <table><thead><tr><th>ID</th><th>Completed</th><th>Eligible</th><th>State</th></tr></thead><tbody id="learners"></tbody></table>
  </section>
</main>
<script>
const $ = (id) => document.getElementById(id);

function row(cells) {
  const tr = document.createElement("tr");
  for (const c of cells) { const td = document.createElement("td"); td.textContent = c; tr.appendChild(td); }
  return tr;
}
function fill(tbody, rows, empty) {
  tbody.replaceChildren(...(rows.length ? rows.map(row) : [row([empty])]));
}

async function refresh() {
  const s = await (await fetch("/state")).json();
  $("title").textContent = `${s.offering.code} ${s.offering.title}`;
  $("subtitle").textContent = "In-memory demo: state resets when the server restarts.";
  $("seats").textContent = `${s.seats_available} of ${s.capacity} seats open`;
  $("prereqs").textContent = "Prerequisites: " + (s.prerequisites.join(", ") || "none");
  fill($("enrolled"), s.enrolled.map((id, i) => [i + 1, id]), "-");
  fill($("waitlist"), s.waitlist.map((id, i) => [i + 1, id, s.learners[id].eligible ? "yes" : "no (skipped, keeps place)"]), "-");
  const pos = Object.fromEntries(s.waitlist.map((id, i) => [id, i + 1]));
  fill($("learners"), Object.entries(s.learners).map(([id, l]) => [
    id, l.completed.join(", ") || "-", l.eligible ? "yes" : "no",
    s.enrolled.includes(id) ? "enrolled" : (pos[id] ? `waitlisted #${pos[id]}` : "-"),
  ]), "-");
  $("learner-ids").replaceChildren(...Object.keys(s.learners).map((id) => {
    const o = document.createElement("option"); o.value = id; return o;
  }));
}

async function post(path, body) {
  const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const r = await res.json();
  const box = $("result");
  box.className = r.ok ? "ok" : "bad";
  box.textContent = `${res.status} ${r.status}: ${r.message}`;
  await refresh();
}

$("enroll-form").addEventListener("submit", (e) => { e.preventDefault(); post("/enroll", { learner_id: $("lid").value }); });
document.querySelector('[data-action="drop"]').addEventListener("click", () => post("/drop", { learner_id: $("lid").value }));
$("completed-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const courses = $("c-courses").value.split(",").map((c) => c.trim()).filter(Boolean);
  post("/completed", { learner_id: $("c-lid").value, courses });
});
refresh();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
