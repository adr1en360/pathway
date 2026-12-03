"""Pathway engine server: the five operations over HTTP, for the web app.

The Next app holds no eligibility logic. It asks this process, which asks the graph
through Relate's MCP server. Nothing here needs an API key and nothing here uses a model.

    RELATE_BIN=/path/to/relate python src/server.py
    curl -s localhost:8787/health

Endpoints, all JSON:
    GET  /health
    POST /qualify   {facts}
    POST /route     {facts, journeyId?}
    POST /journey   {journeyId?}
    POST /step      {stepId, outcome, journeyId?}
    POST /blocker   {stepId, report, confirm, journeyId?}

Two more, and these are not engine operations: they are the optional model layer in
src/phrase.py, which decides nothing and has no say in any verdict. With no key configured
they answer with an empty result and the app keeps its fixed text.
    POST /understand {text}             her words to facts, or nothing
    POST /phrase     {packet, kind?}    a computed packet to plain English, or nothing

"facts" is the shape the intake screen collects:
    {needs, adults, childAges, city, incomeBand, works, hours, pregnant, helpAlready}
"""

import json
import os
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Relate takes one writer per store, so engine operations run one at a time even
# though the HTTP server is threaded.
ENGINE_LOCK = threading.Lock()

DOTENV = Path(__file__).resolve().parent.parent / ".env"


def load_env_file(path=None):
    """Read KEY=VALUE lines from .env, so the file the README documents does something.

    Ten lines rather than a dependency. A variable already set in the environment wins, so
    exporting it in the shell always beats the file, and a value may be quoted. Called from
    main() and not at import, so importing this module never changes the environment out
    from under a test.

    Read as utf-8-sig because Windows editors write a byte order mark, and a BOM would
    otherwise ride along on the first key and make that one variable vanish silently. Caught
    by testing with a file written by this machine rather than by hand.
    """
    path = Path(path) if path else DOTENV
    if not path.exists():
        return []
    loaded = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
            loaded.append(key)
    return loaded


# relate_mcp reads RELATE_BIN at import time, so resolve the binary before importing
# anything that talks to the store. Order matters here.
def _resolve_relate():
    explicit = os.environ.get("RELATE_BIN")
    if explicit and Path(explicit).exists():
        return explicit
    on_path = shutil.which("relate")
    if on_path:
        return on_path
    # development convenience: the workspace keeps a verified binary outside the repo
    dev = Path(__file__).resolve().parent.parent.parent / "tools" / "relate.exe"
    if dev.exists():
        return str(dev)
    return explicit or "relate"


os.environ["RELATE_BIN"] = _resolve_relate()

import qualify          # noqa: E402
import route as route_ops  # noqa: E402
import phrase as phrase_layer  # noqa: E402

PORT = int(os.environ.get("PATHWAY_ENGINE_PORT", "8787"))
HOST = os.environ.get("PATHWAY_ENGINE_HOST", "127.0.0.1")

# The band to a monthly figure. The engine needs a number; the screen asks for a band
# because a person knows their band and not their exact gross. Documented in README.
BAND_MONTHLY = {
    "under-1500": 1200,
    "1500-2500": 2400,
    "2500-3500": 3000,
    "over-3500": 4200,
}

# The app's programme ids to the graph's programme ids.
PROGRAMME_IDS = {
    "snap": "SNAP",
    "wic": "WIC",
    "school": "SCHOOL_MEALS",
    "ccdf": "CCDF",
    "medicaid": "MEDICAID_CHIP",
}


def to_household(f):
    """Map the intake answers onto the household facts the engine evaluates."""
    ages = [int(a) for a in (f.get("childAges") or [])]
    adults = int(f.get("adults") or 1)
    band = f.get("incomeBand")
    income = BAND_MONTHLY.get(band) if band else None
    receives = [PROGRAMME_IDS[k] for k in (f.get("helpAlready") or []) if k in PROGRAMME_IDS]
    hours = f.get("hours")
    return {
        "id": "web-household",
        "label": f"{adults} adult and {len(ages)} children, {f.get('city') or 'Indiana'}",
        "size": max(1, adults + len(ages)),
        "county": "MARION",
        "state": "IN",
        # an unknown band means unknown income, not zero: the engine then says undetermined
        "gross_monthly_income": income,
        "children_ages": ages,
        "pregnant": bool(f.get("pregnant")),
        "work_hours_weekly": int(hours) if hours is not None else (24 if f.get("works") else 0),
        "in_school_or_training": bool(f.get("works")) and hours is None,
        "receives": receives,
        "all_members_on_tanf_or_ssi": "TANF" in receives,
        "citizenship_declared": True,
    }


