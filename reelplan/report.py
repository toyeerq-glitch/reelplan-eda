"""Package the current evidence into a self-contained, read-only browser report."""

from base64 import b64encode
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from . import __version__
from .files import fingerprint

WEB = Path(__file__).with_name("web")


def render(items, code, *, require_all=False, require_bound=False):
    """Escape raw-text delimiters even inside JSON, including untrusted CSV fields."""
    def read(filename):
        return (WEB / filename).read_text(encoding="utf-8").strip()

    script = read("report.js")
    digest = b64encode(sha256(script.encode("utf-8")).digest()).decode("ascii")
    # The four candidates are already in comparison. Avoid a second copy of the winning plan.
    keys = ("audit", "problem", "comparison", "checks", "replay", "oracle")
    packet = {k: items[k] for k in keys if k in items}
    packet.update(version=__version__, exit=code, requireAll=require_all, requireBound=require_bound,
                  digests={k: fingerprint(items[k]) for k in sorted(items)})
    data = json.dumps(packet, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    data = data.translate({ord(ch): f"\\u{ord(ch):04x}" for ch in "<>&\u2028\u2029"})
    return (read("report.html").replace("{{JS_HASH}}", digest)
            .replace("{{VERSION}}", escape(__version__)).replace("{{STYLE}}", read("report.css"))
            .replace("{{SCRIPT}}", script).replace("{{DATA}}", data)) + "\n"
