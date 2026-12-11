(function () {
    "use strict";

    function escaparHtml(texto) {
        return texto.replace(/[&<>"']/g, function (caracter) {
            return {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;",
            }[caracter];
        });
    }

    function mostrarMensajes() {
        if (typeof window.Notyf !== "function") return;

        var notyf = new window.Notyf({
            duration: 5000,
            position: { x: "right", y: "top" },
            dismissible: true,
            ripple: false,
            types: [
                { type: "warning", background: "#b7791f", icon: false },
                { type: "info", background: "#315b8a", icon: false },
            ],
        });

        var mensajes = document.querySelectorAll(".django-notyf-message");
        if (!mensajes.length) return;

        document.body.classList.add("notyf-ready");
        mensajes.forEach(function (elemento) {
            var etiquetas = (elemento.dataset.notyfType || "info").split(/\s+/);
            var tipo = ["success", "error", "warning", "info"].find(function (opcion) {
                return etiquetas.includes(opcion);
            }) || "info";
            var mensaje = escaparHtml(elemento.textContent.trim());
            if (mensaje) notyf.open({ type: tipo, message: mensaje });
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", mostrarMensajes);
    } else {
        mostrarMensajes();
    }
})();
