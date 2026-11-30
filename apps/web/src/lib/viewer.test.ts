import { describe, expect, it } from "vitest";
import { answerFontSize, centreOffset, stepZoom, unionBox } from "./viewer";

describe("unionBox", () => {
  it("is null with no boxes", () => {
    expect(unionBox([])).toBeNull();
  });

  it("covers every box", () => {
    const box = unionBox([
      { x: 0.1, y: 0.2, w: 0.2, h: 0.05 },
      { x: 0.15, y: 0.3, w: 0.4, h: 0.05 },
    ]);
    expect(box?.x).toBeCloseTo(0.1);
    expect(box?.y).toBeCloseTo(0.2);
    expect(box?.w).toBeCloseTo(0.45);
    expect(box?.h).toBeCloseTo(0.15);
  });
});

describe("centreOffset", () => {
  it("centres the thing in the viewport", () => {
    expect(centreOffset(1000, 40, 400, 3000)).toBe(820);
  });

  it("does not scroll above the start", () => {
    expect(centreOffset(50, 40, 400, 3000)).toBe(0);
  });

  it("does not scroll past the end", () => {
    expect(centreOffset(2900, 40, 400, 3000)).toBe(2600);
  });

  it("stays at zero when everything already fits", () => {
    expect(centreOffset(100, 40, 400, 300)).toBe(0);
  });
});

describe("stepZoom", () => {
  it("moves up and down the steps", () => {
    expect(stepZoom(1, 1)).toBe(1.25);
    expect(stepZoom(1.25, 1)).toBe(1.5);
    expect(stepZoom(2, -1)).toBe(1.5);
  });

  it("stops at both ends", () => {
    expect(stepZoom(1, -1)).toBe(1);
    expect(stepZoom(3, 1)).toBe(3);
  });

  it("snaps an in-between value to the next step", () => {
    expect(stepZoom(1.4, 1)).toBe(2);
  });
});

describe("answerFontSize", () => {
  it("scales with the box height", () => {
    const small = answerFontSize({ x: 0, y: 0, w: 0.3, h: 0.01 }, 595, 842);
    const big = answerFontSize({ x: 0, y: 0, w: 0.3, h: 0.02 }, 595, 842);
    expect(big).toBeGreaterThan(small);
  });

  it("stays within the legible range", () => {
    expect(answerFontSize({ x: 0, y: 0, w: 0.3, h: 0.5 }, 595, 842)).toBe(1.9);
    expect(answerFontSize({ x: 0, y: 0, w: 0.3, h: 0.0001 }, 595, 842)).toBe(0.7);
  });
});
