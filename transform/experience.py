"""Read the years of experience a job description requires."""
import html
import re

WORDS = {w: n for n, w in enumerate(
    "one two three four five six seven eight nine ten".split(), start=1)}
NUMBER = r"(?:\d{1,2}(?:\.\d)?|" + "|".join(WORDS) + r")"
MENTION = re.compile(
    rf"(?<![\w.])(?P<low>{NUMBER})(?:\s*\(\d{{1,2}}\))?\s*(?P<plus>\+)?"
    rf"(?:\s*(?:-|–|—|to)\s*{NUMBER})?\s*(?P<plus2>\+)?\s*"
    r"(?:years?|yrs?)\b['’]?(?P<plus3>\s*\+)?", re.I)

# What makes a number of years read as a requirement
LEAD_IN = re.compile(r"(\bat least|\bminimum(?: of)?|\bmin\.?|experience\s*[:\-]?)\s*$", re.I)
FOLLOWED_BY = re.compile(
    r"^\s*(of|in|as|experience|working|managing|leading|hands|relevant|proven|prior|"
    r"professional|industry)\b", re.I)
# What shows it is not one: the company boasting, or time left in a degree
BOAST = re.compile(
    r"(\bwe(['’]ve| have| bring)\b[^.]{0,30}|\bour [\w ]{0,20}(has|have|brings?)\b[^.]{0,20}|"
    r"\b(for|over|in) the (past|last) |\bfor (over |more than |nearly )?)$", re.I)
COMMITMENT = re.compile(r"\bcommit\w*\b[^.]{0,40}$", re.I)
STUDIES = re.compile(
    r"^\s*(left|remaining|until|before|to go|to graduat|of (your )?(studies|study|degree|school)|"
    r"ago|old|of age|in business|commitment)", re.I)

HEBREW = (
    (re.compile(r"(\d{1,2})\s*\+?\s*(?:[-–]\s*\d{1,2}\s*)?(?:שנים|שנות)\s*(?:של\s*)?(?:ני?סיון|ניסיון)"), None),
    (re.compile(r"(?:ני?סיון|ניסיון)\s*(?:של\s*)?(?:לפחות\s*)?(\d{1,2})\s*(?:\+\s*)?(?:שנים|שנות)"), None),
    (re.compile(r"שנתיים\s*(?:של\s*)?(?:ני?סיון|ניסיון)"), 2),
)

OPTIONAL = re.compile(r"nice[\s-]to[\s-]have|advantage|preferred|\ba plus\b|\bpluses\b|bonus|יתרון", re.I)
REQUIRED_HEADING = re.compile(
    r"requirement|qualification|responsib|what you|who you|about|must|looking for|דרישות|תיאור", re.I)
MAX_BELIEVABLE = 15


def to_text(markup):
    """HTML (Greenhouse sends it entity-escaped) to plain text, one block per line."""
    text = html.unescape(markup or "")
    text = re.sub(r"(?i)</?(p|li|ul|ol|div|br|h\d|tr)\b[^>]*>", "\n", text)
    return html.unescape(re.sub(r"<[^>]+>", " ", text)).replace("\xa0", " ")


def _value(token):
    return WORDS.get(token.lower()) or float(token)


def _in_clause(clause):
    for match in MENTION.finditer(clause):
        before, after = clause[:match.start()], clause[match.end():]
        if BOAST.search(before) or COMMITMENT.search(before) or STUDIES.search(after):
            continue
        required = (
            match["plus"] or match["plus2"] or match["plus3"] or LEAD_IN.search(before)
            or FOLLOWED_BY.search(after) or "experience" in after[:60].lower())
        if required:
            yield _value(match["low"])
    for pattern, fixed in HEBREW:
        for match in pattern.finditer(clause):
            yield fixed or float(match.group(1))


def years_required(description):
    """The highest minimum asked for, or None if the text states none.

    "2-4 years" counts as 2. Lines marked as optional or "an advantage" are ignored.
    """
    found, optional_section = [], False
    for line in to_text(description).split("\n"):
        line = line.strip()
        if 0 < len(line) <= 60 and not MENTION.search(line):  # looks like a heading
            if OPTIONAL.search(line):
                optional_section = True
            elif REQUIRED_HEADING.search(line):
                optional_section = False
        if optional_section:
            continue
        for clause in re.split(r"(?<!\bmin)\.\s|[;•]", line):
            if not OPTIONAL.search(clause):
                found += [v for v in _in_clause(clause) if v <= MAX_BELIEVABLE]
    return max(found) if found else None
