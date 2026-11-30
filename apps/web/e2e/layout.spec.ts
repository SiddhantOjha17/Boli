import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { startPmsby } from "./helpers";

/** The form must be big and the field being asked must be in view, on a laptop and a phone. */

const SHOTS = path.resolve(__dirname, "../test-results/screens");

async function noSidewaysScroll(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
}

/** The highlighted box sits inside the visible part of the viewer (after it has scrolled there). */
async function currentFieldInView(page: Page) {
  const field = page.getByTestId("current-field");
  const scroller = page.getByTestId("viewer-scroll");
  await expect
    .poll(async () => {
      const f = await field.boundingBox();
      const s = await scroller.boundingBox();
      if (!f || !s) return false;
      return (
        f.y >= s.y - 1 &&
        f.y + f.height <= s.y + s.height + 1 &&
        f.x >= s.x - 1 &&
        f.x + f.width <= s.x + s.width + 1
      );
    })
    .toBe(true);
}

async function viewerShare(page: Page) {
  const viewer = await page.getByTestId("viewer").boundingBox();
  const width = page.viewportSize()!.width;
  return viewer!.width / width;
}

test.describe("laptop", () => {
  test.use({ viewport: { width: 1440, height: 900 }, isMobile: false, hasTouch: false });

  test("the form takes most of the screen and the current field is in view", async ({ page }) => {
    await page.goto("/?sound=0");
    await page.screenshot({ path: path.join(SHOTS, "laptop-1-home.png") });
    await startPmsby(page);
    expect(await viewerShare(page)).toBeGreaterThanOrEqual(0.55);
    await currentFieldInView(page);
    await noSidewaysScroll(page);
    await page.screenshot({ path: path.join(SHOTS, "laptop-2-workspace.png") });
  });

  test("zooming keeps the current field in view", async ({ page }) => {
    await startPmsby(page);
    await page.getByRole("button", { name: "Zoom in" }).click();
    await page.getByRole("button", { name: "Zoom in" }).click();
    await expect(page.getByText("150%")).toBeVisible();
    await currentFieldInView(page);
  });
});

test.describe("small laptop", () => {
  test.use({ viewport: { width: 1024, height: 768 }, isMobile: false, hasTouch: false });

  test("still two panes, form larger than the conversation", async ({ page }) => {
    await startPmsby(page);
    expect(await viewerShare(page)).toBeGreaterThanOrEqual(0.55);
    await currentFieldInView(page);
    await page.screenshot({ path: path.join(SHOTS, "small-laptop-workspace.png") });
  });
});

test.describe("phone", () => {
  test("the form spans the width, the field is in view, and the answer box stays on screen", async ({
    page,
  }) => {
    await startPmsby(page);
    expect(await viewerShare(page)).toBeGreaterThanOrEqual(0.9);
    await currentFieldInView(page);
    await noSidewaysScroll(page);
    const box = await page.getByTestId("answer").boundingBox();
    const height = page.viewportSize()!.height;
    expect(box!.y + box!.height).toBeLessThanOrEqual(height + 1);
    await page.screenshot({ path: path.join(SHOTS, "phone-workspace.png") });
  });

  test("the form opens full screen and closes again", async ({ page }) => {
    await startPmsby(page);
    const before = await page.getByTestId("viewer").boundingBox();
    await page.getByTestId("expand").click();
    const open = await page.getByTestId("viewer").boundingBox();
    expect(open!.height).toBeGreaterThan(before!.height * 1.8);
    await currentFieldInView(page);
    await page.getByTestId("expand").click();
    const after = await page.getByTestId("viewer").boundingBox();
    expect(Math.abs(after!.height - before!.height)).toBeLessThan(2);
  });
});

test.describe("narrow phone", () => {
  test.use({ viewport: { width: 360, height: 640 } });

  test("every screen fits without sideways scrolling", async ({ page }) => {
    await page.goto("/?sound=0");
    await noSidewaysScroll(page);
    await page.screenshot({ path: path.join(SHOTS, "narrow-1-home.png"), fullPage: true });

    await page.locator('[data-language="en"]').click();
    await expect(page.getByTestId("library")).toBeVisible({ timeout: 90_000 });
    await noSidewaysScroll(page);
    await page.screenshot({ path: path.join(SHOTS, "narrow-2-need.png"), fullPage: true });

    await page
      .getByTestId("library")
      .getByRole("button", { name: /Suraksha Bima/ })
      .click();
    await expect(page.getByTestId("current-field")).toBeVisible({ timeout: 90_000 });
    await noSidewaysScroll(page);
    await page.screenshot({ path: path.join(SHOTS, "narrow-3-workspace.png") });
  });
});
