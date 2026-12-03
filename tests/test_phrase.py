"""Model layer test: does it stay inside its vocabulary, and does the fence hold?

Two claims are checked here, both without a key, without a network and without a model:

  The model may never write a fact into the fact list. Everything it says is filtered
  through the vocabulary the intake cards use, so a guess is dropped rather than stored.

  The model may never invent a number or an identifier when it phrases. Every one of them
  has to appear in the packet it was handed, and a failure falls back instead.

Run it with no arguments and no framework:

    python tests/test_phrase.py
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# the layer must behave with nothing configured, so make sure nothing is
for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL"):
    os.environ.pop(name, None)

sys.path.insert(0, str(ROOT / "src"))

import phrase  # noqa: E402
import server  # noqa: E402

failures = []


def check(label, condition, detail=""):
    mark = "PASS" if condition else "FAIL"
    print(f"  [{mark}] {label}" + (f"  ({detail})" if detail and not condition else ""))
    if not condition:
        failures.append(label)


print("1. with nothing configured, everything falls back")
check("not configured", phrase.configured() is False)
check("her words read as nothing", phrase.read_words("I need help with childcare") == {})
text, why = phrase.phrase({"steps": [{"title": "Apply for SNAP"}]})
check("nothing gets phrased", text is None)
check("and it says why", why == "no model configured", why)
check("the key is never echoed", "key" not in phrase.status())

print("\n2. the fact vocabulary is enforced, not corrected")
check("a known need is kept", phrase.validate('{"needs": ["food"]}') == {"needs": ["food"]})
check("an unknown need is dropped",
      phrase.validate('{"needs": ["food", "pizza"]}') == {"needs": ["food"]})
check("an unknown band is dropped", phrase.validate('{"incomeBand": "1-2k"}') == {})
check("a known band is kept",
      phrase.validate('{"incomeBand": "1500-2500"}') == {"incomeBand": "1500-2500"})
check("help ids are lowercased and deduped",
      phrase.validate('{"helpAlready": ["WIC", "snap", "wic"]}') == {"helpAlready": ["wic", "snap"]})
check("an unknown help value is dropped",
      phrase.validate('{"helpAlready": ["Food assistance (SNAP)"]}') == {})
check("a decimal adult count is truncated, not trusted",
      phrase.validate('{"adults": 3.7}') == {"adults": 3})
check("an impossible adult count is dropped", phrase.validate('{"adults": 99}') == {})
check("a boolean is not a number", phrase.validate('{"adults": true}') == {})
check("out-of-range ages go, in-range ages stay",
      phrase.validate('{"childAges": [2, "4", 25]}') == {"childAges": [2]})
check("a city is trimmed", phrase.validate('{"city": "  Indianapolis  "}') == {"city": "Indianapolis"})
check("prose instead of JSON is nothing", phrase.validate("she has three children") == {})
check("fenced JSON is still read",
      phrase.validate('```json\n{"pregnant": true}\n```') == {"pregnant": True})

print("\n3. the fence: no number and no identifier that is not in the packet")
packet = {"steps": [{"title": "Apply for SNAP", "body": "The limit for four people is $3,575 a month.",
                     "rule": {"id": "in_snap_income"}}]}
packet_text = json.dumps(packet, ensure_ascii=False, sort_keys=True)
check("a number from the packet passes",
      phrase.fence_ok("Your household limit is $3,575 a month.", packet_text)[0] is True)
check("the same number without commas passes",
      phrase.fence_ok("The limit is 3575.", packet_text)[0] is True)
check("an invented number fails",
      phrase.fence_ok("Your limit is $9,999 a month.", packet_text)[0] is False)
check("and the failure names the number",
      "9,999" in phrase.fence_ok("Your limit is $9,999 a month.", packet_text)[1])
check("an identifier from the packet passes",
      phrase.fence_ok("The rule in_snap_income applies.", packet_text)[0] is True)
check("an identifier from nowhere fails",
      phrase.fence_ok("Your case is ADJUNCT_INCOME.", packet_text)[0] is False)
check("an invented date fails",
      phrase.fence_ok("Bring it by 2027-01-04.", packet_text)[0] is False)
check("nothing back is a failure",
      phrase.fence_ok("", packet_text)[0] is False)
# The model writes its list as "1. ...", and treating that 1 as an invented number made the
# checklist show nothing at all. Numbering is not a fact; a bare number in a sentence still is.
check("list numbering is not an invented number",
      phrase.fence_ok("1. Gather your pay stubs.\n2. Then apply.", packet_text)[0] is True)
check("a numbered item with a real invented figure still fails",
      phrase.fence_ok("1. The limit is $9,999.", packet_text)[0] is False)
check("a bare number inside a sentence is still checked",
      phrase.fence_ok("You need 7 documents.", packet_text)[0] is False)

print("\n4. a request to an OpenRouter endpoint asks for no data collection")
os.environ["OPENAI_API_KEY"] = "not-a-real-key"
os.environ["OPENAI_MODEL"] = "some/model"
os.environ["OPENAI_BASE_URL"] = "https://openrouter.ai/api/v1"
body = phrase.request_body([{"role": "user", "content": "hi"}])
check("data collection is denied", body.get("provider", {}).get("data_collection") == "deny")
check("zero retention is required", body.get("provider", {}).get("zdr") is True)
check("the model is named", body.get("model") == "some/model")
check("it does not decide anything: temperature is 0", body.get("temperature") == 0)
os.environ["OPENAI_BASE_URL"] = "https://api.example.com/v1"
check("a plain OpenAI-compatible endpoint gets no OpenRouter fields",
      "provider" not in phrase.request_body([{"role": "user", "content": "hi"}]))
for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL"):
    os.environ.pop(name, None)

print("\n5. the ids the layer may write are the ids the engine accepts")
# The intake once stored the label "Food assistance (SNAP)" where the engine wanted "snap",
# so the answer was dropped without a word. This is that bug, checked from this side.
check("same five ids as server.py", phrase.HELP_IDS == set(server.PROGRAMME_IDS),
      f"{sorted(phrase.HELP_IDS)} vs {sorted(server.PROGRAMME_IDS)}")

print("\n6. the .env file the README documents is read, and never overrides the shell")
# Ten lines of parsing rather than a dependency, so it is checked here rather than trusted.
sample = Path(tempfile.mkdtemp()) / ".env"
sample.write_text(
    "# a comment\n"
    "\n"
    "OPENAI_MODEL=from-the-file\n"
    'OPENAI_BASE_URL="https://example.test/v1"\n'
    "MALFORMED LINE\n",
    encoding="utf-8",
)
for name in ("OPENAI_MODEL", "OPENAI_BASE_URL"):
    os.environ.pop(name, None)
loaded = server.load_env_file(sample)
check("the file is read", "OPENAI_MODEL" in loaded and "OPENAI_BASE_URL" in loaded, str(loaded))
check("a bare value is taken", os.environ.get("OPENAI_MODEL") == "from-the-file")
check("quotes are stripped", os.environ.get("OPENAI_BASE_URL") == "https://example.test/v1")
check("comments, blanks and malformed lines are skipped", len(loaded) == 2, str(loaded))
os.environ["OPENAI_MODEL"] = "from-the-shell"
os.environ.pop("OPENAI_BASE_URL", None)  # so the file still has something to give
check("the shell wins over the file", server.load_env_file(sample) == ["OPENAI_BASE_URL"]
      and os.environ.get("OPENAI_MODEL") == "from-the-shell")
check("a missing file is not an error", server.load_env_file(Path("no-such-file.env")) == [])

# Windows editors write a byte order mark. Without utf-8-sig the BOM rides along on the
# first key and that one variable disappears with no error at all.
bom = Path(tempfile.mkdtemp()) / ".env"
bom.write_bytes("\ufeffOPENAI_MODEL=after-a-bom\nOPENAI_API_KEY=also-here\n".encode("utf-8"))
for name in ("OPENAI_MODEL", "OPENAI_API_KEY"):
    os.environ.pop(name, None)
server.load_env_file(bom)
check("a file saved with a BOM still gives up its first key",
      os.environ.get("OPENAI_MODEL") == "after-a-bom", repr(os.environ.get("OPENAI_MODEL")))
check("and its second key too", os.environ.get("OPENAI_API_KEY") == "also-here")
for name in ("OPENAI_MODEL", "OPENAI_BASE_URL", "OPENAI_API_KEY"):
    os.environ.pop(name, None)

if failures:
    print(f"\n{len(failures)} check(s) failed: {failures}")
    sys.exit(1)
print("\nall checks passed")
