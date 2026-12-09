"""Check the site's pages against the house style.

    python site/tools/style_check.py              check every page in site/
    python site/tools/style_check.py PATH ...     check these files or folders
    python site/tools/style_check.py --report     counts per file, never fails
    python site/tools/style_check.py --strict     warnings fail too

Checks Markdown pages, the text in the site's HTML includes and layouts, and
the text values in _data/*.yml (except the credits register, whose titles
belong to other authors). Code blocks, inline code, Liquid tags, HTML
comments and link addresses are skipped; figure captions and alt text are
checked.

The rules are those of the style guide (sections 2 to 4). Errors make the
script exit with 1, so the publish script stops. A false alarm on one line
is silenced with an HTML comment on that line:

    <!-- style-ok -->                 every rule
    <!-- style-ok: heading-case -->   one rule (several may be listed,
                                      separated by commas)

Uses the standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"_site", "vendor", ".bundle", ".jekyll-cache", ".sass-cache",
             "tools", "node_modules", ".git", "assets"}
SKIP_DATA = {"credits.yml"}

# Names that keep their capitals inside a sentence-case heading. Add to this
# list rather than silencing a heading by hand.
PROPER_NOUNS = {
    # People and places
    "Mr.", "Richardi", "Daniel", "Punahou", "Hawaii", "Honolulu", "Dijkstra",
    "Dijkstra's", "Knuth", "Turing", "Lovelace", "Babbage", "Hopper", "Hoare",
    "Bellman", "Ford", "Kruskal", "Prim", "Huffman", "Euler", "Euler's",
    "Königsberg", "Apollo", "Nokia", "Atari", "Nintendo", "Commodore",
    # Software and companies
    "Godot", "GDScript", "Python", "Java", "JavaScript", "C", "C++", "C#",
    "GitHub", "Git", "Meta", "Quest", "Quest's", "OpenXR", "Android", "Windows",
    "macOS", "Linux", "Visual", "Studio", "Code", "VS", "Marp", "Jekyll",
    "Just", "Docs", "Class", "Kenney", "Wikimedia", "Commons", "Creative",
    "Steam", "Unity", "Unreal", "Blender", "Markdown", "Ruby", "Pages",
    # Course names
    "DSA", "Lab", "FixedArray", "ListNode", "GameState", "Hello", "XR",
    "Unit", "Units", "Chapter", "Section", "Figure", "Table", "Part", "Class",
    "Classes", "A", "B", "I", "O", "Big",
    # Games
    "Snake", "Tetris", "Minecraft", "Rogue", "NetHack", "Pac-Man", "Zelda",
    "Dungeons", "Dragons", "Gloomhaven", "Chess", "Go", "Scrabble",
    # Languages and peoples
    "English", "American", "British", "Hawaiian",
}
# Names of several words, such as the course title.
PROPER_PHRASES = ["Data Structures and Algorithms", "Data Structures & Algorithms", "Just the Docs", "Just the Class",
                  "Creative Commons", "Visual Studio Code", "Meta Quest"]
# Small words that are never capitalized inside a sentence-case heading.
FUNCTION_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into",
    "of", "on", "or", "over", "the", "to", "under", "with", "without", "its",
    "is", "are", "be", "your", "our", "their", "this", "that", "these",
}

STOCK_PHRASES = [
    r"\blet'?s dive\b", r"\blet us dive\b", r"\bdiv(?:e|es|ing) (?:right )?in(?:to)?\b",
    r"\bdeep[- ]dive\b", r"\bdelv(?:e|es|ed|ing)\b",
    r"\bin this (?:lesson|page|chapter|section|unit|guide),? we(?:'ll| will) "
    r"(?:explore|learn|look|dive|discover|cover)",
    r"\bit(?:'s| is) worth (?:noting|mentioning|pointing out|remembering)\b",
    r"\bit(?:'s| is) important to (?:note|remember|understand|recognize|keep in mind|realize)\b",
    r"\bcrucial(?:ly)?\b", r"\bvital(?:ly)?\b", r"\brobust(?:ly|ness)?\b",
    r"\bseamless(?:ly)?\b", r"\bleverag(?:e|es|ed|ing)\b",
    r"\bunlock(?:s|ed|ing)? (?:the |your |its |their |a )?(?:full |true )?"
    r"(?:potential|power|possibilit\w+|secrets?)\b",
    r"\bjourneys?\b", r"\bpowerful(?:ly)?\b", r"\bgame[- ]changers?\b",
    r"\bkey takeaways?\b", r"\bin summary\b", r"\bto sum up\b",
    r"\bin conclusion\b", r"\bhere'?s the thing\b",
    r"\bharness(?:es|ed|ing)? the\b", r"\bembark(?:s|ed|ing)?\b",
    r"\belevat(?:e|es|ing) (?:your|the|our)\b", r"\bempower(?:s|ed|ing|ment)?\b",
    r"\bsupercharg\w*", r"\btapestry\b", r"\bin the realm of\b",
    r"\bnavigat(?:e|ing) the (?:world|complexities|landscape|realm)\b",
    r"\bthe \w+ landscape\b", r"\ba testament to\b",
    r"\bplays? an? (?:key|pivotal|vital|crucial|important) role\b",
    r"\bin today'?s (?:world|digital|fast)", r"\bat the end of the day\b",
    r"\bpivotal\b", r"\bmeticulous(?:ly)?\b",
]
STOCK_RE = [re.compile(p, re.I) for p in STOCK_PHRASES]

NOT_JUST_RE = re.compile(
    r"\b(?:it|this|that)(?:'s| is|\s+isn'?t|\s+is not)\s+(?:not\s+)?(?:just|only|merely)\b"
    r"[^.!?]{1,80}?[,;:]\s*(?:it'?s|it is|this is|but)\b", re.I)
OPENER_RE = re.compile(r"^(?:ever wonder(?:ed)?|have you ever|did you know|what if)\b", re.I)
CHEER_RE = re.compile(
    r"\byou'?ve got this\b|\bhappy coding\b|\bgreat job\b|\bawesome\b|"
    r"\blet'?s go\b|\bnice work\b|\bwell done\b|\bwoo+hoo+\b", re.I)
HEDGE_RE = re.compile(r"\b(?:simply|obviously|basically|essentially|of course)\b", re.I)

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF☀-➿⬀-⯿←-⇿"
    "•■-◿️‍]")
EM_DASH_RE = re.compile(r"—|&mdash;|(?<![-|:])\s--\s(?![-|])|(?<=\w)--(?=\w)")
BOLD_LABEL_RE = re.compile(
    r"^\s*(?:>\s*)*(?:[-*+]\s+|\d+[.)]\s+)?"
    r"(?:(\*\*|__)[^*_\n]+?\1\s*[:.—–]|(\*\*|__)[^*_\n]+?[:.]\2)")

# British spellings (style guide section 4.1).
BRITISH_WORDS = [
    r"licences?",
    r"(?:col|flav|hon|hum|lab|neighb|fav|behavi|arm|harb|rum|vap|od|sav|endeav|vig|rig|parl|tum|splend|val|clam)"
    r"our(?:s|ed|ing|ite|ites|able|ably|less|ful|er|ers|hood|y)?",
    r"(?:cent|met|lit|theat|fib|calib|somb|spect|lust|meag|sab)re[sd]?",
    r"\w*lys(?:e|es|ed|ing)",
    r"(?:label|model|travel|cancel|signal|level|fuel|tunnel|channel|panel|quarrel|funnel|equal|dial|rival|total"
    r"|marshal|pedal|shovel|swivel|unravel|bevel|grovel|marvel|counsel|duel|enamel)l(?:ed|ing|er|ers)",
    r"counsellors?", r"jewellery", r"marvellous",
    r"grey(?:s|ed|ish|er|est)?", r"programmes?", r"defences?", r"offences?",
    r"practis(?:e|es|ed|ing)", r"judgements?", r"artefacts?", r"amongst", r"whilst",
    r"towards", r"learnt", r"spelt", r"enrol(?:s|ment|ments)?", r"fulfil(?:s|ment)?",
    r"skilful(?:ly)?", r"catalogu(?:e|es|ed|ing)", r"analogues?", r"cheques?",
    r"tyres?", r"aluminium", r"maths", r"aeroplanes?", r"manoeuvr\w*",
    r"ploughs?", r"sceptic\w*", r"storeys", r"moulds?", r"ageing", r"cosy",
    r"focuss(?:ed|ing)", r"benefitt(?:ed|ing)",
]
BRITISH_RE = re.compile(r"\b(?:" + "|".join(BRITISH_WORDS) + r")\b", re.I)
ISE_RE = re.compile(r"\b([a-z]+)is(?:e|es|ed|ing|ation|ations)\b", re.I)
ISE_ALLOWED = {
    "advertise", "advise", "anise", "apprise", "arise", "bruise", "chaise",
    "chastise", "circumcise", "comprise", "compromise", "concise", "cruise",
    "demise", "despise", "devise", "disguise", "enterprise", "excise",
    "exercise", "expertise", "franchise", "enfranchise", "disenfranchise",
    "guise", "improvise", "incise", "liaise", "malaise", "merchandise",
    "mise", "noise", "paradise", "poise", "porpoise", "praise", "appraise",
    "precise", "imprecise", "premise", "promise", "raise", "upraise",
    "reprise", "revise", "rise", "sunrise", "moonrise", "uprise",
    "supervise", "surmise", "surprise", "televise", "tortoise", "treatise",
    "turquoise", "valise", "vise", "wise", "unwise", "otherwise", "likewise",
    "misadvise", "reexercise", "overexercise", "chemise", "cerise", "remise",
    "isis", "crise", "prise", "baptise", "pise",
}
# A word that is legal in American usage but matched by the patterns above.
# "Analyses" and "paralyses" are also the plurals of nouns.
BRITISH_ALLOWED = {"analyses", "paralyses"}

RULES_ERROR = {"em-dash", "emoji", "bold-label", "stock-phrase", "not-just",
               "opener", "british", "heading-case", "heading-colon"}
RULES_WARNING = {"hedge", "bullets", "heading-proper-noun"}


@dataclass
class Finding:
    path: Path
    line: int
    rule: str
    message: str
    excerpt: str

    @property
    def level(self) -> str:
        return "error" if self.rule in RULES_ERROR else "warning"


# ---------------------------------------------------------------------------
# Cleaning a line of Markdown down to the prose a reader sees.

INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
LINK_URL_RE = re.compile(r"\]\((?:[^()\s]|\([^()]*\))*(?:\s+\"[^\"]*\")?\)")
REF_DEF_RE = re.compile(r"^\s*\[[^\]]+\]:\s*\S+.*$")
AUTOLINK_RE = re.compile(r"<(?:https?|mailto):[^>]+>")
BARE_URL_RE = re.compile(r"https?://\S+")
HTML_TAG_RE = re.compile(r"</?[A-Za-z][^>]*>")
LIQUID_RE = re.compile(r"\{%.*?%\}|\{\{.*?\}\}")
ATTR_LIST_RE = re.compile(r"\{:[^}]*\}|\{#[^}]*\}")
OK_RE = re.compile(r"<!--\s*style-ok(?::\s*([\w\-, ]+))?\s*-->")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->")


def strip_markup(text: str) -> str:
    text = HTML_COMMENT_RE.sub(" ", text)
    text = INLINE_CODE_RE.sub(" CODE ", text)
    text = LIQUID_RE.sub(" ", text)
    text = LINK_URL_RE.sub("]", text)
    text = AUTOLINK_RE.sub(" ", text)
    text = BARE_URL_RE.sub(" ", text)
    text = HTML_TAG_RE.sub(" ", text)
    text = ATTR_LIST_RE.sub(" ", text)
    return text


def suppressed(raw: str) -> set[str] | None:
    """Rules silenced on this line: None for none, an empty set for all."""
    m = OK_RE.search(raw)
    if not m:
        return None
    if not m.group(1):
        return set()
    return {r.strip() for r in m.group(1).split(",") if r.strip()}


# ---------------------------------------------------------------------------
# The rules.

class Checker:
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def add(self, path, line, rule, message, excerpt, silenced):
        if silenced is not None and (not silenced or rule in silenced):
            return
        excerpt = " ".join(excerpt.split())
        if len(excerpt) > 90:
            excerpt = excerpt[:87] + "..."
        self.findings.append(Finding(path, line, rule, message, excerpt))

    def text(self, path, line, raw, text, silenced, paragraph_start=False,
             check_bold=True):
        """Rules for any prose: raw is the source line, text the cleaned one."""
        for m in EM_DASH_RE.finditer(text):
            self.add(path, line, "em-dash", "em dash; use a comma, colon, parentheses or two sentences",
                     around(text, m), silenced)
        for m in EMOJI_RE.finditer(text):
            self.add(path, line, "emoji", f"emoji or decorative symbol U+{ord(m.group()):04X}",
                     around(text, m), silenced)
        if check_bold:
            no_code = INLINE_CODE_RE.sub(" CODE ", raw)
            if BOLD_LABEL_RE.search(no_code):
                self.add(path, line, "bold-label", "bold used as a label", no_code.strip(), silenced)
        for rx in STOCK_RE:
            for m in rx.finditer(text):
                self.add(path, line, "stock-phrase", f'stock phrase "{m.group()}"',
                         around(text, m), silenced)
        for m in NOT_JUST_RE.finditer(text):
            self.add(path, line, "not-just", '"it\'s not just X, it\'s Y" construction',
                     around(text, m), silenced)
        if paragraph_start:
            body = re.sub(r"^\s*(?:>\s*)*", "", text).lstrip("*_ ")
            m = OPENER_RE.match(body)
            if m:
                self.add(path, line, "opener", "rhetorical question as an opener",
                         body, silenced)
        for m in CHEER_RE.finditer(text):
            self.add(path, line, "opener", f'cheering ("{m.group()}")', around(text, m), silenced)
        british_spans = []
        for m in BRITISH_RE.finditer(text):
            if m.group().lower() in BRITISH_ALLOWED:
                continue
            british_spans.append(m.span())
            self.add(path, line, "british", f'British spelling "{m.group()}"',
                     around(text, m), silenced)
        for m in ISE_RE.finditer(text):
            stem = m.group(1).lower()
            if stem + "ise" in ISE_ALLOWED or stem.endswith("w") or len(stem) < 2:
                continue
            if any(a <= m.start() < b for a, b in british_spans):
                continue  # already reported, as "practise" is
            self.add(path, line, "british", f'British spelling "{m.group()}" (-ize)',
                     around(text, m), silenced)
        for m in HEDGE_RE.finditer(text):
            self.add(path, line, "hedge", f'hedging word "{m.group()}"', around(text, m), silenced)

    def heading(self, path, line, raw, text, silenced):
        """Sentence case and no colon. text has its markup removed."""
        text = text.strip().strip('"').strip("'").strip()
        if not text:
            return
        shown = text
        for name in PROPER_PHRASES:
            text = text.replace(name, "name")
        if ":" in text.replace("CODE", ""):
            self.add(path, line, "heading-colon", "colon in a heading", shown, silenced)
        words = [w for w in re.split(r"\s+", text) if w]
        # Skip a leading section number such as "2.3" and the first word.
        while words and not re.search(r"[A-Za-z]", words[0]):
            words.pop(0)
        if len(words) < 2:
            return
        rest = []
        for prev, w in zip(words, words[1:]):
            # A word after "Unit 4." starts a sentence; so does one after a
            # colon, which is reported as an error of its own.
            if not prev.endswith((".", ":")):
                rest.append(w)
        caps, unknown = [], []
        for w in rest:
            core = w.strip(".,;:!?()[]\"'*_")
            if not core or core == "CODE" or not core[0].isalpha():
                continue
            if not core[0].isupper():
                continue
            if core in PROPER_NOUNS or core.rstrip("s") in PROPER_NOUNS:
                continue
            if len(core) == 1 or re.search(r"[^A-Za-z'\-]", core):
                continue  # a letter (Part C, Unit N), or notation such as O(n)
            if sum(c.isupper() for c in core) > 1 or any(c.isdigit() for c in core):
                continue  # acronyms and identifiers: XR, API, Vector2i
            caps.append(core)
            if core.lower() in FUNCTION_WORDS:
                unknown.append(core)
        lowers = [w for w in rest if w[:1].isalpha() and w[:1].islower()]
        if unknown or len(caps) >= 2 or (caps and not lowers):
            self.add(path, line, "heading-case", "title case; headings are in sentence case",
                     shown, silenced)
        elif caps:
            self.add(path, line, "heading-proper-noun",
                     f'"{caps[0]}" is capitalized; if it is a name, add it to PROPER_NOUNS',
                     shown, silenced)


def around(text: str, m: re.Match) -> str:
    start = max(0, m.start() - 35)
    end = min(len(text), m.end() + 35)
    return ("..." if start else "") + text[start:end].strip() + ("..." if end < len(text) else "")


# ---------------------------------------------------------------------------
# Files.

FENCE_RE = re.compile(r"^\s*(```|~~~)")
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
BULLET_RE = re.compile(r"^\s*[-*+]\s+")
TABLE_RULE_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
HR_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
ATTR_VALUE_RE = re.compile(r'\b(caption|alt|title)\s*=\s*"((?:[^"\\]|\\.)*)"', re.S)


def check_markdown(path: Path, ck: Checker) -> tuple[int, int]:
    """Check one Markdown page. Returns (paragraphs, bullet items)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    # Front matter: the title is a heading; objectives and descriptions are prose.
    if lines and lines[0].strip() == "---":
        j = 1
        while j < len(lines) and lines[j].strip() != "---":
            raw = lines[j]
            sil = suppressed(raw)
            m = re.match(r"^\s*(title|nav_title)\s*:\s*(.+)$", raw)
            if m:
                value = m.group(2).strip().strip('"').strip("'")
                clean = strip_markup(value)
                ck.heading(path, j + 1, raw, clean, sil)
                ck.text(path, j + 1, value, clean, sil, check_bold=False)
            elif re.match(r"^\s*(?:description|objectives_intro)\s*:\s*\S", raw) or \
                    re.match(r"^\s+-\s+\S", raw):
                if not raw.lstrip().startswith("#"):
                    value = raw.split(":", 1)[1] if re.match(r"^\s*\w+\s*:", raw) else raw.lstrip()[2:]
                    ck.text(path, j + 1, value, strip_markup(value), sil, check_bold=False)
            j += 1
        i = j + 1

    paragraphs = bullets = 0
    in_fence = None
    in_skip_block = None          # Liquid block whose content is not prose
    in_comment = False
    liquid_tag: list[tuple[int, str]] | None = None
    prev_blank = True
    in_prose_paragraph = False

    for n in range(i, len(lines)):
        raw = lines[n]
        lineno = n + 1
        sil = suppressed(raw)
        stripped = raw.strip()

        if in_fence:
            if stripped.startswith(in_fence):
                in_fence = None
            prev_blank = False
            continue
        if in_skip_block:
            if re.search(r"\{%-?\s*" + in_skip_block + r"\s*-?%\}", raw):
                in_skip_block = None
            continue
        if in_comment:
            if "-->" in raw:
                in_comment = False
                raw = raw.split("-->", 1)[1]
                stripped = raw.strip()
            else:
                continue
        if liquid_tag is not None:
            liquid_tag.append((lineno, raw))
            if "%}" in raw:
                check_liquid_tag(path, liquid_tag, ck)
                liquid_tag = None
            continue

        m = FENCE_RE.match(raw)
        if m:
            in_fence = m.group(1)
            in_prose_paragraph = False
            continue
        m = re.search(r"\{%-?\s*(highlight|raw|comment)\b", raw)
        if m:
            end = {"highlight": "endhighlight", "raw": "endraw", "comment": "endcomment"}[m.group(1)]
            if not re.search(r"\{%-?\s*" + end, raw):
                in_skip_block = end
            continue
        if "<!--" in raw and "-->" not in raw.split("<!--", 1)[1]:
            in_comment = True
            raw = raw.split("<!--", 1)[0]
            stripped = raw.strip()
        if "{%" in raw and "%}" not in raw.split("{%", 1)[1]:
            liquid_tag = [(lineno, raw)]
            continue
        if "{%" in raw and re.search(r"\{%-?\s*include\b", raw):
            check_liquid_tag(path, [(lineno, raw)], ck)

        if not stripped:
            prev_blank = True
            in_prose_paragraph = False
            continue
        if HR_RE.match(raw) or TABLE_RULE_RE.match(raw) or REF_DEF_RE.match(raw):
            prev_blank = False
            continue

        h = HEADING_RE.match(raw)
        if h:
            clean = strip_markup(h.group(2))
            ck.heading(path, lineno, raw, clean, sil)
            ck.text(path, lineno, raw, clean, sil, check_bold=False)
            prev_blank = False
            in_prose_paragraph = False
            continue

        clean = strip_markup(raw)
        is_list = bool(LIST_RE.match(raw))
        is_table = stripped.startswith("|")
        only_markup = not re.search(r"[A-Za-z]", clean.replace("CODE", ""))
        if is_list and BULLET_RE.match(raw):
            bullets += 1
        starts_paragraph = (prev_blank or is_list) and not only_markup
        if prev_blank and not is_list and not is_table and not only_markup                 and not stripped.startswith((">", "<")):
            if not in_prose_paragraph:
                paragraphs += 1
            in_prose_paragraph = True
        ck.text(path, lineno, raw, clean, sil, paragraph_start=starts_paragraph and not is_list)
        prev_blank = False
    return paragraphs, bullets


