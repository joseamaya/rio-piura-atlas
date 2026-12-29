import { expect, test } from "@playwright/test";
import { openMap } from "./helpers";

test.describe("cifras y lugares", () => {
  test("las áreas de 2017 no se publican multiplicadas por mil", async ({ page }) => {
    await page.goto("escenarios/");
    const lamina = page.locator(".flood-layout");
    await expect(lamina).toContainText("555,5 km²");
    await expect(lamina).toContainText("80,8 + 73,0 = 153,8 km²");
    await page.goto("ciudad/");
    await expect(page.locator("main")).toContainText("555,5 km²");
    await page.goto("");
    await expect(page.locator("#metodo")).toContainText("56,8 km² se observaron en ambas fechas");
  });

  test("cada punto del mapa cae en su coordenada", async ({ page, request }) => {
    const { features } = await (await request.get("data/lugares.geojson")).json();
    await openMap(page);
    const x = await page.evaluate(() =>
      Object.fromEntries([...document.querySelectorAll<HTMLElement>("#map .city:not(.obra)")].map((el) => {
        const dot = el.querySelector(".dot")!.getBoundingClientRect();
        return [el.textContent!.trim(), dot.x + dot.width / 2];
      })),
    );
    // En Web Mercator la posición horizontal es lineal con la longitud.
    const lon: Record<string, number> = Object.fromEntries(
      features.map((f: any) => [f.properties.nombre, f.geometry.coordinates[0]]),
    );
    const escala = (x["Tambogrande"] - x["La Unión"]) / (lon["Tambogrande"] - lon["La Unión"]);
    for (const nombre of Object.keys(lon)) {
      const esperado = x["La Unión"] + (lon[nombre] - lon["La Unión"]) * escala;
      expect(Math.abs(x[nombre] - esperado), nombre).toBeLessThan(2);
    }
    await expect(page.locator("#map .city", { hasText: "Castilla" })).toBeVisible();
    await expect(page.locator("#map .city", { hasText: /^Piura$/ })).toBeVisible();
  });

  test("la red hídrica advierte que no es el cauce actual", async ({ page }) => {
    await openMap(page);
    await expect(page.locator("#rios-nota")).toBeVisible();
    await expect(page.locator("#rios-nota")).toContainText("no es el cauce actual");
  });
});
