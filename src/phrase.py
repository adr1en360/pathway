"""The optional model layer: her words into facts, a computed packet into plain English.

Two jobs, and no others:

  1. read_words()  her typed words become the same structured facts the intake cards produce
  2. phrase()      a packet the engine already computed is written in simple English

The engine does not import this file and does not change. No verdict, no edge and no route
is decided here, and nothing here writes to the graph. With no key configured both
functions return None or {}, and the caller keeps its fixed text and its fixed questions.

The fence: the model may choose its words, never its facts. Every number and every
identifier in its output has to appear in the packet it was handed, checked by fence_ok()
after the call, in code. When the check fails the caller uses the fixed text.

Configuration is by environment, and the provider is wherever the base URL points:

    export OPENAI_BASE_URL=https://openrouter.ai/api/v1   # or any OpenAI-compatible endpoint
    export OPENAI_MODEL=<the model that actually runs>
    export OPENAI_API_KEY=<your key>

Nothing is sent anywhere until both jobs are called with a key set. When the base URL is an
OpenRouter one, every request asks for providers that do not collect her data and that keep
nothing (data_collection "deny", zdr true). Excluding Safety Retention endpoints as well is
an account setting on the key, not something a request can demand.
"""

import json
import os
import re
import urllib.request

TIMEOUT = 25

# The vocabulary the model is allowed to write into. These are the same values the intake
# cards store and the same ids server.py maps onto graph programmes, so a guess can never
# become a fact: anything outside these lists is dropped before it reaches the engine.
NEEDS = {"food", "childcare", "health-cover", "school-meals"}
BANDS = {"under-1500", "1500-2500", "2500-3500", "over-3500"}
HELP_IDS = {"snap", "wic", "medicaid", "ccdf", "school"}

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_IDENT = re.compile(r"\b[A-Z][A-Z0-9_]{2,}\b")

# List numbering is not a fact. The model wrote its list as "1. Proof of income", the fence read
# that 1 as an invented number, and the checklist silently showed nothing at all. Ordinals at the
# start of a line or a sentence are skipped; every amount, date, percentage and identifier is
# still checked, and a bare number inside a sentence still is.
_LIST_MARKER = re.compile(r"(?:^|[\n.;:!?]\s*)(\d{1,2})[.)](?=\s|$)")


def _checked_numbers(text):
    markers = {m.start(1) for m in _LIST_MARKER.finditer(text)}
    return [m for m in _NUMBER.finditer(text) if m.start() not in markers]


def _around(text, start, end):
    """A little context for a rejection, so a silent fallback can be diagnosed."""
    return " ".join(text[max(0, start - 36):end + 36].split())


def base_url():
    return os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1"


def model_name():
    # no default: the setup has to name the model that actually runs, so a made-up name can
    # never be the thing a judge reads
    return os.environ.get("OPENAI_MODEL") or ""


def api_key():
    return os.environ.get("OPENAI_API_KEY") or ""


def configured():
    return bool(api_key() and model_name())


def status():
    """What the server can report without ever echoing the key."""
    return {"configured": configured(), "base_url": base_url(), "model": model_name()}


def request_body(messages):
    body = {"model": model_name(), "messages": messages, "temperature": 0}
    if "openrouter" in base_url().lower():
        # Per-request, from OpenRouter's own provider routing docs: "deny" uses only
        # providers that do not collect user data, and zdr restricts routing to endpoints
        # that keep nothing after processing.
        body["provider"] = {"data_collection": "deny", "zdr": True}
    return body


def _chat(messages):
    """One call. Any failure at all is a None, because the fixed text is always there."""
    try:
        req = urllib.request.Request(
            base_url().rstrip("/") + "/chat/completions",
            data=json.dumps(request_body(messages)).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "authorization": "Bearer " + api_key(),
            },
        )
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            payload = json.load(r)
        return payload["choices"][0]["message"]["content"]
    except Exception:  # noqa: BLE001 - no key, no network, a refusal, a bad shape
        return None


def _json_object(raw):
    """The model was asked for JSON. Take the outermost braces and parse only that."""
    if not raw:
        return None
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        got = json.loads(raw[start:end + 1])
    except json.JSONDecodeError:
        return None
    return got if isinstance(got, dict) else None


