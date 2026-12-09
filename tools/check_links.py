"""Check the links in the built site.

    python site/tools/check_links.py              links inside the site
    python site/tools/check_links.py --external   ...and links to other sites

Reads the built pages in site/_site/ (build the site first) and fails if a
link, image, stylesheet or script inside the site points to a page or file
that does not exist, or to an anchor (#name) that is not on the target page.

With --external it also requests every link to another site, once each, and
fails on those that return an error or do not answer. This needs a network
connection and takes a minute or two, so the publish script does not run
it; run it by hand before each unit is published.

Uses the standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

SITE = Path(__file__).resolve().parent.parent
BUILT = SITE / "_site"
LINK_ATTRS = {"a": "href", "img": "src", "link": "href", "script": "src", "source": "src"}
# Anchors the theme's scripts handle without an element of that id.
SCRIPT_ANCHORS = {"", "top"}
USER_AGENT = "Mozilla/5.0 (compatible; course-site-link-check/1.0)"


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[tuple[int, str, str]] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for key in ("id", "name") if tag == "a" else ("id",):
            if a.get(key):
                self.ids.add(a[key])
        attr = LINK_ATTRS.get(tag)
        if attr and a.get(attr):
            self.links.append((self.getpos()[0], tag, a[attr].strip()))

    handle_startendtag = handle_starttag


def config_value(key: str) -> str:
    """A top-level value from _config.yml, such as baseurl or url."""
    config = (SITE / "_config.yml").read_text(encoding="utf-8")
    m = re.search(rf'^{key}:\s*"?([^"\n]*)"?', config, re.M)
    return (m.group(1).strip() if m else "").rstrip("/")


def target_file(path: str) -> Path | None:
    """The built file a site path refers to, or None."""
    rel = unquote(path).lstrip("/")
    candidates = [BUILT / rel]
    if rel == "" or rel.endswith("/"):
        candidates = [BUILT / rel / "index.html"]
    else:
        candidates += [BUILT / (rel + ".html"), BUILT / rel / "index.html"]
    for c in candidates:
        if c.is_file():
            return c
    return None


def rel(path: Path) -> str:
    try:
        return os.path.relpath(path)
    except ValueError:
        return str(path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--external", action="store_true", help="also check links to other sites")
    args = ap.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")

    if not BUILT.is_dir():
        print("check_links: no built site in site/_site; run bundle exec jekyll build first")
        return 1

    base = config_value("baseurl")
    # Links to the site's own address (canonical links, for example) are
    # checked as internal links.
    own = config_value("url")
    parsed: dict[Path, PageParser] = {}
    for page in sorted(BUILT.rglob("*.html")):
        p = PageParser()
        p.feed(page.read_text(encoding="utf-8", errors="replace"))
        parsed[page] = p

    errors: list[str] = []
    external: dict[str, list[str]] = defaultdict(list)
    checked = 0
    for page, p in parsed.items():
        page_url = "/" + page.relative_to(BUILT).as_posix()
        for line, tag, link in p.links:
            where = f"{rel(page)}:{line}"
            if own and (link == own or link.startswith(own + "/")):
                link = link[len(own):] or "/"
            parts = urlsplit(link)
            if parts.scheme in {"http", "https"} or link.startswith("//"):
                external[urljoin("https:", link) if link.startswith("//") else link].append(where)
                continue
            if parts.scheme:          # mailto:, tel:, data:, javascript:
                continue
            checked += 1
            path = parts.path
            if path:
                absolute = urljoin(page_url, path)
                if base and absolute.startswith(base + "/"):
                    absolute = absolute[len(base):]
                elif base and absolute == base:
                    absolute = "/"
                elif base:
                    errors.append(f"{where}: {link} does not start with the baseurl {base}")
                    continue
                target = target_file(absolute)
                if target is None:
                    errors.append(f"{where}: {link} points to nothing in the built site")
                    continue
            else:
                target = page
            fragment = unquote(parts.fragment)
            if fragment not in SCRIPT_ANCHORS and target.suffix == ".html" and tag == "a":
                if fragment not in parsed[target].ids:
                    errors.append(f"{where}: {link}: no anchor #{fragment} on {rel(target)}")

    failures: list[str] = []
    if args.external:
        failures = check_external(external)

    for line in errors + failures:
        print(line)
    print(f"check_links: {len(parsed)} pages, {checked} internal links, "
          f"{len(external)} external addresses{' checked' if args.external else ' not checked'}, "
          f"{len(errors) + len(failures)} errors")
    return 1 if errors or failures else 0


def fetch(url: str) -> str | None:
    """None if the address answers; otherwise the reason it failed."""
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                if resp.status < 400:
                    return None
        except urllib.error.HTTPError as e:
            # Some servers refuse HEAD; try GET before reporting.
            if method == "HEAD" and e.code in {403, 404, 405, 429, 501}:
                continue
            return f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001 (any network failure is a result)
            if method == "HEAD":
                continue
            return type(e).__name__ + (f": {e.reason}" if hasattr(e, "reason") else "")
    return "no answer"


def check_external(external: dict[str, list[str]]) -> list[str]:
    urls = sorted(external)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(fetch, urls))
    out = []
    for url, reason in zip(urls, results):
        if reason:
            pages = ", ".join(sorted(set(w.split(":")[0] for w in external[url]))[:3])
            out.append(f"{url}: {reason} (linked from {pages})")
    return out


if __name__ == "__main__":
    sys.exit(main())
