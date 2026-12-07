import { expect, test } from "@playwright/test";

test.describe("módulo ciudad", () => {
  test("carga el módulo documental con su figura y sus fuentes", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(String(error)));

    await page.goto("ciudad/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText(
      "Cuatro formas de inundarse",
    );
    await expect(page.locator(".note.warn").first()).toContainText(
      "no es un mapa de riesgo ni una guía de evacuación",
    );

    const figure = page.locator(".city-figure img");
    await figure.scrollIntoViewIfNeeded();
    await expect(figure).toBeVisible();
    await expect(figure).toHaveAttribute("alt", /no cubre el casco urbano/);
    await expect
      .poll(() => figure.evaluate((img: HTMLImageElement) => img.naturalWidth))
      .toBeGreaterThan(0);

    await expect(
      page.getByRole("link", { name: /INDECI \/ OEA \/ PNUD, 2009/ }).first(),
    ).toHaveAttribute("href", /fuentes#indeci-piura-castilla-2009/);
    await expect(
      page.getByRole("link", { name: /Copernicus EMSR199/ }).first(),
    ).toHaveAttribute("href", /fuentes#copernicus-ems-emsr199/);
    expect(errors).toEqual([]);
  });

  test("publica la lectura pluvial sin prometer un mapa de riesgo", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(String(error)));

    await page.goto("ciudad/");

    await expect(page.locator("#lluvia")).toContainText(
      "Por qué Piura se inunda aunque el río no se desborde",
    );
    await expect(page.locator("#lluvia")).toContainText("0,4 ‰");
    await expect(page.locator("#lluvia")).toContainText(
      "No se pueden delimitar depresiones urbanas",
    );
    await expect(page.locator("#lluvia .note").first()).toContainText(
      "Plan de 2022 vs. proyecto de 2026",
    );
    await expect(page.locator("#lluvia .note").first()).toContainText(
      "CUI 2667637",
    );
    await expect(page.locator("#lluvia .note").first()).toContainText(
      "52 sistemas",
    );
    await expect(page.locator("#eventos tbody tr")).toHaveCount(5);
    await expect(page.locator("#eventos")).toContainText("Pluvial + drenaje insuficiente");
    await expect(page.locator("#eventos")).toContainText("No confirmado");

    const limits = page.locator(".pluvial-figure svg");
    await limits.scrollIntoViewIfNeeded();
    await expect(limits).toBeVisible();
    await expect(limits).toHaveAttribute("aria-labelledby", /lim-title/);

    await expect(
      page.getByRole("link", { name: /ANA 2014/ }).first(),
    ).toHaveAttribute("href", /fuentes#ana-tratamiento-cauce-2014/);
    expect(errors).toEqual([]);
  });

  test("no desborda en móvil y mantiene las cuatro categorías separadas", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("ciudad/");

    await expect(page.locator("#cuatro-formas .city-card")).toHaveCount(4);
    await expect(page.locator("#cuencas-ciegas")).toContainText(
      "sin geometría pública",
    );
    await expect(page.locator("#lo-que-no-hay")).toContainText(
      "No se rellena con una geometría inventada",
    );

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);
  });
});
