"""Check every image on the site against the credits register.

    python site/tools/check_images.py

Errors (the script exits with 1, so the publish script stops):

  - an image file under assets/figures/ has no entry in _data/credits.yml
  - a register entry names a file that does not exist, has an unknown key, or
    lacks a required field (title and author; and for an image from another
    source, also source, source_url, license and license_url)
  - a figure include names no file or a missing one, or has no alt text or
    no caption, or its caption does not end with a full stop
  - a figure on a chapter page or in a build guide has no number; a number is
    used twice in one chapter or one guide; a chapter figure's number does
    not start with its unit's number
  - a page uses Markdown image syntax or an <img> tag instead of the include
  - an <img> in the built site (site/_site/) has no alt attribute

Warnings:

  - a numbered figure is never referred to in the text ("Figure 2.3")
  - an image in the register is not used on any page
  - alt text that is empty, very long, starts with "Image of", or repeats
    the caption

Needs PyYAML (pip install pyyaml).
"""

from __future__ import annotations

import os
import re
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("check_images.py needs PyYAML: pip install pyyaml")

SITE = Path(__file__).resolve().parent.parent
FIGURES = SITE / "assets" / "figures"
REGISTER = SITE / "_data" / "credits.yml"
BUILT = SITE / "_site"
SKIP_DIRS = {"_site", "vendor", ".bundle", ".jekyll-cache", ".sass-cache", "tools", ".git"}
IMAGE_TYPES = {".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif"}

KEYS = {"kind", "title", "author", "source", "source_url", "license", "license_url", "changes"}
REQUIRED_ALL = {"title", "author"}
REQUIRED_OTHER = {"source", "source_url", "license", "license_url"}

INCLUDE_RE = re.compile(r"\{%-?\s*include\s+figure\.html\b(.*?)-?%\}", re.S)
ATTR_RE = re.compile(r'(\w+)\s*=\s*"((?:[^"\\]|\\.)*)"', re.S)
FENCE_RE = re.compile(r"^\s*(```|~~~).*?^\s*\1", re.S | re.M)
SKIP_BLOCK_RE = re.compile(
    r"\{%-?\s*(highlight|raw|comment)\b.*?\{%-?\s*end\1\s*-?%\}|<!--.*?-->", re.S)
MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
HTML_IMG_RE = re.compile(r"<img\b", re.I)
FIG_REF_RE = re.compile(r"\bFigures?\s+(\d+(?:\.\d+)?[a-z]?)(?:\s*(?:,|and|to)\s*(\d+(?:\.\d+)?))*")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, where: str, message: str) -> None:
        self.errors.append(f"{where}: error: {message}")

    def warn(self, where: str, message: str) -> None:
        self.warnings.append(f"{where}: warning: {message}")


def rel(path: Path) -> str:
    try:
        return os.path.relpath(path)
    except ValueError:
        return str(path)


def front_matter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    try:
        return yaml.safe_load(text[3:end]) or {}
    except yaml.YAMLError:
        return {}


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def blank_out(text: str, rx: re.Pattern) -> str:
    """Replace matches with spaces, keeping line numbers."""
    return rx.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), text)


def pages() -> list[Path]:
    found = []
    for root, dirs, names in os.walk(SITE):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        found += [Path(root) / n for n in sorted(names) if n.endswith(".md")]
    return found


def check_register(rep: Report) -> dict:
    register = yaml.safe_load(REGISTER.read_text(encoding="utf-8")) or {}
    if not isinstance(register, dict):
        rep.error(rel(REGISTER), "the register must be a mapping from file path to entry")
        return {}
    for key, entry in register.items():
        where = f"{rel(REGISTER)} [{key}]"
        if not (FIGURES / key).is_file():
            rep.error(where, "no such file under assets/figures/")
        if not isinstance(entry, dict):
            rep.error(where, "the entry must be a mapping")
            continue
        for k in sorted(set(entry) - KEYS):
            rep.error(where, f'unknown key "{k}"')
        needed = set(REQUIRED_ALL)
        if entry.get("author") != "course":
            needed |= REQUIRED_OTHER
        for k in sorted(needed):
            if not str(entry.get(k) or "").strip():
                rep.error(where, f'missing "{k}"')
    files = sorted(p.relative_to(FIGURES).as_posix() for p in FIGURES.rglob("*")
                   if p.is_file() and p.suffix.lower() in IMAGE_TYPES)
    for f in files:
        if f not in register:
            rep.error(rel(FIGURES / f), "image has no entry in the credits register")
    return register


def caption_ends_properly(caption: str) -> bool:
    end = caption.strip().rstrip("*_`)\"'")
    return end.endswith((".", "?", "!"))


