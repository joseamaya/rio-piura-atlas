import { expect, test } from "@playwright/test";

test("el menú y el pie enlazan el simulador", async ({ page }) => {
  await page.goto("./");
  await expect(page.locator("nav.main a", { hasText: "Simulador" })).toHaveAttribute("href", /\/simulador\/$/);
  await expect(page.locator("#mobileMenu a", { hasText: "Simulador" })).toHaveAttribute("href", /\/simulador\/$/);
  await expect(page.locator("footer a", { hasText: "Simulador" })).toHaveAttribute("href", /\/simulador\/$/);
});
