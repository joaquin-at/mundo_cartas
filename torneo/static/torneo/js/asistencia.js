(function () {
    "use strict";

    document.querySelectorAll(".asistencia-form").forEach(function (formulario) {
        var guardar = formulario.querySelector("button[type='submit']");

        function hayCambio() {
            var seleccion = formulario.querySelector("input[name='asistencia']:checked");
            return seleccion && seleccion.value !== formulario.dataset.asistenciaActual;
        }

        function actualizarBoton() {
            guardar.disabled = !hayCambio();
        }

        formulario.addEventListener("change", actualizarBoton);
        formulario.addEventListener("submit", function (evento) {
            if (!hayCambio() || formulario.dataset.enviando === "true") {
                evento.preventDefault();
                return;
            }
            formulario.dataset.enviando = "true";
            guardar.disabled = true;
        });
        actualizarBoton();
    });
})();