def check_pages(rep: Report, register: dict) -> None:
    used: set[str] = set()
    # Figure numbers per chapter (unit) and per build guide (page).
    numbers: dict[tuple, list[tuple[str, str]]] = defaultdict(list)
    # Numbered chapter figures, and the text of each unit's chapter, for references.
    chapter_figures: dict[str, list[tuple[str, str]]] = defaultdict(list)
    chapter_text: dict[str, str] = defaultdict(str)

    for page in pages():
        text = page.read_text(encoding="utf-8")
        meta = front_matter(text)
        kind = meta.get("kind")
        unit = str(meta.get("unit", "")) if meta.get("unit") is not None else ""
        body = blank_out(blank_out(text, FENCE_RE), SKIP_BLOCK_RE)

        for m in MD_IMAGE_RE.finditer(body):
            rep.error(f"{rel(page)}:{line_of(body, m.start())}",
                      "Markdown image syntax; use the figure include")
        for m in HTML_IMG_RE.finditer(body):
            if not inside_include(body, m.start()):
                rep.error(f"{rel(page)}:{line_of(body, m.start())}",
                          "<img> tag in a page; use the figure include")

        prose = INCLUDE_RE.sub(" ", body)
        if kind == "chapter":
            chapter_text[unit] += prose

        for m in INCLUDE_RE.finditer(body):
            where = f"{rel(page)}:{line_of(body, m.start())}"
            attrs = dict(ATTR_RE.findall(m.group(1)))
            file = attrs.get("file", "").strip()
            if not file:
                rep.error(where, "figure include without file=")
            else:
                used.add(file)
                if not (FIGURES / file).is_file():
                    rep.error(where, f"{file} does not exist under assets/figures/")
                if file not in register:
                    rep.error(where, f"{file} has no entry in the credits register")
            if "alt" not in attrs:
                rep.error(where, "figure include without alt=")
            else:
                alt = attrs["alt"].strip()
                if not alt:
                    rep.warn(where, 'alt="" marks the image as decoration; describe it unless it is')
                elif len(alt) > 300:
                    rep.warn(where, f"alt text is {len(alt)} characters; move the detail into the text")
                if re.match(r"(?i)(an? )?(image|picture|photo|diagram|figure) (of|showing)\b", alt):
                    rep.warn(where, f'alt text starts "{alt.split()[0]} {alt.split()[1]}"; say what it shows')
                if alt and alt == attrs.get("caption", "").strip():
                    rep.warn(where, "alt text repeats the caption")
            caption = attrs.get("caption", "").strip()
            if not caption:
                rep.error(where, "figure include without a caption")
            elif not caption_ends_properly(caption):
                rep.error(where, "caption does not end with a full stop")
            number = attrs.get("number", "").strip()
            if kind in {"chapter", "guide"} and not number:
                rep.error(where, f"figure on a {kind} page without number=")
            if number:
                group = ("chapter", unit) if kind == "chapter" else ("page", str(page))
                numbers[group].append((number, where))
                if kind == "chapter":
                    if unit and not re.match(rf"^{re.escape(unit)}\.\d+[a-z]?$", number):
                        rep.error(where, f"Figure {number} on a Chapter {unit} page; chapter figures are numbered {unit}.1, {unit}.2, ...")
                    chapter_figures[unit].append((number, where))
                elif kind == "guide" and not re.match(r"^\d+$", number):
                    rep.error(where, f"build guide figures are numbered 1, 2, 3, ...; got {number}")
                if kind != "chapter":
                    if not referred(prose, number):
                        rep.warn(where, f"Figure {number} is not referred to in the text")

    for group, entries in numbers.items():
        seen: dict[str, str] = {}
        for number, where in entries:
            if number in seen:
                rep.error(where, f"Figure {number} is already used at {seen[number]}")
            else:
                seen[number] = where
    for unit, figures in chapter_figures.items():
        for number, where in figures:
            if not referred(chapter_text[unit], number):
                rep.warn(where, f"Figure {number} is not referred to in the chapter's text")
    for key in register:
        if key not in used:
            rep.warn(f"{rel(REGISTER)} [{key}]", "in the register but not used on any page")


def referred(text: str, number: str) -> bool:
    for m in FIG_REF_RE.finditer(text):
        nums = re.findall(r"\d+(?:\.\d+)?[a-z]?", m.group())
        if number in nums:
            return True
        # "Figures 2.3 to 2.6" refers to every figure in the range.
        if " to " in m.group() and len(nums) == 2:
            lo, hi = (tuple(int(x) for x in re.findall(r"\d+", n)) for n in nums)
            here = tuple(int(x) for x in re.findall(r"\d+", number))
            if len(lo) == len(here) == len(hi) and lo <= here <= hi:
                return True
    return False


def inside_include(text: str, index: int) -> bool:
    for m in INCLUDE_RE.finditer(text):
        if m.start() <= index < m.end():
            return True
    return False


class ImgParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.missing: list[tuple[int, str]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            a = dict(attrs)
            if "alt" not in a:
                self.missing.append((self.getpos()[0], a.get("src", "?")))

    handle_startendtag = handle_starttag


def check_built(rep: Report) -> None:
    if not BUILT.is_dir():
        rep.warn(rel(BUILT), "no built site; build it to check the alt text of every <img>")
        return
    for page in sorted(BUILT.rglob("*.html")):
        parser = ImgParser()
        parser.feed(page.read_text(encoding="utf-8", errors="replace"))
        for line, src in parser.missing:
            rep.error(f"{rel(page)}:{line}", f"<img> without alt: {src}")


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    rep = Report()
    register = check_register(rep)
    check_pages(rep, register)
    check_built(rep)
    for line in rep.errors + rep.warnings:
        print(line)
    print(f"check_images: {len(register)} register entries, "
          f"{len(rep.errors)} errors, {len(rep.warnings)} warnings")
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
