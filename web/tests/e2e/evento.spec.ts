import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

// Las horas salen del mismo archivo que la página: actualizar el aviso no obliga a tocar estas pruebas.
const crecida = JSON.parse(
  readFileSync(new URL("../../src/data/crecida.json", import.meta.url), "utf8"),
) as { avisos: { vence: string }[] };
const vencimientos = crecida.avisos.map((aviso) => Date.parse(aviso.vence)).sort((a, b) => a - b);
const primero = vencimientos[0];
const ultimo = vencimientos[vencimientos.length - 1];
const MINUTO = 60_000;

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
      "El COER Piura pidió el 31 de diciembre evacuar las zonas bajas y ribereñas de 12 distritos, y no localizamos que lo haya levantado",
    );
    await expect(page.locator("#emergencia-continua")).toContainText(
      "Se espera más lluvia extrema hasta el 3 de enero",
    );
    await expect(page.locator("#emergencia-continua")).toContainText("La lluvia también inunda la ciudad, aparte del río");
    await expect(page.locator("#emergencia-continua")).toContainText(
      "Los puentes Sánchez Cerro y Cáceres seguían cerrados",
    );
    await expect(page.locator("#emergencia-continua")).toContainText(
      "En la ciudad el río bajaba el 2 de enero, pero seguía en naranja",
    );
    await expect(page.locator("#emergencia-continua")).toContainText(
      "El reservorio San Lorenzo está casi lleno y podría soltar agua hacia el río Piura",
    );
    await expect(
      page.locator("#emergencia-continua").getByRole("link", { name: "avisos hidrológicos de SENAMHI" }),
    ).toHaveAttribute("href", /senamhi\.gob\.pe\/\?p=avisos-detalle-hidrologicos/);
    expect(errors).toEqual([]);
  });

  test("antes de vencer, muestra los avisos y teléfonos sin mensaje de caducidad", async ({ page }) => {
    await page.clock.setFixedTime(primero - MINUTO);
    await page.goto("evento/2026-11/");
    await expect(page.locator(".avisos li")).toHaveCount(vencimientos.length);
    await expect(page.locator(".avisos .vencido")).toHaveCount(0);
    await expect(page.locator(".avisos [data-verbo]").first()).toHaveText("Vence");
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
    await page.clock.install({ time: primero - MINUTO });
    await page.goto("evento/2026-11/");
    await expect(page.locator(".caduco p")).toBeHidden();
    await page.clock.runFor("02:00");
    await expect(page.locator(".caduco p")).toBeVisible();
    const vencidos = vencimientos.filter((hora) => hora <= primero + MINUTO).length;
    await expect(page.locator(".avisos .vencido")).toHaveCount(vencidos);
    await expect(page.locator(".avisos .vencido [data-verbo]").first()).toHaveText("Venció");

    await page.clock.setFixedTime(ultimo);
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
