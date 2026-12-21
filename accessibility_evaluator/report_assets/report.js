const siteFilter = document.querySelector("#site-filter");
const statusFilter = document.querySelector("#status-filter");
const usableSitesOnly = document.querySelector("#usable-sites-only");
const resetFilters = document.querySelector("#reset-filters");
const resultCount = document.querySelector("#result-count");
const captureTable = document.querySelector("#capture-table");
const emptyResults = document.querySelector("#empty-results");
const captures = Array.from(document.querySelectorAll(".capture-row"), row => {
    const toggle = row.querySelector(".detail-toggle");
    return {row, toggle, detail: document.getElementById(toggle.getAttribute("aria-controls"))};
});
const usableSites = new Set(captures.filter(({row}) => row.dataset.outcome === "ok").map(({row}) => row.dataset.site));

function setExpanded(capture, expanded) {
    capture.toggle.setAttribute("aria-expanded", String(expanded));
    capture.detail.hidden = !expanded;
    capture.row.classList.toggle("highlight", expanded);
}

function filterCaptures() {
    let matching = 0;
    for (const capture of captures) {
        const {site, outcome} = capture.row.dataset;
        const visible = (!siteFilter.value || site === siteFilter.value) &&
                        (!statusFilter.value || outcome === statusFilter.value) &&
                        (!usableSitesOnly.checked || usableSites.has(site));
        capture.row.hidden = !visible;
        if (visible) matching++;
        else setExpanded(capture, false);
    }
    resultCount.textContent = `${matching} of ${captures.length} captures`;
    emptyResults.hidden = matching !== 0;
    captureTable.hidden = matching === 0;
    resetFilters.hidden = !siteFilter.value && !statusFilter.value && !usableSitesOnly.checked;
}

function clearFilters() {
    siteFilter.value = "";
    statusFilter.value = "";
    usableSitesOnly.checked = false;
    filterCaptures();
}

function openLinkedCapture() {
    const capture = captures.find(item => `#${item.row.id}` === location.hash);
    if (!capture) return;
    clearFilters();
    setExpanded(capture, true);
    capture.row.scrollIntoView({block: "start"});
}

for (const capture of captures) {
    capture.toggle.addEventListener("click", () => {
        setExpanded(capture, capture.detail.hidden);
    });
}

siteFilter.addEventListener("change", filterCaptures);
statusFilter.addEventListener("change", filterCaptures);
usableSitesOnly.addEventListener("change", filterCaptures);
resetFilters.addEventListener("click", () => {
    clearFilters();
    siteFilter.focus();
});
window.addEventListener("hashchange", openLinkedCapture);
openLinkedCapture();
