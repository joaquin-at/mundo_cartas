document.addEventListener("DOMContentLoaded", function () {
    const menu = document.querySelector('.perfil-lateral-menu[aria-label="Secciones del perfil"]');
    if (!menu) return;
    const enlaces = [...menu.querySelectorAll('a[href^="#"]')];
    const secciones = enlaces
        .map(enlace => document.querySelector(enlace.hash))
        .filter(Boolean);

    function activar(hash) {
        if (hash === "#editar-perfil" || hash === "#foto-perfil") hash = "#mis-datos";
        if (!enlaces.some(enlace => enlace.hash === hash)) {
            hash = "#" + (menu.dataset.seccionInicial || "mis-datos");
        }
        enlaces.forEach(enlace => {
            const seleccionado = enlace.hash === hash;
            enlace.classList.toggle("selected", seleccionado);
            if (seleccionado) enlace.setAttribute("aria-current", "location");
            else enlace.removeAttribute("aria-current");
        });
        secciones.forEach(seccion => {
            seccion.hidden = `#${seccion.id}` !== hash;
        });
    }
    enlaces.forEach(enlace => enlace.addEventListener("click", evento => {
        evento.preventDefault();
        if (window.location.hash !== enlace.hash) {
            window.history.pushState(null, "", enlace.hash);
        }
        activar(enlace.hash);
    }));
    window.addEventListener("hashchange", () => activar(window.location.hash));
    window.addEventListener("popstate", () => activar(window.location.hash));
    activar(window.location.hash);
});