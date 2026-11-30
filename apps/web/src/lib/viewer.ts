/** Layout maths for the form viewer, kept free of the DOM so it can be tested. */

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

export const ZOOM_STEPS = [1, 1.25, 1.5, 2, 3] as const;

/** The smallest box that holds every box given, or null if there are none. */
export function unionBox(boxes: Box[]): Box | null {
  if (boxes.length === 0) return null;
  const x0 = Math.min(...boxes.map((b) => b.x));
  const y0 = Math.min(...boxes.map((b) => b.y));
  const x1 = Math.max(...boxes.map((b) => b.x + b.w));
  const y1 = Math.max(...boxes.map((b) => b.y + b.h));
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}

/**
 * Scroll position that centres something of `size` starting at `start` in a viewport of
 * `viewport`, without scrolling past either end of the `content`.
 */
export function centreOffset(
  start: number,
  size: number,
  viewport: number,
  content: number,
): number {
  const wanted = start + size / 2 - viewport / 2;
  return Math.min(Math.max(0, wanted), Math.max(0, content - viewport));
}

/** The next zoom step in the given direction, staying within the available steps. */
export function stepZoom(current: number, direction: 1 | -1): number {
  const steps = ZOOM_STEPS as readonly number[];
  let index = steps.findIndex((z) => z >= current);
  if (index === -1) index = steps.length - 1;
  const next = Math.min(Math.max(index + direction, 0), steps.length - 1);
  return steps[next] ?? 1;
}

/**
 * Font size, as a percentage of the page width, for an answer written inside a box: about 62% of
 * the box height, kept within a range that stays legible and does not overflow tall boxes.
 */
export function answerFontSize(box: Box, pageWidth: number, pageHeight: number): number {
  const heightPercentOfWidth = box.h * (pageHeight / pageWidth) * 100;
  return Math.min(1.9, Math.max(0.7, heightPercentOfWidth * 0.62));
}