def earnings_unknown(hh):
    """qualify() compares a number. If the band is missing there is no number, and the
    honest answer is 'undetermined', so we raise rather than let a None compare."""
    if hh.get("gross_monthly_income") is None:
        raise ValueError("income unknown")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("engine: " + (fmt % args) + "\n")

    def _send(self, code, payload):
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        if self.path.startswith("/health"):
            self._send(200, {"ok": True, "engine": "pathway",
                             "relate": os.environ.get("RELATE_BIN"),
                             "bands": BAND_MONTHLY,
                             "model": phrase_layer.status()})
        else:
            self._send(404, {"error": "unknown path"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError as e:
            self._send(400, {"error": f"bad json: {e}"})
            return

        try:
            with ENGINE_LOCK:
                self._dispatch(body)

        except ValueError as e:
            self._send(200, {"undetermined": True, "reason": str(e)})
        except Exception as e:  # noqa: BLE001 - the UI needs a readable failure, not a stack
            self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _dispatch(self, body):
            if self.path.startswith("/qualify"):
                hh = to_household(body.get("facts") or {})
                if hh.get("gross_monthly_income") is None:
                    self._send(200, {"programmes": [], "unknown_income": True,
                                     "sentences": []})
                    return
                self._send(200, qualify.qualifies(hh))

            elif self.path.startswith("/route"):
                hh = to_household(body.get("facts") or {})
                if hh.get("gross_monthly_income") is None:
                    self._send(200, {"steps": [], "document_packet": [],
                                     "document_packet_names": [], "unknown_income": True})
                    return
                # one connection, so the route and the programme notes come from one snapshot
                with qualify.Mcp() as m:
                    result = route_ops.build_route(
                        hh, journey_id=body.get("journeyId") or "web-journey", mcp=m)
                    result["programme_notes"] = {
                        r["id"]: {"note": r["note"], "source": r["source"]}
                        for r in m.rows(
                            "MATCH (p:Programme) WHERE p.waitlist_note IS NOT NULL "
                            "RETURN p.id AS id, p.waitlist_note AS note, p.waitlist_source AS source")}
                    result["programme_names"] = {
                        r["id"]: r["name"] for r in m.rows(
                            "MATCH (p:Programme) RETURN p.id AS id, p.name AS name")}
                    # Where each programme is applied for, straight from the graph, so no
                    # screen holds a URL of its own.
                    result["programme_apply"] = {
                        r["id"]: {"url": r["url"], "label": r["label"], "note": r["note"]}
                        for r in m.rows(
                            "MATCH (p:Programme) WHERE p.apply_url IS NOT NULL OR p.apply_note IS NOT NULL "
                            "RETURN p.id AS id, p.apply_url AS url, p.apply_label AS label, p.apply_note AS note")}
                self._send(200, result)

            elif self.path.startswith("/journey"):
                self._send(200, route_ops.inspect_journey(
                    body.get("journeyId") or "web-journey"))

            elif self.path.startswith("/step"):
                self._send(200, route_ops.complete_step(
                    body.get("stepId"), journey_id=body.get("journeyId") or "web-journey",
                    outcome=body.get("outcome") or "done"))

            elif self.path.startswith("/blocker"):
                step_id = body.get("stepId")
                report = body.get("report") or ""
                # The app knows programmes, the graph knows documents. If the step id does
                # not exist, let the full-text index decide which document she means, then
                # answer against the step that owns it.
                with qualify.Mcp() as m:
                    if not m.one("MATCH (s:Step {id: $id}) RETURN s.id AS id", {"id": step_id}):
                        hits = m.rows(
                            "CALL db.index.fulltext.queryNodes('docSearch', $q) YIELD node, score "
                            "RETURN node.id AS doc ORDER BY score DESC LIMIT 1", {"q": report})
                        if hits:
                            owner = m.one(
                                "MATCH (s:Step {document: $d}) RETURN s.id AS id LIMIT 1",
                                {"d": hits[0]["doc"]})
                            if owner:
                                step_id = owner["id"]
                    self._send(200, route_ops.handle_blocker(
                        step_id, report,
                        journey_id=body.get("journeyId") or "web-journey",
                        confirm=bool(body.get("confirm")), mcp=m))

            elif self.path.startswith("/understand"):
                # The optional model layer. No key means an empty set of facts, and the chat
                # asks its fixed question instead.
                facts = phrase_layer.read_words(body.get("text") or "")
                self._send(200, {"facts": facts, "understood": bool(facts),
                                 "model": phrase_layer.status()})

            elif self.path.startswith("/phrase"):
                # The packet is the engine's own output, handed back to us to be worded. It
                # is never re-computed here, so nothing in this path touches the graph.
                text, why = phrase_layer.phrase(body.get("packet"), body.get("kind") or "route")
                self._send(200, {"text": text, "phrased": text is not None, "reason": why,
                                 "model": phrase_layer.status()})

            else:
                self._send(404, {"error": "unknown path"})


def main():
    # .env first, so RELATE_BIN and the model's three variables can come from the file the
    # README documents. Shell exports still win.
    load_env_file()
    os.environ["RELATE_BIN"] = _resolve_relate()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"pathway engine on http://{HOST}:{PORT}  (relate={os.environ.get('RELATE_BIN', 'relate')})",
          flush=True)
    print(f"model layer: {'configured with ' + phrase_layer.model_name() if phrase_layer.configured() else 'not configured, fixed text only'}",
          flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    main()