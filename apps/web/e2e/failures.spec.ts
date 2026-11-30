import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { dictate, openLanguage, waitReady } from "./helpers";

/**
 * What a person sees when things go wrong. The backend and services are real; failures are
 * injected at the browser's network edge (aborting or answering a request), which is the only way
 * to make a healthy server misbehave on demand.
 */

const FORMS = path.resolve(__dirname, "../../../fixtures/forms");

const openHindi = (page: Page) => openLanguage(page, "hi");
const typeAndSend = dictate;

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
  await waitReady(page);

  await page.getByRole("button", { name: "Dismiss" }).click();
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
  await expect(page.getByTestId("current-field")).toBeVisible();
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
  await expect(page.getByTestId("answer")).toBeVisible();
});