def check_liquid_tag(path: Path, tag: list[tuple[int, str]], ck: Checker) -> None:
    """Captions, alt text and titles given to an include are prose."""
    source = "\n".join(r for _, r in tag)
    if not re.search(r"\{%-?\s*include\b", source):
        return
    for m in ATTR_VALUE_RE.finditer(source):
        offset = source[:m.start()].count("\n")
        lineno, raw = tag[offset]
        value = m.group(2)
        ck.text(path, lineno, value, strip_markup(value), suppressed(raw), check_bold=False)


def check_html(path: Path, ck: Checker) -> None:
    """The visible text of an include or layout."""
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}",
                  lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
    text = re.sub(r"<(script|style)\b.*?</\1>", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
    for n, raw in enumerate(text.splitlines(), 1):
        clean = strip_markup(raw)
        if re.search(r"[A-Za-z]{3}", clean):
            ck.text(path, n, raw, clean, suppressed(raw), check_bold=False)


def check_yaml(path: Path, ck: Checker) -> None:
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if raw.lstrip().startswith("#"):
            continue
        m = re.match(r"^\s*(?:-\s+)?(\w+)\s*:\s*(.+)$", raw)
        if not m or m.group(1) in {"url", "number", "classes"}:
            continue
        value = m.group(2).strip().strip('"').strip("'")
        if value in {">", "|", ">-", "|-"}:
            continue
        clean = strip_markup(value)
        if m.group(1) in {"title", "nav_title"}:
            ck.heading(path, n, raw, clean, suppressed(raw))
        ck.text(path, n, value, clean, suppressed(raw), check_bold=False)


def collect(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_file():
            files.append(p)
            continue
        for root, dirs, names in os.walk(p):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            for name in sorted(names):
                f = Path(root) / name
                if f.suffix == ".md":
                    files.append(f)
                elif f.suffix == ".html" and Path(root).name in {"_includes", "_layouts"}:
                    files.append(f)
                elif f.suffix == ".yml" and Path(root).name == "_data" and name not in SKIP_DATA:
                    files.append(f)
    return files


def display(path: Path) -> str:
    try:
        return os.path.relpath(path)
    except ValueError:
        return str(path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("paths", nargs="*", type=Path, help="files or folders (default: the site)")
    ap.add_argument("--report", action="store_true", help="print counts per file and exit 0")
    ap.add_argument("--strict", action="store_true", help="warnings fail as well")
    args = ap.parse_args()
    # A Windows console cannot print every character; never crash on one.
    sys.stdout.reconfigure(errors="backslashreplace")

    ck = Checker()
    files = collect(args.paths or [SITE])
    page_stats: dict[Path, tuple[int, int]] = {}
    for f in files:
        if f.suffix == ".md":
            paragraphs, bullets = check_markdown(f, ck)
            page_stats[f] = (paragraphs, bullets)
            if bullets >= 6 and bullets > paragraphs:
                ck.add(f, 1, "bullets",
                       f"{bullets} list items and {paragraphs} paragraphs; explanations belong in paragraphs",
                       f.name, None)
        elif f.suffix == ".html":
            check_html(f, ck)
        elif f.suffix == ".yml":
            check_yaml(f, ck)

    errors = [x for x in ck.findings if x.level == "error"]
    warnings = [x for x in ck.findings if x.level == "warning"]

    if args.report:
        print_report(files, ck.findings, page_stats)
        return 0

    for x in sorted(ck.findings, key=lambda x: (str(x.path), x.line)):
        print(f"{display(x.path)}:{x.line}: {x.level} [{x.rule}] {x.message}: {x.excerpt}")
    print(f"style_check: {len(files)} files, {len(errors)} errors, {len(warnings)} warnings")
    failed = errors or (args.strict and warnings)
    return 1 if failed else 0


def print_report(files, findings, page_stats) -> None:
    rules = ["em-dash", "emoji", "bold-label", "stock-phrase", "not-just", "opener",
             "british", "heading-case", "heading-colon", "hedge", "bullets"]
    short = {"em-dash": "Em dash", "emoji": "Emoji", "bold-label": "Bold label",
             "stock-phrase": "Stock", "not-just": "Not just", "opener": "Opener",
             "british": "British", "heading-case": "Head case", "heading-colon": "Head colon",
             "hedge": "Hedge", "bullets": "Bullets"}
    by_file: dict[Path, Counter] = defaultdict(Counter)
    for x in findings:
        by_file[x.path][x.rule] += 1
    print("| File | Paragraphs | List items | " + " | ".join(short[r] for r in rules) + " |")
    print("|---|---:|---:|" + "---:|" * len(rules))
    totals = Counter()
    for f in files:
        c = by_file.get(f, Counter())
        totals.update(c)
        p, b = page_stats.get(f, ("", ""))
        print(f"| {display(f)} | {p} | {b} | " + " | ".join(str(c[r] or "") for r in rules) + " |")
    print("| Total | | | " + " | ".join(str(totals[r]) for r in rules) + " |")


if __name__ == "__main__":
    sys.exit(main())