def _whole(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    n = int(value)
    return n if low <= n <= high else None


def _from_set(value, allowed):
    if isinstance(value, str) and value.strip().lower() in allowed:
        return value.strip().lower()
    return None


def _from_set_list(value, allowed, limit=8):
    if not isinstance(value, list):
        return None
    kept = []
    for item in value:
        ok = _from_set(item, allowed)
        if ok and ok not in kept:
            kept.append(ok)
    return kept[:limit] if kept else None


def validate(raw):
    """Keep only answers inside the vocabulary. Everything else is dropped, not corrected."""
    got = _json_object(raw)
    if not got:
        return {}
    facts = {}
    for key, value in (
        ("needs", _from_set_list(got.get("needs"), NEEDS, 4)),
        ("helpAlready", _from_set_list(got.get("helpAlready"), HELP_IDS, 5)),
        ("adults", _whole(got.get("adults"), 1, 12)),
        ("hours", _whole(got.get("hours"), 0, 100)),
        ("incomeBand", _from_set(got.get("incomeBand"), BANDS)),
        ("works", got.get("works") if isinstance(got.get("works"), bool) else None),
        ("pregnant", got.get("pregnant") if isinstance(got.get("pregnant"), bool) else None),
    ):
        if value is not None:
            facts[key] = value
    ages = got.get("childAges")
    if isinstance(ages, list):
        kept = [n for n in (_whole(a, 0, 18) for a in ages) if n is not None]
        if kept:
            facts["childAges"] = kept[:8]
    city = got.get("city")
    if isinstance(city, str) and city.strip():
        facts["city"] = city.strip()[:40]
    return facts


def fence_ok(words, packet_text):
    """True when every number and identifier in `words` already appears in the packet.

    This is the only thing standing between "the model phrases" and "the model invents", so
    it is code and not a line in the prompt. It cannot catch a fact asserted in words with no
    number in it, which is why the caller still keeps its fixed text.
    """
    if not words or not words.strip():
        return False, "nothing came back"
    packet_numbers = {n.replace(",", "") for n in _NUMBER.findall(packet_text)}
    for m in _checked_numbers(words):
        if m.group(0).replace(",", "") not in packet_numbers:
            return False, (f"a number that is not in the packet: {m.group(0)}"
                           f"  (...{_around(words, m.start(), m.end())}...)")
    packet_idents = set(_IDENT.findall(packet_text))
    for m in _IDENT.finditer(words):
        if m.group(0) not in packet_idents:
            return False, (f"an identifier that is not in the packet: {m.group(0)}"
                           f"  (...{_around(words, m.start(), m.end())}...)")
    return True, ""


READ_PROMPT = """You turn one mother's own words about benefits into structured answers.

Return a JSON object only, with any of these keys you can tell from her words, and leave the
rest out:
  needs: array from [food, childcare, health-cover, school-meals]
  adults: integer, how many adults in the home
  childAges: array of integers, each child's age
  city: string
  incomeBand: one of [under-1500, 1500-2500, 2500-3500, over-3500]
  works: true or false
  hours: integer, hours she works a week
  pregnant: true or false
  helpAlready: array from [snap, wic, medicaid, ccdf, school]

If her words do not say, leave the key out. Never guess and never fill a gap: if she describes
her hours in words without a number, such as "part time", leave hours out rather than choosing a
number for her. Answer with the JSON object and nothing else."""

PHRASE_PROMPT = """Rewrite the packet below in short, simple English for a mother in Indiana.

Use only what the packet says. Add no number, no date, no rule, no document name and no
programme that is not already in it. Do not advise and do not promise. Say what the packet
says in the order it matters to her, in plain sentences, and keep it under 90 words.

What she is looking at: {kind}

Packet:
{packet}"""


def read_words(text):
    """Job 1. Her typed words to validated facts. An empty dict means ask the fixed question."""
    if not configured() or not (text or "").strip():
        return {}
    return validate(_chat([
        {"role": "system", "content": READ_PROMPT},
        {"role": "user", "content": text.strip()[:2000]},
    ]))


def phrase(packet, kind="route"):
    """Job 2. A computed packet in her words.

    Returns (text, reason). Text is None when the caller must use its fixed sentence, and the
    reason says why, so the fallback is never silent.
    """
    if not configured():
        return None, "no model configured"
    if not packet:
        return None, "nothing to phrase"
    packet_text = json.dumps(packet, ensure_ascii=False, sort_keys=True)
    words = _chat([
        {"role": "system", "content": PHRASE_PROMPT.format(kind=kind, packet=packet_text)},
        {"role": "user", "content": "Write it for her now."},
    ])
    ok, why = fence_ok(words or "", packet_text)
    if not ok:
        return None, why
    return words.strip(), ""
