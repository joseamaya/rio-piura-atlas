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

  test("antes de vencer, muestra los avisos y teléfonos sin mensaje de caducidad", async ({ page }) => {
    await page.clock.setFixedTime(new Date("2026-12-30T23:59:00-05:00"));
    await page.goto("evento/2026-11/");
    await expect(page.locator(".avisos li")).toHaveCount(3);
    await expect(page.locator(".avisos .vencido")).toHaveCount(0);
    await expect(page.locator(".avisos li").nth(1)).toContainText("Vence: 31/12/2026, 5:00 a. m.");
    await expect(page.locator(".caduco p")).toBeHidden();
    for (const [nombre, numero] of [
      ["Bomberos", "116"],
      ["Policía", "105"],
      ["SAMU", "106"],
      ["Defensa Civil", "115"],
      ["Serenazgo", "980900384"],
    ]) {
      await expect(page.locator(".telefonos li", { hasText: nombre }).getByRole("link")).toHaveAttribute(
        "href",
        `tel:${numero}`,
      );
    }
    await page.goto("./");
    await expect(page.locator(".event-banner strong")).toBeHidden();
  });

  test("cada aviso se marca como vencido a su hora, aunque la página siga abierta", async ({ page }) => {
    await page.clock.install({ time: new Date("2026-12-30T23:59:00-05:00") });
    await page.goto("evento/2026-11/");
    await expect(page.locator(".caduco p")).toBeHidden();
    await page.clock.runFor("02:00");
    await expect(page.locator(".caduco p")).toContainText("Uno de los avisos citados aquí ya venció");
    await expect(page.locator(".avisos .vencido")).toHaveCount(1);
    await expect(page.locator(".avisos .vencido")).toContainText("Venció: 31/12/2026, 12:00 a. m. (medianoche del 30 al 31)");

    await page.clock.setFixedTime(new Date("2026-12-31T05:00:00-05:00"));
    await page.goto("evento/2026-11/");
    await expect(page.locator(".caduco p")).toContainText("2 de los 3 avisos citados aquí ya vencieron");

    await page.clock.setFixedTime(new Date("2027-01-02T00:00:00-05:00"));
    await page.goto("evento/2026-11/");
    await expect(page.locator(".caduco p")).toContainText("Todos los avisos citados aquí ya vencieron");
    await page.goto("./");
    await expect(page.locator(".event-banner strong")).toBeVisible();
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
