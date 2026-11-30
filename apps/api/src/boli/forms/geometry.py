# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportArgumentType=false, reportReturnType=false
# pyright: reportCallIssue=false
# OpenCV's type stubs are incomplete for numpy arrays.
"""Finding the boxes on a page: table cells and underlines, from the pixels.

A vision model can say *which* field is which, but its own coordinates are imprecise (boxes
drift by tens of pixels). So we detect the page's real geometry here, number every candidate
region, and let the model pick region numbers instead of drawing boxes.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from numpy.typing import NDArray

MIN_CELL_W = 10
MIN_CELL_H = 8
MAX_CELL_AREA_FRACTION = 0.5  # a "cell" covering half the page is the page background


@dataclass(frozen=True)
class Region:
    id: int
    x0: int
    y0: int
    x1: int
    y1: int
    kind: str  # "cell" (enclosed by lines), "line" (an underline to write above), or "comb"
    boxes: int = 1  # for "comb": how many single-character boxes the row is made of

    @property
    def width(self) -> int:
        return self.x1 - self.x0

    @property
    def height(self) -> int:
        return self.y1 - self.y0


def _decode(png: bytes) -> NDArray[np.uint8]:
    image = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError("not a decodable image")
    return image  # pyright: ignore[reportReturnType]


def _line_mask(binary: NDArray[np.uint8], horizontal: bool, min_len: int) -> NDArray[np.uint8]:
    size = (min_len, 1) if horizontal else (1, min_len)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, size)
    opened = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
    return opened  # pyright: ignore[reportReturnType]


def detect_regions(png: bytes) -> list[Region]:
    """Candidate answer regions on a rendered page, in pixel coordinates, top-to-bottom."""
    gray = _decode(png)
    height, width = gray.shape
    # Dark pixels (ink and rules) become 255.
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    min_line = max(18, int(width * 0.02))
    # Boxes for single characters are short (about 20 px tall), so vertical rules are accepted at
    # a shorter length than horizontal ones.
    horizontal = _line_mask(binary, True, min_line)
    vertical = _line_mask(binary, False, max(12, min_line // 2))
    # Thicken so small gaps in scanned rules do not leak one cell into its neighbours.
    grid = cv2.dilate(cv2.bitwise_or(horizontal, vertical), np.ones((3, 3), np.uint8))

    regions: list[Region] = []

    # Enclosed cells: connected areas of the page that are NOT line.
    free = cv2.bitwise_not(grid)
    count, _labels, stats, _ = cv2.connectedComponentsWithStats(free, connectivity=4)
    for i in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[i])
        if w < MIN_CELL_W or h < MIN_CELL_H:
            continue
        if w * h > MAX_CELL_AREA_FRACTION * width * height:
            continue
        if area < 0.5 * w * h:  # ragged blob of text between rules, not a cell
            continue
        regions.append(Region(0, x, y, x + w, y + h, "cell"))

    # Underlines that do not belong to a cell grid: a long thin rule with free space above it.
    contours, _ = cv2.findContours(horizontal, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < min_line * 2 or h > 6:
            continue
        top = max(0, y - 22)
        above = binary[top:y, x : x + w]
        below = binary[y + h : min(height, y + h + 10), x : x + w]
        # A real blank has empty space above it. The top bar of Devanagari text (shirorekha) is
        # also a long rule, but ink hangs below it, so require a clear strip on both sides.
        if above.size and below.size and above.mean() < 12 and below.mean() < 20:
            regions.append(Region(0, x, top, x + w, y, "line"))

    regions = _merge_combs(regions)

    ordered = sorted(regions, key=lambda r: (round(r.y0 / 8), r.x0))
    return [
        Region(i, r.x0, r.y0, r.x1, r.y1, r.kind, r.boxes) for i, r in enumerate(ordered, start=1)
    ]


def _merge_combs(regions: list[Region]) -> list[Region]:
    """Collapse a row of equal small boxes (one character each) into one 'comb' region."""
    cells = [r for r in regions if r.kind == "cell"]
    others = [r for r in regions if r.kind != "cell"]
    used: set[int] = set()
    merged: list[Region] = []
    ordered = sorted(range(len(cells)), key=lambda i: (cells[i].y0, cells[i].x0))
    for i in ordered:
        if i in used:
            continue
        run = [i]
        current = cells[i]
        if current.width > 40 or current.height > 60:
            continue
        for j in ordered:
            if j in used or j in run:
                continue
            nxt = cells[j]
            last = cells[run[-1]]
            same_row = abs(nxt.y0 - last.y0) <= 3 and abs(nxt.y1 - last.y1) <= 3
            similar = 0.6 <= nxt.width / max(1, last.width) <= 1.6
            adjacent = 0 <= nxt.x0 - last.x1 <= 6
            if same_row and similar and adjacent:
                run.append(j)
        if len(run) >= 4:
            used.update(run)
            first, last = cells[run[0]], cells[run[-1]]
            merged.append(
                Region(
                    0,
                    first.x0,
                    min(cells[k].y0 for k in run),
                    last.x1,
                    max(cells[k].y1 for k in run),
                    "comb",
                    boxes=len(run),
                )
            )
    kept = [cells[i] for i in range(len(cells)) if i not in used]
    return kept + merged + others


def draw_marks(png: bytes, regions: list[Region]) -> bytes:
    """The page with every region outlined and numbered, for the model to refer to."""
    image = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    palette = [(200, 60, 20), (20, 120, 200), (30, 150, 60), (170, 40, 170)]
    for r in regions:
        color = palette[r.id % len(palette)]
        cv2.rectangle(image, (r.x0, r.y0), (r.x1, r.y1), color, 1)
        tag = str(r.id)
        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.34, 1)
        cv2.rectangle(image, (r.x0, r.y0), (r.x0 + tw + 3, r.y0 + th + 3), color, -1)
        cv2.putText(
            image,
            tag,
            (r.x0 + 1, r.y0 + th + 1),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.34,
            (255, 255, 255),
            1,
        )
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("could not encode image")
    return encoded.tobytes()
