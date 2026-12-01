"""A filing as text the agent can search and read, and that quotes can be checked against."""
import html
import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILINGS = ROOT / "data" / "filings"
WRAP = 1200           # no line shown to the agent is longer than this


def normalize(text: str) -> str:
    """Reduce text to what must match for a quote to count as found: table pipes,
    markdown escapes and runs of whitespace are layout, not content."""
    text = html.unescape(text).replace(" ", " ").replace("’", "'").replace("‘", "'")
    text = text.replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    text = text.replace("\\", "").replace("|", " ")
    return re.sub(r"\s+", " ", text).strip()


def _wrap(line: str) -> list:
    """Split a very long line at sentence ends so it can be read in pieces."""
    if len(line) <= WRAP:
        return [line]
    out, rest = [], line
    while len(rest) > WRAP:
        cut = max(rest.rfind(". ", 0, WRAP), rest.rfind(" | ", 0, WRAP), rest.rfind(" ", 0, WRAP))
        cut = WRAP if cut < WRAP // 2 else cut + 1
        out.append(rest[:cut])
        rest = rest[cut:]
    return out + [rest]


@dataclass
class Filing:
    name: str
    meta: dict
    lines: list            # numbered from 1 when shown to the agent
    normalized: str

    @classmethod
    def from_text(cls, name: str, text: str, meta: dict) -> "Filing":
        lines = [piece for raw in text.splitlines() for piece in _wrap(raw.rstrip())]
        return cls(name=name, meta=meta, lines=lines, normalized=normalize(text))

    @classmethod
    def load(cls, name: str) -> "Filing":
        index = json.loads((FILINGS / "index.json").read_text())
        return cls.from_text(name, (FILINGS / name).read_text(), index[name])

    def contains(self, quote: str) -> bool:
        q = normalize(quote)
        return len(q) > 0 and q in self.normalized

    def search(self, query: str, limit: int = 12) -> list:
        """Lines containing every word of the query, case-insensitively: [(line number, excerpt)]."""
        words = [w for w in normalize(query).lower().split() if w]
        hits = []
        for i, line in enumerate(self.lines, start=1):
            low = normalize(line).lower()
            if words and all(w in low for w in words):
                at = low.find(words[0])
                clean = normalize(line)
                start = max(0, at - 200)
                excerpt = clean[start:start + 500]
                hits.append((i, ("..." if start else "") + excerpt + ("..." if start + 500 < len(clean) else "")))
                if len(hits) >= limit:
                    break
        return hits

    def read(self, start: int, end: int, limit: int = 80) -> list:
        """Lines start..end inclusive (at most `limit`): [(line number, text)]."""
        start = max(1, int(start))
        end = min(len(self.lines), int(end), start + limit - 1)
        return [(i, self.lines[i - 1]) for i in range(start, end + 1)]


class _Text(HTMLParser):
    """HTML to text: one line per block, table cells joined with ' | '."""
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "hr"}
    SKIP = {"script", "style", "head", "ix:header"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in ("td", "th"):
            self.out.append(" | ")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(source: str) -> str:
    parser = _Text()
    parser.feed(source)
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in "".join(parser.out).splitlines()]
    return "\n".join(ln for ln in lines if ln and ln != "|")
