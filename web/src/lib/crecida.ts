import crecida from "../data/crecida.json";

const LIMA = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00-05:00$/;

/** Fecha y hora de Lima (UTC-5, sin horario de verano) a partir de un ISO con «-05:00». */
export function horaLima(iso: string): string {
  if (!LIMA.test(iso) || Number.isNaN(Date.parse(iso))) {
    throw new Error(`crecida.json: hora inválida «${iso}»; usa AAAA-MM-DDTHH:MM:00-05:00`);
  }
  const [fecha, hora] = iso.slice(0, 16).split("T");
  const [anio, mes, dia] = fecha.split("-");
  const [h, m] = hora.split(":").map(Number);
  const texto = `${dia}/${mes}/${anio}, ${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "a. m." : "p. m."}`;
  if (h !== 0 || m !== 0) return texto;
  // «31/12, 12:00 a. m.» se confunde con el final del 31: se nombra la noche.
  const vispera = new Date(Date.UTC(+anio, +mes - 1, +dia - 1)).getUTCDate();
  return `${texto} (medianoche del ${vispera} al ${+dia})`;
}

/** Primer vencimiento: desde esa hora, la nota ya cita un aviso que no rige. */
export const primerVencimiento = [...crecida.avisos]
  .sort((a, b) => Date.parse(a.vence) - Date.parse(b.vence))[0].vence;

export default crecida;
