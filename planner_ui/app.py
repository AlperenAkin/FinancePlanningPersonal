"""Local browser interface for the repository's combined optimizer."""
import json
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import subprocess
import sys
from threading import Semaphore
import uuid
import webbrowser

UI = Path(__file__).resolve().parent
ROOT = UI.parent
RUNS = ROOT / "outputs" / "planner"
CASES = {"general": ROOT / "data/combined_optimization_example.json"}
for name in ("student", "employee", "business_sole", "business_ccpc"):
    CASES[name] = ROOT / "data/persona_examples" / (name + ".json")
BUSY = Semaphore(1)


def run_optimizer(payload):
    case = payload["case"]
    plan = payload["plan"]
    if not isinstance(case, dict) or plan not in ("best_tax", "best_projected_gain"):
        raise ValueError("Choose a valid case and plan.")
    run_id = uuid.uuid4().hex
    folder = RUNS / run_id
    folder.mkdir(parents=True)
    source = folder / "case.json"
    summary = folder / "summary.json"
    source.write_text(json.dumps(case), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "optimize_combined.py"), str(source),
         "--plan", plan, "--summary-file", str(summary), "--log-file", str(folder / "log.json")],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )
    if result.returncode:
        lines = result.stderr.strip().splitlines()
        raise ValueError(lines[-1] if lines else "Optimizer could not finish.")
    return {"run": run_id, "summary": json.loads(summary.read_text(encoding="utf-8"))}


def compare_move(payload):
    from optimizer import CombinedAction, CombinedCase, PersonaInputs, TaxActionCase, evaluate_combined_plan

    run = payload["run"]
    accounts = {"rrsp", "fhsa", "tfsa", "resp", "non_registered"}
    source, target = payload["source"], payload["target"]
    if not re.fullmatch(r"[a-f0-9]{32}", run) or payload["plan"] not in ("best_tax", "best_projected_gain"):
        raise ValueError("Unknown plan.")
    if source not in accounts or target not in accounts or source == target:
        raise ValueError("Choose two different accounts.")
    folder = RUNS / run
    inputs = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    investment = inputs["investment"].copy()
    investment["persona"] = PersonaInputs(**investment.get("persona", {}))
    case = CombinedCase(TaxActionCase(**inputs["tax"]), **investment)
    report = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    original = report["with_investment_seeds"][payload["plan"]]
    action = CombinedAction(**original["action"])
    source_key, target_key = source + "_contribution", target + "_contribution"
    if getattr(action, source_key) < 500:
        raise ValueError("The source account needs at least $500 in personal contributions.")
    moved = replace(action, **{source_key: getattr(action, source_key) - 500,
                               target_key: getattr(action, target_key) + 500})
    result = evaluate_combined_plan(case, moved)
    return {"tax": round(result.tax["combined_tax_payable"] - original["tax"], 2),
            "gain": round(result.projected_gain_before_withdrawal_tax -
                          original["projected_gain_before_withdrawal_tax"], 2)}


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, data, content_type, status=200, download=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, value, status=200):
        self.send_bytes(json.dumps(value).encode(), "application/json", status)

    def trusted_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.trusted_host():
            return self.send_error(403)
        if self.path == "/cases":
            return self.send_json({name: json.loads(path.read_text()) for name, path in CASES.items()})
        files = {"/": ("index.html", "text/html; charset=utf-8"),
                 "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
        if self.path in files:
            name, mime = files[self.path]
            return self.send_bytes((UI / name).read_bytes(), mime)
        match = re.fullmatch(r"/runs/([a-f0-9]{32})/(summary|log)\.json", self.path)
        if match:
            run_id, kind = match.groups()
            path = RUNS / run_id / (kind + ".json")
            if path.is_file():
                return self.send_bytes(path.read_bytes(), "application/json", download=path.name)
        self.send_error(404)

    def do_POST(self):
        if (not self.trusted_host() or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        if self.path not in ("/run", "/compare"):
            return self.send_error(404)
        if not BUSY.acquire(blocking=False):
            return self.send_json({"error": "Another run is in progress. Try again when it finishes."}, 409)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 100_000:
                raise ValueError("Input must be between 1 and 100,000 bytes.")
            payload = json.loads(self.rfile.read(size))
            result = run_optimizer(payload) if self.path == "/run" else compare_move(payload)
        except (ValueError, KeyError, TypeError) as exc:
            self.send_json({"error": str(exc)}, 400)
        except OSError as exc:
            self.send_json({"error": str(exc)}, 500)
        else:
            self.send_json(result)
        finally:
            BUSY.release()


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit("Finance Planner requires Python 3.10 or newer.")
    sys.path.insert(0, str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Finance Planner: {url}\nClose this window or press Ctrl+C to stop.", flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
