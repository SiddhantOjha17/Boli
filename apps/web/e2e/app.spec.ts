import { expect, test } from "@playwright/test";
import { SKIP, answerBox, dictate, openLanguage, startPmsby, waitReady } from "./helpers";

test("the home screen shows every language in its own script", async ({ page }) => {
  await page.goto("/?sound=0");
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
  expect(body.name).toBe("Boli");
  expect(body.display).toBe("standalone");
  for (const icon of body.icons as { src: string }[]) {
    expect((await request.get(icon.src)).ok()).toBe(true);
  }
});

test("typed conversation: Hindi, Jan Dhan form, read-back, correction, finished PDF", async ({
  page,
}) => {
  await openLanguage(page, "hi");

  // tell it what we need, as Wispr would type it
  await dictate(page, "मुझे बैंक में खाता खुलवाना है");

  // a form was chosen: the first field is shown, with progress and the form itself
  await expect(page.getByTestId("field-label")).toBeVisible({ timeout: 90_000 });
  await expect(page.getByRole("progressbar")).toBeVisible();
  const firstPage = page.getByRole("img", { name: /Page 1 of the form/ });
  await expect
    .poll(() =>
      firstPage.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 600),
    )
    .toBe(true);

  // answer one field for real, confirm it, then skip the rest
  // (the form's own serial number is skipped; the first real question is the branch name)
  await dictate(page, "शिवाजी नगर शाखा");
  await expect(page.getByTestId("caption")).toContainText("शिवाजी नगर");
  await dictate(page, "हाँ");

  for (let turn = 0; turn < 60; turn++) {
    await waitReady(page);
    if (await page.getByTestId("readback").isVisible()) break;
    await dictate(page, SKIP);
  }

  // read-back: the answer is listed, and can be changed
  await expect(page.getByTestId("readback")).toContainText("शिवाजी नगर");
  await expect(page.locator('[data-testid^="change-"]').first()).toBeVisible();

  // finish (it warns once about blank required boxes, then lets us go)
  await dictate(page, "हाँ, सब सही है");
  await waitReady(page);
  if (!(await page.getByTestId("open-pdf").isVisible())) {
    await dictate(page, "नहीं, ऐसे ही ठीक है");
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

  // the finished form is shown on the page, large
  const result = page.getByTestId("result-pages").getByRole("img").first();
  await expect
    .poll(() => result.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 600))
    .toBe(true);
});

test("a form that is not in Boli's list is found online, then filled", async ({ page }) => {
  await openLanguage(page, "en");
  await dictate(page, "I want to join the Atal Pension Yojana, I need the registration form");
  // while it searches, the person is told what is happening
  await expect(page.getByTestId("looking")).toBeVisible();
  await expect(page.getByTestId("current-field")).toBeVisible({ timeout: 180_000 });
  await expect(page.getByTestId("form-title")).not.toBeEmpty();
  const firstPage = page.getByRole("img", { name: /Page 1 of the form/ });
  await expect
    .poll(() =>
      firstPage.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 600),
    )
    .toBe(true);
});

test.describe("the answer box", () => {
  test("Enter sends, Shift+Enter starts a new line, and an empty box sends nothing", async ({
    page,
  }) => {
    await startPmsby(page);
    const box = answerBox(page);
    const before = (await page.getByTestId("caption").textContent()) ?? "";

    // nothing typed: Enter and the Send button do nothing
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("send")).toBeDisabled();
    await page.keyboard.insertText("   ");
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("caption")).toHaveText(before);

    // Shift+Enter keeps writing on a new line and sends nothing
    await box.fill("");
    await page.keyboard.insertText("first");
    await page.keyboard.press("Shift+Enter");
    await page.keyboard.insertText("second");
    await expect(box).toHaveValue("first\nsecond");
    await expect(page.getByTestId("caption")).toHaveText(before);

    // Enter sends and empties the box
    await box.fill("");
    await page.keyboard.insertText("abc");
    await page.keyboard.press("Enter");
    await expect(box).toHaveValue("");
    await expect(page.getByTestId("caption")).not.toHaveText(before);
  });

  test("the box takes focus again after every reply, ready for dictation", async ({ page }) => {
    await startPmsby(page);
    await expect(answerBox(page)).toBeFocused();
    await expect(page.getByTestId("dictation-state")).toHaveText(/ready for dictation/i);

    // click somewhere else, then answer: the next reply brings focus back
    await page.getByTestId("viewer").click({ position: { x: 5, y: 5 } });
    await answerBox(page).click();
    await page.keyboard.insertText("abc");
    await page.keyboard.press("Enter");
    await waitReady(page);
    await expect(answerBox(page)).toBeFocused();
  });

  test("the Send button sends too", async ({ page }) => {
    await startPmsby(page);
    const before = (await page.getByTestId("caption").textContent()) ?? "";
    await page.keyboard.insertText("abc");
    await page.getByTestId("send").click();
    await expect(page.getByTestId("caption")).not.toHaveText(before);
  });
});
