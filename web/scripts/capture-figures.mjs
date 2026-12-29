#!/usr/bin/env node
// Regenera las láminas que son capturas del mapa y llevan rótulos incrustados:
//   public/img/mapa-crop.jpg y public/img/flood-plate.jpg
// Hay que repetirlo si cambian los lugares, las capas o sus estilos.
// Uso: npm run build && npm run capture && npm run build
import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const base = (process.env.BASE_PATH ?? "").replace(/\/$/, "");
const port = 4323;
const url = `http://127.0.0.1:${port}${base}/mapa/`;

const figures = [
  // El margen recorta los 24 px que el mapa deja alrededor del relieve.
  { file: "mapa-crop.jpg", width: 1400, height: 1113, scale: 1, margin: 28, query: "" },
  // Se sube el encuadre para no mostrar el borde sur del relieve.
  { file: "flood-plate.jpg", width: 1000, height: 1173, scale: 1.4, up: 75, query: "?capa=inundacion" },
];

// Solo el lienzo y los rótulos: sin panel, leyenda ni controles.
const css = `
  .site-header, .site-footer, .map-panel, .map-title, .map-controls, .map-legend,
  .map-colophon, .geo-ruler, .open-layers, .mobile-legend, #ficha,
  .maplibregl-control-container { display: none !important; }
  .map-stage, #map { position: fixed !important; inset: 0 !important; width: 100vw !important; height: 100vh !important; }
`;

const server = spawn(process.execPath, [path.join(web, "scripts/serve-dist.mjs")], {
  env: { ...process.env, PORT: String(port) },
  stdio: "ignore",
});
let browser;
try {
  for (let i = 0; ; i++) {
    if (await fetch(url).then((r) => r.ok, () => false)) break;
    if (i > 50) throw new Error("el servidor no respondió; ¿falta npm run build?");
    await new Promise((r) => setTimeout(r, 100));
  }
  browser = await chromium.launch({
    channel: "chrome",
    args: ["--no-sandbox", "--enable-unsafe-swiftshader"],
  });
  await Promise.all(figures.map(async (figure) => {
    const { margin = 0, up = 0 } = figure;
    const page = await browser.newPage({
      viewport: { width: figure.width + 2 * margin, height: figure.height + 2 * margin },
      deviceScaleFactor: figure.scale,
    });
    // El CSS entra antes que el mapa para que el encuadre use el lienzo completo.
    await page.route("**/mapa/**", async (route) => {
      const response = await route.fetch();
      const body = (await response.text()).replace("</head>", `<style>${css}</style></head>`);
      await route.fulfill({ response, body });
    });
    await page.goto(url + figure.query);
    await page.locator('#map[data-ready="true"]').waitFor({ timeout: 30_000 });
    if (!figure.query) {
      await page.evaluate(() => document.querySelector('[data-layer="flood"]').click());
    }
    await page.waitForFunction(() => document.querySelector("#layer-status")?.textContent.includes("Mancha 2017"));
    if (up) {
      const x = figure.width - 40;
      await page.mouse.move(x, 200);
      await page.mouse.down();
      await page.mouse.move(x, 200 + up, { steps: 10 });
      await page.waitForTimeout(400); // sin inercia al soltar
      await page.mouse.up();
    }
    await page.waitForTimeout(3000);
    await page.screenshot({
      path: path.join(web, "public/img", figure.file),
      type: "jpeg",
      quality: 82,
      clip: { x: margin, y: margin, width: figure.width, height: figure.height },
    });
    console.log(`  ${figure.file}`);
  }));
} finally {
  await browser?.close();
  server.kill();
}
