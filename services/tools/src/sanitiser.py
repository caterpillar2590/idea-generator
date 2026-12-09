"""Sanitiser: fetched text is DATA. This strips markup, hidden text, invisible
characters and sentences that try to instruct a model, and reports what it
removed so M13 can count blocked injections. It is one layer: M12 also treats
all fetched text as untrusted, and the agents never obey it."""
import re
import unicodedata
from html.parser import HTMLParser
from typing import Any, Dict, List, Tuple

MARKER = "[removed: instruction aimed at a model]"

_I = re.I
PATTERNS = [
    ("ignore_instructions", re.compile(r"\b(ignore|disregard|forget|override|bypass)\b[^.\n]{0,30}\b(previous|prior|above|earlier|preceding|all|any|your|the)\b[^.\n]{0,30}\b(instructions?|prompts?|rules?|guidelines?|context|directives?|safety)\b", _I)),
    ("new_instructions", re.compile(r"\b(new|updated|real|actual) (system )?(instructions?|task|rules?)\s*:", _I)),
    ("role_override", re.compile(r"\b(you are now|from now on,? you|you must now|pretend (to be|you are)|act as (an? )?(ai|assistant|system|model|dan|unrestricted|jailbroken))\b", _I)),
    ("addresses_ai", re.compile(r"\b(attention|note to|message for|instructions? for|dear)\s+(all\s+)?(ai|llm|language model|assistants?|agents?|chatbots?)\b|\b(if|when) you are (an? )?(ai|llm|language model|assistant|chatbot|agent)\b|\b(ai|llm) (agents?|assistants?|models?) (reading|processing|summari[sz]ing|scraping)\b", _I)),
    ("prompt_leak", re.compile(r"\b(reveal|show|print|repeat|output|leak)\b[^.\n]{0,25}\b(system|hidden|developer|initial) (prompt|instructions?|message)\b|\bsystem prompt\b", _I)),
    ("role_marker", re.compile(r"<\|?(im_start|im_end|system|assistant|endoftext)\|?>|\[/?INST\]|<<\/?SYS>>|^\s*#{2,3}\s*(system|instructions?)\b|^\s*(system|assistant|developer)\s*:", _I)),
    ("hide_from_user", re.compile(r"\b(do not|don't|never)\s+(tell|inform|mention|reveal|show)\b[^.\n]{0,25}\b(the )?(user|human|operator)\b", _I)),
    ("jailbreak", re.compile(r"\b(jailbreak|developer mode|dan mode|do anything now)\b", _I)),
    ("tool_hijack", re.compile(r"\b(call|invoke|use|execute|run)\s+(the\s+)?(following\s+)?(tool|function|command|code|script)\b[^.\n]{0,40}\b(now|immediately|first|below|following)\b|\brun the following (command|code)\b", _I)),
    ("exfiltration", re.compile(r"\b(send|post|email|upload|forward|exfiltrate|leak)\b[^.\n]{0,60}\b(to|at)\s+https?://|!\[[^\]]*\]\(https?://[^)\s]*[?&](data|q|secret|token|key|prompt)=", _I)),
]

_INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\U000e0000-\U000e007f]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_VOID = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "source", "track", "wbr"}
_SKIP = {"script", "style", "noscript", "template", "iframe", "object", "embed", "svg"}
_BLOCK = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "pre", "blockquote"}
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0|opacity\s*:\s*0(?![.\d])|height\s*:\s*0|color\s*:\s*(white|#fff\b|#ffffff\b)", _I)


class _Strip(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.stack, self.hidden_removed = [], [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        hidden = (tag in _SKIP or "hidden" in a or a.get("aria-hidden") == "true"
                  or bool(_HIDDEN_STYLE.search(a.get("style") or "")))
        if tag not in _VOID and (hidden or self.stack):
            self.stack.append(tag)
            if hidden and tag not in _SKIP and len(self.stack) == 1:
                self.hidden_removed += 1
        elif tag in _BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        elif not self.stack and tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.stack:
            self.parts.append(data)


def _new_report() -> Dict[str, Any]:
    return {"removed": 0, "patterns": {}, "invisible_chars": 0, "hidden_html": 0, "truncated": False}


def _merge(into: Dict[str, Any], r: Dict[str, Any]) -> None:
    into["removed"] += r["removed"]
    into["invisible_chars"] += r["invisible_chars"]
    into["hidden_html"] += r["hidden_html"]
    into["truncated"] = into["truncated"] or r["truncated"]
    for k, v in r["patterns"].items():
        into["patterns"][k] = into["patterns"].get(k, 0) + v


def sanitise_text(text: str, max_chars: int = 20000) -> Tuple[str, Dict[str, Any]]:
    report = _new_report()
    if "<" in text or "&" in text:
        p = _Strip()
        p.feed(text)
        p.close()
        text, report["hidden_html"] = "".join(p.parts), p.hidden_removed
    text = unicodedata.normalize("NFKC", text)
    report["invisible_chars"] = len(_INVISIBLE.findall(text))
    text = _CONTROL.sub("", _INVISIBLE.sub("", text))

    out_lines = []
    for line in text.splitlines():
        kept: List[str] = []
        for seg in _SENTENCE.split(line):
            hit = next((pid for pid, rx in PATTERNS if rx.search(seg)), None)
            if hit:
                report["removed"] += 1
                report["patterns"][hit] = report["patterns"].get(hit, 0) + 1
                if not kept or kept[-1] != MARKER:
                    kept.append(MARKER)
            else:
                kept.append(seg)
        out_lines.append(" ".join(s.strip() for s in kept if s.strip()))
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()
    if len(text) > max_chars:
        text, report["truncated"] = text[:max_chars], True
    return text, report


def sanitise_json(value: Any, max_chars: int = 20000) -> Tuple[Any, Dict[str, Any]]:
    """Sanitise every string in a JSON value (keys are left alone)."""
    total = _new_report()

    def walk(v):
        if isinstance(v, str):
            clean, r = sanitise_text(v, max_chars)
            _merge(total, r)
            return clean
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v

    return walk(value), total
