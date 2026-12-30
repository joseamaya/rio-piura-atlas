/**
 * Marca como vencido lo que lleva `data-vence` cuando pasa su hora, y muestra lo que lleva
 * `data-desde`. Solo dice que un aviso venció: que no haya vencido no prueba que siga vigente,
 * porque SENAMHI puede reemplazarlo antes.
 */
function revisar(): void {
  const ahora = Date.now();
  const avisos = [...document.querySelectorAll<HTMLElement>("[data-vence]")];
  for (const aviso of avisos) {
    const vencido = ahora >= Date.parse(aviso.dataset.vence ?? "");
    aviso.classList.toggle("vencido", vencido);
    const verbo = aviso.querySelector<HTMLElement>("[data-verbo]");
    if (verbo) verbo.textContent = vencido ? "Venció" : "Vence";
  }
  for (const mensaje of document.querySelectorAll<HTMLElement>("[data-desde]")) {
    mensaje.hidden = !(ahora >= Date.parse(mensaje.dataset.desde ?? ""));
  }
  const cuenta = document.querySelector<HTMLElement>("[data-cuenta]");
  if (cuenta) {
    const vencidos = avisos.filter((aviso) => aviso.classList.contains("vencido")).length;
    cuenta.textContent =
      vencidos === avisos.length
        ? "Todos los avisos citados aquí ya vencieron."
        : vencidos === 1
          ? "Uno de los avisos citados aquí ya venció."
          : `${vencidos} de los ${avisos.length} avisos citados aquí ya vencieron.`;
  }
}

revisar();
setInterval(revisar, 30_000);
document.addEventListener("visibilitychange", revisar);
window.addEventListener("pageshow", revisar);
