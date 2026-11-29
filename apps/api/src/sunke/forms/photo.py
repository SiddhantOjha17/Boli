# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportArgumentType=false, reportReturnType=false
# pyright: reportCallIssue=false
# OpenCV's type stubs are incomplete for numpy arrays.
"""Making a phone photo of a printed form look like a flat scan.

Two steps, each only applied when it clearly helps: (1) find the sheet of paper against its
background and straighten its perspective; (2) if the sheet fills the frame, correct a small tilt.
Anything uncertain returns the picture unchanged, because a wrong "fix" is worse than none.
"""

from __future__ import annotations

import cv2
import numpy as np
from numpy.typing import NDArray

MIN_PAPER_FRACTION = 0.25  # the sheet must cover at least a quarter of the frame
MAX_DESKEW_DEGREES = 15.0
MIN_DESKEW_DEGREES = 0.4


def _decode(data: bytes) -> NDArray[np.uint8]:
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("not a decodable image")
    return image


def _encode(image: NDArray[np.uint8]) -> bytes:
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("could not encode image")
    return encoded.tobytes()


def _order_corners(points: NDArray[np.float32]) -> NDArray[np.float32]:
    """Top-left, top-right, bottom-right, bottom-left."""
    s = points.sum(axis=1)
    d = np.diff(points, axis=1).ravel()
    return np.array(
        [points[np.argmin(s)], points[np.argmin(d)], points[np.argmax(s)], points[np.argmax(d)]],
        dtype=np.float32,
    )


def find_paper_corners(image: NDArray[np.uint8]) -> NDArray[np.float32] | None:
    """The four corners of the largest light quadrilateral (the sheet), or None."""
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (7, 7), 0)
    # The sheet is the big bright region: threshold on brightness, not edges, so printed text and
    # table rules inside it do not confuse the outline.
    _, bright = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    bright = cv2.morphologyEx(bright, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    contours, _ = cv2.findContours(bright, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    biggest = max(contours, key=cv2.contourArea)
    if cv2.contourArea(biggest) < MIN_PAPER_FRACTION * width * height:
        return None
    hull = cv2.convexHull(biggest)
    approx = cv2.approxPolyDP(hull, 0.02 * cv2.arcLength(hull, True), True)
    if len(approx) != 4:
        return None
    corners = _order_corners(approx.reshape(4, 2).astype(np.float32))
    # If the "sheet" is the whole frame (corners at the image edges), there was no background.
    margin = 0.01 * max(width, height)
    touching = sum(
        c[0] <= margin or c[1] <= margin or c[0] >= width - margin or c[1] >= height - margin
        for c in corners
    )
    return None if touching == 4 else corners


def warp_to_flat(image: NDArray[np.uint8], corners: NDArray[np.float32]) -> NDArray[np.uint8]:
    tl, tr, br, bl = corners
    out_w = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    out_h = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    target = np.array([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]], np.float32)
    matrix = cv2.getPerspectiveTransform(corners, target)
    return cv2.warpPerspective(image, matrix, (out_w, out_h), flags=cv2.INTER_CUBIC)


def estimate_tilt_degrees(image: NDArray[np.uint8]) -> float:
    """Tilt of the page content, from the dominant direction of long ink lines (table rules and
    text baselines). Positive = rotated clockwise."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)
    min_len = int(0.25 * image.shape[1])
    lines = cv2.HoughLinesP(edges, 1, np.pi / 720, 80, minLineLength=min_len, maxLineGap=10)
    if lines is None:
        return 0.0
    angles: list[float] = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        angle = float(np.degrees(np.arctan2(y2 - y1, x2 - x1)))
        if abs(angle) <= MAX_DESKEW_DEGREES:  # near-horizontal lines only
            angles.append(angle)
    return float(np.median(angles)) if len(angles) >= 3 else 0.0


def rotate(image: NDArray[np.uint8], degrees: float) -> NDArray[np.uint8]:
    height, width = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), degrees, 1.0)
    return cv2.warpAffine(
        image, matrix, (width, height), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)
    )


def flatten_photo(data: bytes) -> bytes:
    """Return a straightened PNG of the form in a photo, or the original picture re-encoded if
    nothing needed (or could safely be) fixed."""
    image = _decode(data)
    corners = find_paper_corners(image)
    if corners is not None:
        image = warp_to_flat(image, corners)
    tilt = estimate_tilt_degrees(image)
    if MIN_DESKEW_DEGREES <= abs(tilt) <= MAX_DESKEW_DEGREES:
        image = rotate(image, tilt)
    return _encode(image)
