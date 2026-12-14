document.addEventListener("DOMContentLoaded", () => {
    const indicador = document.getElementById("horario-tienda");
    if (!indicador) return;

    const etiqueta = indicador.querySelector("span");
    const zonaHoraria = "America/Santiago";
    const horarios = {
        0: { apertura: 15 * 60, cierre: 20 * 60 }, // Domingo: 3–8 p. m.
        1: { apertura: 16 * 60, cierre: 21 * 60 },
        2: { apertura: 16 * 60, cierre: 21 * 60 },
        3: { apertura: 16 * 60, cierre: 21 * 60 },
        4: { apertura: 16 * 60, cierre: 21 * 60 },
        5: { apertura: 16 * 60, cierre: 21 * 60 },
        6: { apertura: 16 * 60, cierre: 21 * 60 }, // Sábado: 4–9 p. m.
    };

    const formatoHorario = new Intl.DateTimeFormat("en-US", {
        timeZone: zonaHoraria,
        weekday: "short",
        hour: "2-digit",
        minute: "2-digit",
        hourCycle: "h23",
    });
    const dias = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };

    function horaVisible(minutos) {
        const hora24 = Math.floor(minutos / 60);
        const hora12 = hora24 % 12 || 12;
        return `${hora12} ${hora24 < 12 ? "a. m." : "p. m."}`;
    }

    function actualizarHorario() {
        const partes = Object.fromEntries(
            formatoHorario.formatToParts(new Date()).map(({ type, value }) => [type, value])
        );
        const diaActual = dias[partes.weekday];
        const minutosActuales = Number(partes.hour) * 60 + Number(partes.minute);
        const horarioActual = horarios[diaActual];

        if (minutosActuales >= horarioActual.apertura && minutosActuales < horarioActual.cierre) {
            indicador.classList.add("is-open");
            indicador.classList.remove("is-closed");
            etiqueta.textContent = `Abierto hasta las ${horaVisible(horarioActual.cierre)}`;
            return;
        }

        let proximaApertura;
        let diasHastaAbrir = 0;
        for (let diferencia = 0; diferencia < 7; diferencia += 1) {
            const dia = (diaActual + diferencia) % 7;
            const horario = horarios[dia];
            if (diferencia > 0 || minutosActuales < horario.apertura) {
                proximaApertura = horario.apertura;
                diasHastaAbrir = diferencia;
                break;
            }
        }

        indicador.classList.add("is-closed");
        indicador.classList.remove("is-open");
        const referencia = diasHastaAbrir === 0 ? "hoy" : diasHastaAbrir === 1 ? "mañana" : "el próximo día";
        etiqueta.textContent = `Cerrado · Abre ${referencia} a las ${horaVisible(proximaApertura)}`;
    }

    actualizarHorario();
    window.setInterval(actualizarHorario, 60_000);
});