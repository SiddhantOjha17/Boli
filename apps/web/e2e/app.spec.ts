import { expect, test, type Page } from "@playwright/test";

const SKIP = "मेरे पास नहीं है";

async function typeAndSend(page: Page, text: string) {
  const box = page.getByTestId("typed");
  if (!(await box.isVisible())) await page.getByRole("button", { name: "Type instead" }).click();
  await box.fill(text);
  await page.getByTestId("send").click();
}

async function waitIdle(page: Page) {
  await expect(page.getByTestId("mic")).toHaveAttribute("data-status", "idle", { timeout: 90_000 });
}

test("the language screen shows every language in its own script", async ({ page }) => {
  await page.goto("/");
  const list = page.getByTestId("languages");
  await expect(list.getByRole("button")).toHaveCount(11);
  await expect(list).toContainText("हिन्दी");
  await expect(list).toContainText("தமிழ்");
  await expect(list).toContainText("বাংলা");
  await expect(list).not.toContainText("اردو");
});

test("the app is installable: manifest and icons are served", async ({ request }) => {
  const manifest = await request.get("/manifest.webmanifest");
  expect(manifest.ok()).toBe(true);
  const body = await manifest.json();
  expect(body.display).toBe("standalone");
  for (const icon of body.icons as { src: string }[]) {
    expect((await request.get(icon.src)).ok()).toBe(true);
  }
});

test("typed conversation: Hindi, Jan Dhan form, read-back, correction, finished PDF", async ({
  page,
}) => {
  await page.goto("/?autolisten=0&sound=0");
  await page.locator('[data-language="hi"]').click();

  // greeting, then tell it what we need
  await expect(page.getByTestId("caption")).not.toBeEmpty();
  await waitIdle(page);
  await typeAndSend(page, "मुझे बैंक में खाता खुलवाना है");

  // a form was chosen: the first field is shown and progress appears
  await expect(page.getByTestId("field-label")).toBeVisible();
  await expect(page.getByRole("progressbar")).toBeVisible();

  // the real form is shown, cropped to the field being asked, and the image actually loaded
  const peek = page.getByTestId("form-peek");
  await expect(peek).toBeVisible();
  await expect
    .poll(() => peek.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 100))
    .toBe(true);

  // answer one field for real, confirm it, then skip the rest
  await waitIdle(page);
  // (the form's own serial number is skipped; the first real question is the branch name)
  await typeAndSend(page, "शिवाजी नगर शाखा");
  await expect(page.getByTestId("caption")).toContainText("शिवाजी नगर");
  await waitIdle(page);
  await typeAndSend(page, "हाँ");

  for (let turn = 0; turn < 60; turn++) {
    await waitIdle(page);
    if (await page.getByTestId("readback").isVisible()) break;
    await typeAndSend(page, SKIP);
  }

  // read-back: the answer is listed
  await expect(page.getByTestId("readback")).toBeVisible();
  await expect(page.getByTestId("readback")).toContainText("शिवाजी नगर");

  // finish (it warns once about blank required boxes, then lets us go)
  await waitIdle(page);
  await typeAndSend(page, "हाँ, सब सही है");
  await waitIdle(page);
  if (!(await page.getByTestId("open-pdf").isVisible())) {
    await typeAndSend(page, "नहीं, ऐसे ही ठीक है");
  }

  const open = page.getByTestId("open-pdf");
  await expect(open).toBeVisible({ timeout: 90_000 });
  const href = await open.getAttribute("href");
  const pdf = await page.evaluate(async (url) => {
    const bytes = new Uint8Array(await (await fetch(url!)).arrayBuffer());
    return { head: String.fromCharCode(...bytes.slice(0, 5)), size: bytes.length };
  }, href);
  expect(pdf.head).toBe("%PDF-");
  expect(pdf.size).toBeGreaterThan(10_000);
});

test("the microphone path: speaking the need aloud picks the form", async ({ page }) => {
  await page.goto("/");
  await page.locator('[data-language="hi"]').click();

  // greeting plays; the app then listens by itself and hears the generated Hindi clip
  await expect(page.getByTestId("mic")).toHaveAttribute("data-status", "listening", {
    timeout: 60_000,
  });
  await expect(page.getByTestId("field-label")).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("caption")).not.toBeEmpty();
});

test("typing is blocked from nothing: an empty message does nothing", async ({ page }) => {
  await page.goto("/?autolisten=0&sound=0");
  await page.locator('[data-language="hi"]').click();
  await waitIdle(page);
  const before = await page.getByTestId("caption").innerText();
  await typeAndSend(page, "   ");
  await expect(page.getByTestId("caption")).toHaveText(before);
});
