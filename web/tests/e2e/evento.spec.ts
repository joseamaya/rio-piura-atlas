import { expect, test } from "@playwright/test";

test.describe("registro del evento 2026-11", () => {
  test("carga el registro, las fuentes y el aviso de no alerta", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(String(error)));

    await page.goto("evento/2026-11/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText(
      "Lluvias extremas en Piura y Tumbes",
    );
    await expect(page.locator(".note.warn", { hasText: "No es una alerta" })).toContainText(
      "No es una alerta ni una guía de evacuación",
    );
    await expect(page.locator("#que-falta")).toContainText(
      "No se rellena con geometría inventada",
    );
    await expect(page.locator("#rio")).toContainText("900");
    await expect(
      page.getByRole("link", { name: /Comunicado Oficial N.° 20-2026/ }).first(),
    ).toHaveAttribute("href", /enfen\.imarpe\.gob\.pe/);
    await expect(
      page.locator(".event-links").getByRole("link", { name: "Avisos meteorológicos" }),
    ).toHaveAttribute("href", /senamhi\.gob\.pe/);
    await expect(page.locator("#emergencia-continua")).toContainText(
      "se desbordó en Tambogrande el 26 de",
    );
    await expect(page.locator("#emergencia-continua")).toContainText(
      "El COER Piura advirtió de un riesgo alto de desborde",
    );
    await expect(page.locator("#emergencia-continua")).toContainText(
      "Sigue la alerta roja por lluvias",
    );
    await expect(page.locator("#emergencia-continua")).toContainText("La crecida va hacia el Bajo Piura");
    await expect(page.locator("#emergencia-continua")).toContainText(
      "Los puentes Sánchez Cerro y Cáceres estaban cerrados",
    );
    await expect(page.locator("#emergencia-continua")).toContainText(
      "El aviso del río Piura en la ciudad bajó de rojo a naranja",
    );
    await expect(page.locator("#emergencia-continua")).toContainText(
      "Tambogrande, el aviso seguía en rojo",
    );
    await expect(
      page.locator("#emergencia-continua").getByRole("link", { name: "avisos hidrológicos de SENAMHI" }),
    ).toHaveAttribute("href", /senamhi\.gob\.pe\/\?p=avisos-detalle-hidrologicos/);
    expect(errors).toEqual([]);
  });

  test("la portada enlaza al registro y el aviso no se solapa en móvil", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("./");
    const banner = page.locator(".event-banner");
    await expect(banner).toBeVisible();
    await expect(banner).toHaveAttribute("href", /evento\/2026-11/);

    await page.goto("evento/2026-11/");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);
    await expect(page.locator(".event-links")).toContainText("SENAMHI");
  });
});
