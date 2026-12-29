import fs from "node:fs";
import path from "node:path";
import { numero } from "./format";

// Solo se usa al compilar. Las áreas de 2017 salen de la auditoría publicada:
// no se escriben a mano en las páginas.
const auditFile = path.resolve("public/data/flood_2017_audit.json");
const { aois } = JSON.parse(fs.readFileSync(auditFile, "utf8")) as {
  aois: Record<string, {
    observaciones: Array<{ fecha: string; area_original_km2: number }>;
    areas_km2: { union_original: number; publicada_utm: number };
  }>;
};
const aoi10 = aois.EMSR199_AOI10;
const aoi11 = aois.EMSR199_AOI11;
const [obs26, obs30] = aoi10.observaciones.map((o) => o.area_original_km2);

const km2 = {
  aoi10Obs26: obs26,
  aoi10Obs30: obs30,
  aoi10Suma: obs26 + obs30,
  aoi10Solape: obs26 + obs30 - aoi10.areas_km2.union_original,
  aoi10Original: aoi10.areas_km2.union_original,
  aoi10Publicada: aoi10.areas_km2.publicada_utm,
  aoi11Original: aoi11.areas_km2.union_original,
  aoi11Publicada: aoi11.areas_km2.publicada_utm,
  total: aoi10.areas_km2.publicada_utm + aoi11.areas_km2.publicada_utm,
};

const formatear = (decimales: number) =>
  Object.fromEntries(
    Object.entries(km2).map(([clave, valor]) => [clave, numero(valor, decimales)]),
  ) as Record<keyof typeof km2, string>;

/** Áreas de 2017 en km² con un decimal, para el texto. */
export const flood = formatear(1);
/** Las mismas áreas con tres decimales, para la tabla de detalle. */
export const floodDetalle = formatear(3);
