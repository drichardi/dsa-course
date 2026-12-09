"""Sample figures that show every part of the course figure library.

    python site/tools/figures/samples.py OUTPUT_FOLDER

Draws one figure for each kind of diagram the course needs (arrays, stacks
and queues, linked lists, map grids, trees, graphs and cost plots) into the
given folder. They are the reference for the diagram style, and a quick way
to see the effect of a change to dsa_figures.py. They are not used on the
site.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsa_figures import BOX_H, CELL, CHANGED, MUTED, PITCH, Figure  # noqa: E402


def array_insert(f: Figure) -> None:
    f.resize(560, 270)
    f.panel(20, 20, "a", "Before: size 4, capacity 6")
    corners = f.array(40, 40, [3, 7, 9, 12, "", ""])
    f.index_pointer(*corners[4], "size", below=True)
    f.panel(20, 190, "b", "After insert(1, 5): three elements moved one cell right")
    f.array(40, 210, [3, 5, 7, 9, 12, ""], states={1: "new"}, changed={2, 3, 4}, indices=False)


def stack_and_queue(f: Figure) -> None:
    f.resize(520, 260)
    f.panel(20, 20, "a", "A stack, after push(8)")
    corners = f.array(80, 50, ["", 8, 5, 2], states={1: "new"}, vertical=True)
    x, y = corners[1]
    f.arrow(x + CELL + 50, y + CELL / 2, x + CELL + 6, y + CELL / 2, changed=True)
    f.text(x + CELL + 56, y + CELL / 2 + 5, "top", anchor="start", mono=True, color=CHANGED)
    f.panel(250, 20, "b", "A queue in a circular array")
    corners = f.array(250, 110, [6, "", "", 4, 1, 9])
    f.index_pointer(*corners[3], "front")
    f.index_pointer(*corners[1], "back", below=True)


def ll_add_first(f: Figure) -> None:
    f.resize(560, 390)
    f.panel(20, 18, "a", "Before: a list holding 8 and 15")
    xs = f.chain(190, 70, ["8", "15"])
    f.pointer(xs[0], 70, "_head")
    f.panel(20, 148, "b", "Make the node; point its next at the head")
    f.node(30, 200, "4", state="new")
    xs = f.chain(190, 200, ["8", "15"])
    f.link(30, 200, xs[0], 200, changed=True)
    f.pointer(xs[0], 200, "_head")
    f.panel(20, 278, "c", "Move _head to the new node")
    f.node(30, 330, "4", state="new")
    xs = f.chain(190, 330, ["8", "15"])
    f.link(30, 330, xs[0], 330)
    f.pointer(30, 330, "_head", changed=True)


def ll_insert_order(f: Figure) -> None:
    f.resize(600, 390)
    xs = [30, 30 + PITCH, 30 + 2 * PITCH]
    f.panel(20, 22, "a", "Correct: new.next = before.next, then before.next = new")
    f.node(xs[0], 76, "8")
    f.node(xs[2], 76, "15", null=True)
    f.node(xs[1], 136, "12", state="new")
    f.link(xs[0], 76, xs[1], 136, changed=True)
    f.link(xs[1], 136, xs[2], 76, changed=True)
    sx, sy = f.ref_point(xs[0], 76)
    f.arrow(sx, sy, xs[2] - 2, 76 + BOX_H / 2, dashed=True, color=MUTED)
    f.pointer(xs[0], 76, "before")
    f.note(xs[2] + 95, 100, "old reference, replaced")
    f.panel(20, 222, "b", "Wrong: before.next = new first, and 15 is lost")
    f.node(xs[0], 276, "8")
    f.node(xs[1], 336, "12", null=True, state="new")
    f.link(xs[0], 276, xs[1], 336, changed=True)
    with f.faded():
        f.node(xs[2], 276, "15", null=True, state="gone")
    f.pointer(xs[0], 276, "before")
    f.note(xs[2] - 4, 340, "no longer reachable")


def map_grid(f: Figure) -> None:
    f.resize(420, 262)
    f.grid(40, 30, [
        "##########",
        "#....#...#",
        "#.@..#...#",
        "#....*...#",
        "#....#...#",
        "##########",
    ])
    f.note(40, 250, "grid[2][2] holds the player; the cell at row 3, column 5 is a door")


def bst_insert(f: Figure) -> None:
    f.resize(520, 280)
    root = (40, (20, (10,), (30, None, (35,))), (60, (50,), (70,)))
    f.tree(260, 20, root, states={40: "visit", 20: "visit", 30: "visit", 35: "new"}, changed={35})
    f.note(20, 270, "insert(35): compare with 40, 20 and 30, then add a right child of 30")


def graph_path(f: Figure) -> None:
    f.resize(520, 260)
    pos = {"A": (60, 130), "B": (190, 50), "C": (190, 210), "D": (330, 50), "E": (330, 210), "F": (460, 130)}
    for a, b, w, on_path in [("A", "B", 4, False), ("A", "C", 2, True), ("B", "D", 5, False),
                             ("C", "B", 1, False), ("C", "E", 3, True), ("D", "F", 2, False),
                             ("E", "D", 1, False), ("E", "F", 6, True)]:
        f.edge(pos[a], pos[b], weight=w, changed=on_path)
    for v, (x, y) in pos.items():
        f.vertex(x, y, v, state="visit" if v in "ACEF" else "plain")


def cost_curves(f: Figure) -> None:
    f.resize(560, 330)
    ax = f.axes(80, 20, 380, 240, x_max=64, y_max=1000,
                x_ticks=[0, 16, 32, 48, 64], y_ticks=[0, 250, 500, 750, 1000],
                x_label="n", y_label="operations")
    ax.series(lambda n: n * n / 2, "n²/2")
    ax.series(lambda n: n * math.log2(n) if n > 1 else 0, "n log n", dashed=True, label_at=64)
    ax.series(lambda n: n, "n", label_at=64)
    ax.points([(8, 32), (16, 128), (32, 512), (40, 800)])


SAMPLES = {
    "array_insert": (array_insert, "Inserting into an array"),
    "stack_and_queue": (stack_and_queue, "A stack and a queue stored in arrays"),
    "ll_add_first": (ll_add_first, "Adding to the front of a linked list in three steps"),
    "ll_insert_order": (ll_insert_order, "The order of the two assignments when inserting into a linked list"),
    "map_grid": (map_grid, "A dungeon map stored in a grid"),
    "bst_insert": (bst_insert, "Inserting into a binary search tree"),
    "graph_path": (graph_path, "A shortest path in a weighted graph"),
    "cost_curves": (cost_curves, "Operation counts for three orders of growth"),
}


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, (draw, title) in SAMPLES.items():
        f = Figure(title=title)
        draw(f)
        f.save(out / f"{name}.svg")
    print(f"Wrote {len(SAMPLES)} sample figures to {out}")


if __name__ == "__main__":
    main()
