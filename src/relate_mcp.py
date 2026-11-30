"""A minimal MCP stdio client for Relate.

The only path to the store the app takes: `relate serve --mcp stdio`, speaking
JSON-RPC to the three real tools it exposes - `get_schema`, `read_cypher` and
`write_cypher`. No direct database handle, no shelling out to the CLI for queries.

Shared by qualify.py and route.py so there is one transport implementation.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "data" / "pathway.rl"
RELATE = os.environ.get("RELATE_BIN", "relate")


class Mcp:
    def __init__(self, store=None):
        self.p = subprocess.Popen(
            [RELATE, "serve", "--mcp", "stdio", "--database", str(store or STORE)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", bufsize=1)
        self.n = 0
        self.call("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                 "clientInfo": {"name": "pathway", "version": "0.2"}})
        self.notify("notifications/initialized")

    def _send(self, msg):
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()

    def call(self, method, params):
        self.n += 1
        self._send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("MCP server closed the stream")
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if msg.get("id") == self.n:
                return msg

    def notify(self, method):
        self._send({"jsonrpc": "2.0", "method": method})

    def tool(self, name, **arguments):
        r = self.call("tools/call", {"name": name, "arguments": arguments})
        if r.get("error"):
            raise RuntimeError(f"{name}: {r['error']}")
        res = r["result"]
        payload = json.loads(res["content"][0]["text"])
        if res.get("isError"):
            raise RuntimeError(f"{name} failed: {payload}")
        return payload

    def rows(self, statement, parameters=None):
        return self.tool("read_cypher", statement=statement, parameters=parameters or {})["rows"]

    def one(self, statement, parameters=None):
        r = self.rows(statement, parameters)
        return r[0] if r else None

    def write(self, statement, parameters=None):
        """write_cypher returns no rows - only stats. Callers read the state back."""
        return self.tool("write_cypher", statement=statement, parameters=parameters or {})["stats"]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=15)
        except Exception:
            self.p.kill()


def lit(v):
    """A Cypher literal for a Python value."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, list):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    return json.dumps(str(v))