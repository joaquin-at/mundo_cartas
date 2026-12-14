(function () {
    "use strict";

    const panel = document.querySelector(".navbar-notificaciones");
    if (!panel) return;
    const formulario = panel.querySelector(".notificaciones-vaciar");
    const boton = formulario.querySelector("button");
    const contador = panel.querySelector(".notificaciones-contador");
    const campana = panel.querySelector("summary");
    const estado = panel.querySelector(".notificaciones-estado");

    document.addEventListener("click", function (evento) {
        if (!panel.contains(evento.target)) panel.open = false;
    });
    document.addEventListener("keydown", function (evento) {
        if (evento.key === "Escape" && panel.open) {
            panel.open = false;
            campana.focus();
        }
    });

    formulario.addEventListener("submit", async function (evento) {
        evento.preventDefault();
        if (boton.disabled) return;
        boton.disabled = true;
        estado.textContent = "";
        try {
            const respuesta = await fetch(formulario.action, {
                method: "POST",
                body: new FormData(formulario),
                credentials: "same-origin",
                headers: { Accept: "application/json" },
            });
            if (!respuesta.ok) throw new Error("No se pudo vaciar el historial.");
            const resultado = await respuesta.json();
            contador.textContent = String(resultado.cantidad);
            campana.setAttribute("aria-label", "Notificaciones: " + resultado.cantidad);
            const vacio = document.createElement("li");
            vacio.className = "notificaciones-vacio";
            vacio.textContent = "No tienes notificaciones.";
            panel.querySelector(".notificaciones-lista").replaceChildren(vacio);
            estado.textContent = "Historial vaciado.";
        } catch (error) {
            estado.textContent = "No se pudo vaciar el historial. Inténtalo nuevamente.";
        } finally {
            boton.disabled = contador.textContent === "0";
        }
    });
})();