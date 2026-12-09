"""The course figure library: diagrams drawn as SVG in the course style.

Every diagram on the site is drawn by a Python function that uses this
library, so that all of them share one look and a mistake can be fixed in
code. The conventions are those of the style guide, section 8.6:

    navy ink for lines and text; values in a monospaced face
    cream fill        a cell or node created in this step     state="new"
    pale blue fill    a cell or node being visited or compared state="visit"
    red, heavier      an arrow or value changed in this step   changed=True
    faded, dashed     something removed or no longer reachable state="gone"
    diagonal stroke   an empty reference (null)
    (a), (b), (c)     panel labels, top left, in annotation style

A unit's figures live in a script beside this one (unit2.py, for example).
Each figure is a function decorated with @figure, which names the file it
becomes under site/assets/figures/ and gives it a title:

    from dsa_figures import Figure, figure

    @figure("unit2/ll_add_first.svg", "Adding to the front of a linked list")
    def add_first(f: Figure) -> None:
        f.resize(560, 390)
        ...

make_figures.py imports every unit script and writes the files. The title
becomes the SVG's <title>; the alt text and caption are written on the page,
in the figure include.

Uses the standard library only (Pillow for mark_screenshot).
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence
from xml.sax.saxutils import escape

# ---------------------------------------------------------------------------
# Style. Text colors have a contrast ratio of at least 4.5:1 on every fill.

INK = "#1d2b45"         # lines and text; the site's heading navy
MUTED = "#5f6878"       # annotations and indices
CHANGED = "#b3401f"     # what changed in this step
PAPER = "#ffffff"
NEW_FILL = "#f6e7c1"    # created in this step
VISIT_FILL = "#dfe6f1"  # being visited or compared
WALL_FILL = "#3b4660"   # a wall cell in a map grid
RULE = "#c9ced8"        # grid lines in plots

SANS = "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
MONO = "'Cascadia Mono', 'SFMono-Regular', Menlo, Consolas, monospace"

VALUE_SIZE = 17         # values stored in a structure
LABEL_SIZE = 14         # variable names and labels
NOTE_SIZE = 13          # annotations
MAX_WIDTH = 680         # the width of the site's text column

LINE = 1.6              # ordinary stroke width
HEAVY = 2.6             # stroke width of a changed arrow

# Sizes of the structures.
CELL = 46               # an array cell
VAL_W, REF_W, BOX_H = 54, 26, 38   # a linked-list node: value box, next box
NODE_GAP = 46           # the gap between nodes in a chain
PITCH = VAL_W + REF_W + NODE_GAP
TREE_R = 21             # a tree node's radius
VERTEX_R = 19           # a graph vertex's radius

FILLS = {"plain": PAPER, "new": NEW_FILL, "visit": VISIT_FILL, "gone": PAPER}


def fill_for(state: str) -> str:
    if state not in FILLS:
        raise ValueError(f"unknown state {state!r}; use one of {sorted(FILLS)}")
    return FILLS[state]


def _num(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------
# The canvas.

class Figure:
    """An SVG canvas in the course style. Coordinates are pixels at the size
    the figure is shown; y grows downward."""

    def __init__(self, width: int = 560, height: int = 200, title: str = "") -> None:
        self.width, self.height, self.title = width, height, title
        self.parts: list[str] = []
        self._markers: set[str] = set()

    def resize(self, width: int, height: int) -> None:
        if width > MAX_WIDTH:
            raise ValueError(f"figure is {width} px wide; the text column is {MAX_WIDTH} px")
        self.width, self.height = width, height

    def raw(self, svg: str) -> None:
        self.parts.append(svg)

    # Text ----------------------------------------------------------------

    def text(self, x: float, y: float, s: str, size: int = LABEL_SIZE, anchor: str = "middle",
             mono: bool = False, color: str = INK, italic: bool = False, bold: bool = False) -> None:
        """Text with its baseline at y. anchor is start, middle or end."""
        style = ""
        if italic:
            style += ' font-style="italic"'
        if bold:
            style += ' font-weight="600"'
        self.raw(f'<text x="{_num(x)}" y="{_num(y)}" font-family="{MONO if mono else SANS}" '
                 f'font-size="{size}" text-anchor="{anchor}" fill="{color}"{style}>{escape(s)}</text>')

    def note(self, x: float, y: float, s: str, anchor: str = "start") -> None:
        """An annotation: gray italic."""
        self.text(x, y, s, size=NOTE_SIZE, anchor=anchor, color=MUTED, italic=True)

    def panel(self, x: float, y: float, letter: str, s: str = "") -> None:
        """A panel label such as "(b) After the second step", at the top left of a panel."""
        self.note(x, y, f"({letter}) {s}".rstrip())

    # Shapes ----------------------------------------------------------------

    def rect(self, x, y, w, h, fill=PAPER, stroke=INK, width=LINE, dashed=False, radius=0) -> None:
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        rx = f' rx="{radius}"' if radius else ""
        self.raw(f'<rect x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}"{rx} '
                 f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"{dash}/>')

    def circle(self, cx, cy, r, fill=PAPER, stroke=INK, width=LINE, dashed=False) -> None:
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.raw(f'<circle cx="{_num(cx)}" cy="{_num(cy)}" r="{_num(r)}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{width}"{dash}/>')

    def line(self, x1, y1, x2, y2, color=INK, width=LINE, dashed=False) -> None:
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.raw(f'<line x1="{_num(x1)}" y1="{_num(y1)}" x2="{_num(x2)}" y2="{_num(y2)}" '
                 f'stroke="{color}" stroke-width="{width}"{dash}/>')

    def arrow(self, x1, y1, x2, y2, changed=False, dashed=False, color=None,
              curve: tuple[float, float, float, float] | None = None) -> None:
        """An arrow from (x1, y1) to (x2, y2). A changed arrow is red and heavier.
        curve gives the two control points of a cubic Bézier curve."""
        color = color or (CHANGED if changed else INK)
        marker = self._marker(color)
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        if curve is None:
            d = f"M{_num(x1)},{_num(y1)} L{_num(x2)},{_num(y2)}"
        else:
            a, b, c, e = curve
            d = f"M{_num(x1)},{_num(y1)} C{_num(a)},{_num(b)} {_num(c)},{_num(e)} {_num(x2)},{_num(y2)}"
        self.raw(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{HEAVY if changed else LINE}"'
                 f'{dash} marker-end="url(#{marker})"/>')

    def _marker(self, color: str) -> str:
        name = "arrow-" + color.lstrip("#")
        self._markers.add(color)
        return name

    @contextmanager
    def faded(self):
        """Draw what is inside the block faded: removed, or no longer reachable."""
        self.raw('<g opacity="0.4">')
        try:
            yield
        finally:
            self.raw("</g>")

    def mark(self, x, y, w, h) -> None:
        """A red rectangle round the part of a figure the reader should look at."""
        self.rect(x, y, w, h, fill="none", stroke=CHANGED, width=HEAVY, radius=3)

    # Arrays and stacks -------------------------------------------------------

    def cell(self, x, y, value="", state="plain", changed=False, size=CELL, w=None) -> None:
        """One cell with its top-left corner at (x, y). changed draws the value in red."""
        w = w or size
        self.rect(x, y, w, size, fill=fill_for(state), dashed=(state == "gone"))
        if value != "":
            self.text(x + w / 2, y + size / 2 + VALUE_SIZE * 0.35, str(value), size=VALUE_SIZE,
                      mono=True, color=CHANGED if changed else INK, bold=changed)

    def array(self, x, y, values: Sequence, states: dict[int, str] | None = None,
              changed: Iterable[int] = (), indices: bool = True, vertical: bool = False,
              first_index: int = 0, size=CELL) -> list[tuple[float, float]]:
        """A row of cells (or a column, for a stack drawn upright). Returns the
        top-left corner of each cell. An empty string draws an empty cell."""
        states = states or {}
        changed = set(changed)
        corners = []
        for i, v in enumerate(values):
            cx, cy = (x, y + i * size) if vertical else (x + i * size, y)
            corners.append((cx, cy))
            self.cell(cx, cy, v, states.get(i, "plain"), i in changed, size)
            if indices:
                if vertical:
                    self.text(cx - 10, cy + size / 2 + 4, str(i + first_index), size=12,
                              anchor="end", mono=True, color=MUTED)
                else:
                    self.text(cx + size / 2, cy + size + 16, str(i + first_index), size=12,
                              mono=True, color=MUTED)
        return corners

    def index_pointer(self, cell_x, cell_y, name, below=False, changed=False, size=CELL) -> None:
        """A named index (front, top, i) pointing at a cell."""
        cx = cell_x + size / 2
        color = CHANGED if changed else INK
        if below:
            self.arrow(cx, cell_y + size + 46, cx, cell_y + size + 24, changed)
            self.text(cx, cell_y + size + 62, name, mono=True, color=color)
        else:
            self.arrow(cx, cell_y - 26, cx, cell_y - 4, changed)
            self.text(cx, cell_y - 32, name, mono=True, color=color)

    # Map grids ---------------------------------------------------------------

    def grid(self, x, y, rows: Sequence[str], size=32, key: dict[str, tuple[str, str]] | None = None,
             coordinates: bool = True) -> None:
        """A map stored in a grid. Each string is a row; each character a cell.
        key maps a character to (fill, text): by default # is a wall, . a
        floor and @ the player. Coordinates are drawn as column and row numbers."""
        key = key or {"#": (WALL_FILL, ""), ".": (PAPER, ""), "@": (VISIT_FILL, "@"),
                      "*": (NEW_FILL, "")}
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                fill, label = key.get(ch, (PAPER, ch))
                self.rect(x + c * size, y + r * size, size, size, fill=fill, width=1)
                if label:
                    self.text(x + c * size + size / 2, y + r * size + size / 2 + 5, label,
                              size=15, mono=True)
        if coordinates:
            for c in range(max(len(r) for r in rows)):
                self.text(x + c * size + size / 2, y - 7, str(c), size=11, mono=True, color=MUTED)
            for r in range(len(rows)):
                self.text(x - 7, y + r * size + size / 2 + 4, str(r), size=11, anchor="end",
                          mono=True, color=MUTED)

    # Linked lists ------------------------------------------------------------

    def node(self, x, y, value, null=False, state="plain") -> None:
        """A list node with its top-left corner at (x, y): a value box and a
        next box. null draws the next box empty, with a diagonal stroke."""
        fill = fill_for(state)
        dashed = state == "gone"
        self.rect(x, y, VAL_W, BOX_H, fill=fill, dashed=dashed)
        self.rect(x + VAL_W, y, REF_W, BOX_H, fill=fill, dashed=dashed)
        self.text(x + VAL_W / 2, y + BOX_H / 2 + 6, str(value), size=VALUE_SIZE, mono=True)
        if null:
            self.line(x + VAL_W + 4, y + BOX_H - 4, x + VAL_W + REF_W - 4, y + 4, color=MUTED)
        else:
            cx, cy = self.ref_point(x, y)
            self.raw(f'<circle cx="{_num(cx)}" cy="{_num(cy)}" r="3.5" fill="{INK}"/>')

    @staticmethod
    def ref_point(x, y) -> tuple[float, float]:
        """The middle of a node's next box."""
        return x + VAL_W + REF_W / 2, y + BOX_H / 2

    def link(self, x1, y1, x2, y2, changed=False, dashed=False, color=None) -> None:
        """The next reference of the node at (x1, y1), to the node at (x2, y2)."""
        sx, sy = self.ref_point(x1, y1)
        tx, ty = x2 - 2, y2 + BOX_H / 2
        if abs(y1 - y2) < 1 and x2 > x1:
            self.arrow(sx, sy, tx, ty, changed, dashed, color)
        else:
            self.arrow(sx, sy, tx, ty, changed, dashed, color, curve=(sx + 40, sy, tx - 40, ty))

    def chain(self, x, y, values: Sequence, null_end=True, states: dict[int, str] | None = None,
              changed_links: Iterable[int] = ()) -> list[float]:
        """Nodes side by side, each linked to the next. changed_links holds the
        indices of nodes whose next reference changed. Returns each node's x."""
        states = states or {}
        changed_links = set(changed_links)
        xs = [x + i * PITCH for i in range(len(values))]
        for i, v in enumerate(values):
            self.node(xs[i], y, v, null=(null_end and i == len(values) - 1),
                      state=states.get(i, "plain"))
        for i in range(len(values) - 1):
            self.link(xs[i], y, xs[i + 1], y, changed=i in changed_links)
        return xs

    def pointer(self, x, y, name, below=False, changed=False) -> None:
        """A named reference (head, current) pointing at the node at (x, y)."""
        cx = x + VAL_W / 2
        color = CHANGED if changed else INK
        if below:
            self.text(cx, y + BOX_H + 40, name, mono=True, color=color)
            self.arrow(cx, y + BOX_H + 26, cx, y + BOX_H + 4, changed)
        else:
            self.text(cx, y - 30, name, mono=True, color=color)
            self.arrow(cx, y - 24, cx, y - 4, changed)

    # Trees -------------------------------------------------------------------

    def tree_node(self, cx, cy, value, state="plain", changed=False) -> None:
        self.circle(cx, cy, TREE_R, fill=fill_for(state), dashed=(state == "gone"))
        self.text(cx, cy + 6, str(value), size=16, mono=True,
                  color=CHANGED if changed else INK, bold=changed)

    def tree_edge(self, x1, y1, x2, y2, changed=False, dashed=False) -> None:
        """An edge from a parent at (x1, y1) down to a child at (x2, y2), drawn
        between the circles' edges."""
        d = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        self.line(x1 + ux * TREE_R, y1 + uy * TREE_R, x2 - ux * TREE_R, y2 - uy * TREE_R,
                  color=CHANGED if changed else INK, width=HEAVY if changed else LINE, dashed=dashed)

    def tree(self, cx, top, root, level_gap=64, spread=None, states=None, changed=()) -> dict:
        """A binary tree given as nested tuples (value, left, right), with None
        for an empty child. The root is drawn at (cx, top + TREE_R). Children
        are spread by halving the horizontal gap at each level. states and
        changed are keyed by value. Returns {value: (x, y)}."""
        states = states or {}
        changed = set(changed)
        spread = spread or self.width / 4
        where: dict = {}

        def place(node, x, y, gap):
            if node is None:
                return
            value, left, right = (node + (None, None))[:3] if isinstance(node, tuple) else (node, None, None)
            where[value] = (x, y)
            for child, sx in ((left, x - gap), (right, x + gap)):
                if child is not None:
                    cv = child[0] if isinstance(child, tuple) else child
                    place(child, sx, y + level_gap, gap / 2)
                    self.tree_edge(x, y, sx, y + level_gap, changed=cv in changed)
            self.tree_node(x, y, value, states.get(value, "plain"), value in changed)

        place(root, cx, top + TREE_R, spread)
        return where

    # Graphs ------------------------------------------------------------------

    def vertex(self, cx, cy, label, state="plain") -> None:
        self.circle(cx, cy, VERTEX_R, fill=fill_for(state), dashed=(state == "gone"))
        self.text(cx, cy + 5, str(label), size=15)

    def edge(self, a: tuple[float, float], b: tuple[float, float], weight=None, directed=False,
             changed=False, dashed=False, bend: float = 0) -> None:
        """An edge between vertices centered at a and b, with an optional
        weight label at its middle. bend curves the edge sideways by that many
        pixels, for two edges between the same vertices."""
        (x1, y1), (x2, y2) = a, b
        d = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        sx, sy = x1 + ux * VERTEX_R, y1 + uy * VERTEX_R
        tx, ty = x2 - ux * (VERTEX_R + 2), y2 - uy * (VERTEX_R + 2)
        mx, my = (x1 + x2) / 2 - uy * bend, (y1 + y2) / 2 + ux * bend
        color = CHANGED if changed else INK
        if directed:
            curve = None if not bend else (mx, my, mx, my)
            self.arrow(sx, sy, tx, ty, changed, dashed, curve=curve)
        elif bend:
            self.raw(f'<path d="M{_num(sx)},{_num(sy)} Q{_num(mx)},{_num(my)} {_num(tx)},{_num(ty)}" '
                     f'fill="none" stroke="{color}" stroke-width="{HEAVY if changed else LINE}"/>')
        else:
            self.line(sx, sy, x2 - ux * VERTEX_R, y2 - uy * VERTEX_R, color,
                      HEAVY if changed else LINE, dashed)
        if weight is not None:
            lx, ly = ((x1 + x2) / 2 - uy * bend * 0.5, (y1 + y2) / 2 + ux * bend * 0.5)
            w = 8 + 8 * len(str(weight))
            self.rect(lx - w / 2, ly - 10, w, 20, fill=PAPER, stroke="none", width=0)
            self.text(lx, ly + 5, str(weight), size=13, mono=True, color=color)

    # Plots of cost -----------------------------------------------------------

    def axes(self, x, y, w, h, x_max: float, y_max: float, x_label="n", y_label="operations",
             x_ticks: Sequence[float] = (), y_ticks: Sequence[float] = ()) -> "Axes":
        """Axes for a plot of cost against input size, with the plot area's
        top-left corner at (x, y). Returns an Axes for drawing series."""
        ax = Axes(self, x, y, w, h, x_max, y_max)
        for t in y_ticks:
            ty = ax.py(t)
            self.line(x, ty, x + w, ty, color=RULE, width=1)
            self.text(x - 6, ty + 4, _num(t), size=11, anchor="end", mono=True, color=MUTED)
        for t in x_ticks:
            tx = ax.px(t)
            self.line(tx, y + h, tx, y + h + 4, color=INK, width=1)
            self.text(tx, y + h + 17, _num(t), size=11, mono=True, color=MUTED)
        self.line(x, y + h, x + w, y + h, width=1.2)
        self.line(x, y, x, y + h, width=1.2)
        self.text(x + w / 2, y + h + 36, x_label, size=13, mono=len(x_label) == 1, italic=len(x_label) == 1)
        self.raw(f'<text transform="translate({_num(x - 42)},{_num(y + h / 2)}) rotate(-90)" '
                 f'font-family="{SANS}" font-size="13" text-anchor="middle" fill="{INK}">'
                 f'{escape(y_label)}</text>')
        return ax

    # Output ------------------------------------------------------------------

    def svg(self) -> str:
        defs = "".join(
            f'<marker id="arrow-{c.lstrip("#")}" viewBox="0 0 10 10" refX="9" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for c in sorted(self._markers))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
                f'width="{self.width}" height="{self.height}" role="img">'
                f'<title>{escape(self.title)}</title>'
                f'<rect width="100%" height="100%" fill="{PAPER}"/>'
                + (f"<defs>{defs}</defs>" if defs else "")
                + "".join(self.parts) + "</svg>\n")

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.svg().encode("utf-8"))


