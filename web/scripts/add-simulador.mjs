#!/usr/bin/env node
// Añade el simulador a dist/simulador/ desde un release de GitHub.
// No hace nada mientras simulador/publicacion.json diga "publicar": false.
// Prueba local: node scripts/add-simulador.mjs --archivo ../simulador/exportar/simulador-web.zip
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { copyFile, mkdir, mkdtemp, readFile, rm, stat, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ficha = JSON.parse(
  await readFile(path.join(web, "..", "simulador", "publicacion.json"), "utf8"),
);
const i = process.argv.indexOf("--archivo");
const local = i > 0 ? process.argv[i + 1] : null;

if (ficha.publicar !== true && !local) {
  console.log("simulador: publicación apagada; el sitio se despliega sin él");
  process.exit(0);
}

let zip;
if (local) {
  zip = await readFile(local);
} else {
  const repo = process.env.GITHUB_REPOSITORY;
  if (!repo) throw new Error("falta GITHUB_REPOSITORY");
  const url = `https://github.com/${repo}/releases/download/${ficha.version}/${ficha.archivo}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`simulador: ${res.status} al descargar ${url}`);
  zip = Buffer.from(await res.arrayBuffer());
}

const suma = createHash("sha256").update(zip).digest("hex");
if (suma !== ficha.sha256) {
  throw new Error(`simulador: la suma no coincide (${suma}); revisa publicacion.json`);
}

const temporal = await mkdtemp(path.join(tmpdir(), "simulador-"));
const destino = path.join(web, "dist", "simulador");
try {
  const archivo = path.join(temporal, "web.zip");
  await writeFile(archivo, zip);
  await rm(destino, { recursive: true, force: true });
  await mkdir(destino, { recursive: true });
  execFileSync("unzip", ["-q", archivo, "-d", destino]);
  // Los avisos cambian a diario y el release no: manda la copia de Git.
  await copyFile(path.join(web, "..", "simulador", "situacion.json"), path.join(destino, "situacion.json"));
} finally {
  await rm(temporal, { recursive: true, force: true });
}
for (const nombre of ["index.html", "index.pck", "index.wasm", "licencias.html", "situacion.json"]) {
  await stat(path.join(destino, nombre));
}
console.log(`simulador: ${ficha.version} añadido en dist/simulador/`);
