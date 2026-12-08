// RNF-02: confirmación explícita antes de confirmar, rechazar, anular o dar de baja.
// Un <form data-confirmar="pregunta"> abre el diálogo y solo se envía si se acepta.
const dialogo = document.getElementById("confirmar");
let pendiente = null;

document.addEventListener("submit", (evento) => {
  const form = evento.target;
  if (!dialogo || !dialogo.showModal || !form.dataset.confirmar || form.dataset.aceptado) return;
  evento.preventDefault();
  pendiente = [form, evento.submitter];
  dialogo.querySelector("[data-texto]").textContent = form.dataset.confirmar;
  dialogo.showModal();
});

dialogo?.addEventListener("close", () => {
  if (dialogo.returnValue === "si" && pendiente) {
    const [form, boton] = pendiente;
    form.dataset.aceptado = "1";
    form.requestSubmit(boton);
  }
  pendiente = null;
});
