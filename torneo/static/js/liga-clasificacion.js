(() => {
    const search = document.getElementById("liga-ranking-search");
    const rankFilter = document.getElementById("liga-ranking-rank");
    const tableBody = document.getElementById("liga-ranking-rows");
    const count = document.getElementById("liga-ranking-count");
    const activeFilters = document.getElementById("liga-ranking-active");
    const chips = document.getElementById("liga-ranking-chips");
    const clearButton = document.getElementById("liga-ranking-clear");
    const noResults = document.getElementById("liga-ranking-no-results");

    if (!search || !rankFilter || !tableBody || !count || !activeFilters || !chips || !clearButton) {
        return;
    }

    const rows = Array.from(tableBody.querySelectorAll("tr[data-player]"));
    const totalRows = rows.length;
    const rankLabels = {
        todos: "Todos los rangos",
        podio: "Podio · primeros 3",
        resto: "Resto de posiciones",
    };

    const normalize = (value) => value
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLocaleLowerCase();

    const addChip = (text) => {
        const chip = document.createElement("span");
        chip.className = "mc-liga-ranking-chip";
        chip.textContent = text;
        chips.appendChild(chip);
    };

    const filterRows = () => {
        const query = normalize(search.value.trim());
        const rank = rankFilter.value;
        let visibleRows = 0;

        rows.forEach((row) => {
            const player = normalize(row.dataset.player || "");
            const position = Number(row.dataset.rank);
            const matchesName = !query || player.includes(query);
            const matchesRank = rank === "todos"
                || (rank === "podio" && position <= 3)
                || (rank === "resto" && position > 3);
            row.hidden = !(matchesName && matchesRank);
            if (!row.hidden) visibleRows += 1;
        });

        if (noResults) noResults.hidden = visibleRows !== 0 || totalRows === 0;
        count.textContent = visibleRows === totalRows
            ? `${totalRows} jugadores`
            : `${visibleRows} de ${totalRows} jugadores`;

        chips.replaceChildren();
        if (search.value.trim()) addChip(`Nombre: ${search.value.trim()}`);
        if (rank !== "todos") addChip(`Rango: ${rankLabels[rank]}`);
        activeFilters.hidden = chips.childElementCount === 0;
    };

    search.addEventListener("input", filterRows);
    rankFilter.addEventListener("change", filterRows);
    clearButton.addEventListener("click", () => {
        search.value = "";
        rankFilter.value = "todos";
        filterRows();
        search.focus();
    });
    filterRows();
})();
