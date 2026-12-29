const NBSP = "\u00a0";

/**
 * Formatea un número con la convención del atlas: espacio para los miles y coma
 * para los decimales (10 938 · 96,5). No se usa toLocaleString("es-PE"), que
 * escribe 7571 como «7,571» y se confunde con un decimal.
 */
export function numero(value: number, decimales = 0): string {
  const [entero, fraccion] = Math.abs(value).toFixed(decimales).split(".");
  const miles = entero.replace(/\B(?=(\d{3})+$)/g, NBSP);
  return `${value < 0 ? "−" : ""}${miles}${fraccion ? `,${fraccion}` : ""}`;
}
