"""Readable employer copy for new structured feeds and older text snapshots."""
import html
import re
from html.parser import HTMLParser


class _PostingText(HTMLParser):
    blocks = {"br", "p", "div", "li", "ul", "ol", "section", "tr",
              "h1", "h2", "h3", "h4", "h5", "h6", "hr"}

    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif tag in self.blocks:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
        elif tag in self.blocks:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(re.sub(r"\s+", " ", data))


def clean_lines(text):
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def html_text(source):
    if not source:
        return ""
    if re.search(r"&lt;(?:p|div|li|ul|ol|h[1-6]|br|strong|span|section|a)\b", source, re.I):
        source = html.unescape(source)
    if not re.search(r"<[a-z][\w-]*(?:\s|/?>)", source, re.I):
        return clean_lines(html.unescape(source))
    parser = _PostingText()
    parser.feed(source)
    parser.close()
    return clean_lines("".join(parser.parts))


_BOUNDARY = re.compile(r"""(?<=[.!?])\s+(?=[A-Z0-9"'(])""")
_ABBREVIATION = re.compile(
    r"\b(?:[A-Za-z]\.|(?:[A-Za-z]\.){2,}|e\.g\.|i\.e\.|Mr\.|Mrs\.|Dr\.|Prof\.|vs\.|No\.)$", re.I)


def description_points(text):
    """Keep original order, numbers and qualifiers; never invent section headings."""
    points = []
    for line in re.split(r"[\n\r??]+", text or ""):
        line = re.sub(r"^\s*[-*]\s+", "", line).strip()
        if not line:
            continue
        start = 0
        for boundary in _BOUNDARY.finditer(line):
            part = line[start:boundary.start()]
            if _ABBREVIATION.search(part) or re.fullmatch(r"\d+\.", part):
                continue
            points.append(part)
            start = boundary.end()
        points.append(line[start:])
    return points


_SECTION = re.compile(
    r"^(?:minimum qualifications|basic qualifications|required qualifications|qualifications|"
    r"requirements|eligibility|what (?:we['']re looking for|you['']ll (?:do|bring))|"
    r"who you are|responsibilities|your role|what you will do)\s*:?$", re.I)
_LOW_PRIORITY = re.compile(
    r"\b(?:equal opportunity|discrimina\w*|protected (?:class|characteristic)|reasonable accommodation|"
    r"privacy (?:notice|policy)|diversity|our mission|our (?:company|benefits)|founded in)\b", re.I)
_REQUIREMENT = re.compile(
    r"\b(?:must|required|currently enrolled|eligible|eligibility|graduat(?:e|ion|ing)|"
    r"final[- ]year|penultimate|experience (?:with|in)|proficien\w*|\d+\+? years?|apply by|deadline)\b", re.I)
_DUTY = re.compile(
    r"^(?:(?:you (?:will|would)|you['']ll|this role will)\s+)?"
    r"(?:build|develop|design|implement|own|deliver|work|contribute|collaborate|manage|support|"
    r"maintain|create|analy[sz]e|research|monitor|test|lead|drive|partner|optimi[sz]e)\b", re.I)


def highlights(points):
    """Select up to four role-specific source points without rewriting employer claims."""
    ranked = []
    section = False
    seen = set()
    for index, point in enumerate(points):
        if _SECTION.fullmatch(point.rstrip(".")):
            section = True
            continue
        if point.endswith(":") or len(point.split()) < 2:
            section = False
            continue
        if _LOW_PRIORITY.search(point) or point in seen:
            continue
        seen.add(point)
        score = 4 * bool(_REQUIREMENT.search(point)) + 4 * bool(_DUTY.search(point)) + 2 * section
        if score:
            # Prefer single readable points to concatenated lists from legacy snapshots.
            ranked.append((score - (len(point) > 450) * 2, index, point))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [point for _, _, point in sorted(ranked[:4], key=lambda item: item[1])]

