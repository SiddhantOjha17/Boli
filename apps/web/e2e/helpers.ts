import { expect, type Page } from "@playwright/test";

export const SKIP = "मेरे पास नहीं है";

/** The answer box, ready to receive what Wispr Flow (or a keyboard) types. */
export function answerBox(page: Page) {
  return page.getByTestId("answer");
}

/** Wait until Boli has finished with the last answer and the box is free again. */
export async function waitReady(page: Page) {
  await expect(answerBox(page)).toHaveAttribute("aria-busy", "false", { timeout: 90_000 });
}

/**
 * Dictate and send, the way Wispr Flow does: it types into whichever box has focus (here that is
 * checked, not clicked), and the person presses Enter.
 */
export async function dictate(page: Page, text: string) {
  await waitReady(page);
  await expect(answerBox(page)).toBeFocused();
  await page.keyboard.insertText(text);
  await page.keyboard.press("Enter");
}

export async function openLanguage(page: Page, language: string) {
  await page.goto("/?sound=0");
  await page.locator(`[data-language="${language}"]`).click();
  await expect(page.getByTestId("caption")).not.toBeEmpty();
  await waitReady(page);
}

/** Start the short PMSBY form from the list of known forms (no model call needed). */
export async function startPmsby(page: Page, language = "en") {
  await openLanguage(page, language);
  await page
    .getByTestId("library")
    .getByRole("button", { name: /Suraksha Bima/ })
    .click();
  await expect(page.getByTestId("current-field")).toBeVisible({ timeout: 90_000 });
  await waitReady(page);
}
