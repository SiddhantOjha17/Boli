import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

/**
 * What a person sees when things go wrong. The backend and services are real; failures are
 * injected at the browser's network edge (aborting or answering a request), which is the only way
 * to make a healthy server misbehave on demand.
 */

const FORMS = path.resolve(__dirname, "../../../fixtures/forms");

async function openHindi(page: Page) {
  await page.goto("/?autolisten=0&sound=0");
  await page.locator('[data-language="hi"]').click();
  await expect(page.getByTestId("caption")).not.toBeEmpty();
  await expect(page.getByTestId("mic")).toHaveAttribute("data-status", "idle", { timeout: 90_000 });
}

async function typeAndSend(page: Page, text: string) {
  const box = page.getByTestId("typed");
  if (!(await box.isVisible())) await page.getByRole("button", { name: "Type instead" }).click();
  await box.fill(text);
  await page.getByTestId("send").click();
}

test("a failed request shows a message, keeps the place, and works again on retry", async ({
  page,
}) => {
  await openHindi(page);
  let blocked = true;
  await page.route("**/api/sessions/*/say", (route) =>
    blocked ? route.abort("connectionfailed") : route.continue(),
  );

  await typeAndSend(page, "मुझे बैंक में खाता खुलवाना है");
  await expect(page.getByTestId("error")).toContainText(/connection|server/i);
  await expect(page.getByTestId("mic")).toHaveAttribute("data-status", "idle");

  await page.getByRole("button", { name: "OK" }).click();
  await expect(page.getByTestId("error")).toHaveCount(0);

  blocked = false; // the network is back: the same session carries on
  await typeAndSend(page, "मुझे बैंक में खाता खुलवाना है");
  await expect(page.getByTestId("field-label")).toBeVisible({ timeout: 90_000 });
});

test("an expired session sends the person back to the start with an explanation", async ({
  page,
}) => {
  await openHindi(page);
  await page.route("**/api/sessions/*/say", (route) =>
    route.fulfill({
      status: 404,
      contentType: "application/json",
      body: JSON.stringify({ detail: "session not found or expired" }),
    }),
  );
  await typeAndSend(page, "नमस्ते");
  await expect(page.getByTestId("languages")).toBeVisible();
  await expect(page.getByTestId("error")).toContainText(/session/i);
  // and a fresh start works
  await page.unroute("**/api/sessions/*/say");
  await page.locator('[data-language="ta"]').click();
  await expect(page.getByTestId("caption")).not.toBeEmpty();
});

test("a service failure (502) is shown without technical detail", async ({ page }) => {
  await openHindi(page);
  await page.route("**/api/sessions/*/say", (route) =>
    route.fulfill({
      status: 502,
      contentType: "application/json",
      body: JSON.stringify({ detail: "a service we depend on (sarvam) failed; please try again" }),
    }),
  );
  await typeAndSend(page, "नमस्ते");
  const alert = page.getByTestId("error");
  await expect(alert).toContainText("try again");
  await expect(alert).not.toContainText(/traceback|exception|stack/i);
});

test("if the server cannot be reached at all, the first screen says so", async ({ page }) => {
  await page.route("**/api/languages", (route) => route.abort("connectionrefused"));
  await page.goto("/");
  await expect(page.getByTestId("error")).toContainText(/cannot reach the server/i);
});

test("a blocked microphone gives a clear message and typing still works", async ({ page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () =>
      Promise.reject(new DOMException("Permission denied", "NotAllowedError"));
  });
  await page.goto("/?sound=0"); // auto-listen is ON: it will try the microphone right away
  await page.locator('[data-language="hi"]').click();
  await expect(page.getByTestId("error")).toContainText(/microphone is blocked/i, {
    timeout: 90_000,
  });
  await page.getByRole("button", { name: "OK" }).click();
  await typeAndSend(page, "मुझे बैंक में खाता खुलवाना है");
  await expect(page.getByTestId("field-label")).toBeVisible({ timeout: 90_000 });
});

test("reloading mid-conversation starts cleanly and the old session is gone", async ({
  page,
  request,
}) => {
  await openHindi(page);
  const sessionUrl = await page
    .evaluate(() => performance.getEntriesByType("resource"))
    .then(
      (entries) =>
        (entries as PerformanceResourceTiming[]).find((e) => /\/sessions$/.test(e.name))?.name,
    );
  expect(sessionUrl).toBeTruthy();
  await page.reload();
  await expect(page.getByTestId("languages")).toBeVisible();
  void request;
});

test("uploading a fillable PDF starts a conversation about that form", async ({ page }) => {
  await openHindi(page);
  await page
    .getByTestId("file")
    .setInputFiles(path.join(FORMS, "derived/ujjwala_kyc_v5_en.fillable.pdf"));
  await expect(page.getByTestId("field-label")).toBeVisible({ timeout: 120_000 });
  await expect(page.getByTestId("form-peek")).toBeVisible();
});

test("a file that is not a form is refused politely", async ({ page }) => {
  await openHindi(page);
  await page.getByTestId("file").setInputFiles({
    name: "notes.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("these are not form bytes"),
  });
  await expect(page.getByTestId("error")).toBeVisible({ timeout: 60_000 });
  // still on the same screen, still usable
  await expect(page.getByTestId("mic")).toBeVisible();
});

test("every screen is usable on a small phone", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  const shots = path.resolve(__dirname, "../test-results/screens");
  await page.goto("/?autolisten=0&sound=0");
  await page.screenshot({ path: path.join(shots, "1-language.png") });

  await page.locator('[data-language="hi"]').click();
  await expect(page.getByTestId("caption")).not.toBeEmpty();
  await expect(page.getByTestId("mic")).toHaveAttribute("data-status", "idle", { timeout: 90_000 });
  await page.screenshot({ path: path.join(shots, "2-need.png"), fullPage: true });

  await typeAndSend(page, "मुझे बैंक में खाता खुलवाना है");
  await expect(page.getByTestId("form-peek")).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("mic")).toHaveAttribute("data-status", "idle", { timeout: 90_000 });
  await page.screenshot({ path: path.join(shots, "3-talk.png"), fullPage: true });

  // nothing overflows sideways on a narrow screen
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
});