@dataclass
class Axes:
    fig: Figure
    x: float
    y: float
    w: float
    h: float
    x_max: float
    y_max: float

    def px(self, v: float) -> float:
        return self.x + self.w * v / self.x_max

    def py(self, v: float) -> float:
        return self.y + self.h - self.h * v / self.y_max

    def series(self, f: Callable[[float], float], label: str = "", dashed=False, color=INK,
               steps: int = 80, label_at: float | None = None) -> None:
        """A curve y = f(x) from 0 to x_max, clipped at y_max, labeled at its end
        (or at x = label_at)."""
        pts = []
        for i in range(steps + 1):
            v = self.x_max * i / steps
            fy = f(v)
            if fy > self.y_max:
                v = _solve(f, self.y_max, pts[-1][0] if pts else 0, v)
                pts.append((v, self.y_max))
                break
            pts.append((v, fy))
        d = " ".join(f"{'M' if i == 0 else 'L'}{_num(self.px(a))},{_num(self.py(b))}"
                     for i, (a, b) in enumerate(pts))
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self.fig.raw(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"{dash}/>')
        if label:
            lx, ly = pts[-1] if label_at is None else (label_at, f(label_at))
            self.fig.text(self.px(lx) + 6, self.py(ly) + 4, label, size=13, anchor="start", color=color)

    def points(self, pts: Sequence[tuple[float, float]], color=INK) -> None:
        """Measured values, drawn as dots."""
        for a, b in pts:
            self.fig.circle(self.px(a), self.py(b), 3.2, fill=color, stroke="none", width=0)


def _solve(f, target, lo, hi):
    for _ in range(40):
        mid = (lo + hi) / 2
        if f(mid) > target:
            hi = mid
        else:
            lo = mid
    return lo


# ---------------------------------------------------------------------------
# Screenshots.

def mark_screenshot(source: Path, out: Path, boxes: Sequence[tuple[int, int, int, int]],
                    crop: tuple[int, int, int, int] | None = None, width: int | None = None) -> None:
    """Draw red rectangles (x, y, w, h) on a screenshot, in source pixels,
    then crop to (left, top, right, bottom) and scale to width. Saves a PNG."""
    from PIL import Image, ImageDraw  # Pillow; only needed for screenshots

    img = Image.open(source).convert("RGB")
    draw = ImageDraw.Draw(img)
    stroke = max(3, img.width // 400)
    for x, y, w, h in boxes:
        draw.rounded_rectangle((x, y, x + w, y + h), radius=4, outline=CHANGED, width=stroke)
    if crop:
        img = img.crop(crop)
    if width and img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, optimize=True)


# ---------------------------------------------------------------------------
# Registering figures.

REGISTRY: dict[str, tuple[str, Callable[[Figure], None]]] = {}


def figure(path: str, title: str):
    """Register a function that draws one figure. path is the file under
    site/assets/figures/, such as unit2/ll_add_first.svg."""
    def wrap(fn: Callable[[Figure], None]):
        if path in REGISTRY:
            raise ValueError(f"two figures write {path}")
        REGISTRY[path] = (title, fn)
        return fn
    return wrap


def render(path: str) -> Figure:
    title, fn = REGISTRY[path]
    f = Figure(title=title)
    fn(f)
    return f
