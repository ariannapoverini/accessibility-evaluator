const $ = id => document.getElementById(id);
const state = { runs: [], run: null, runData: null, data: null, panel: "results", pending: false };
let settings = {};
let inspectorRequest = 0;
let runRequest = 0;
let polling = false;

const active = run => run.state === "running" || run.state === "stopping";
const escape = value => String(value ?? "").replace(/[&<>"']/g, char => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[char]);
const num = (value, decimals = 0) => value == null ? "—" : new Intl.NumberFormat("en", {maximumFractionDigits: decimals}).format(value);
const pct = value => value == null ? "—" : `${num(value * 100, 1)}%`;
const yesNo = value => value == null ? "—" : value ? "Yes" : "No";
const date = value => value ? new Intl.DateTimeFormat("en", {dateStyle: "medium", timeStyle: "short"}).format(new Date(value)) : "—";
const title = page => page.title || page.requested_url;
const tone = outcome => outcome === "ok" ? "ok" : outcome === "blocked" ? "bad" : outcome === "missing_text" ? "attention" : "neutral";
const badge = (text, type) => `<span class="badge ${type}">${escape(text)}</span>`;
const runLabel = run => ({completed: "Completed", failed: "Failed", stopped: "Stopped", interrupted: "Interrupted", running: "Running", stopping: "Stopping"})[run.state] || run.state;
const format = (value, precision) => precision === "%" ? pct(value) : num(value, precision);
const chartSectors = [["E-government", "Public", "public"], ["E-commerce", "Private", "private"]];
const measurementGroups = {
    structure: {
        note: "Medians use usable pages. Select a website to review its pages.",
        columns: [["Median DOM depth", "max_dom_depth", 1], ["Median elements per 100 words", "structural_density", 1],
            ["Median actions per static text node", "interactivity_ratio", 2]],
    },
    readability: {
        note: "Medians use scored English pages with at least 50 words of extracted main text.",
        columns: [["Pages scored", "readability_pages"], ["Flesch–Kincaid grade", "flesch_kincaid_grade", 1],
            ["Gunning Fog", "gunning_fog", 1], ["Passive sentences", "passive_voice_rate", "%"],
            ["Syllables per word", "syllables_per_word", 2]],
        extraMetrics: [["Flesch Reading Ease", "flesch_reading_ease", 1], ["Pages above grade 8", "grade_above_eight_rate", "%"]],
    },
    audit: {
        note: "Axe-core checks a subset of WCAG 2.1. Navigation changes across comparable pages need review.",
        columns: [["Pages audited", "axe_pages"], ["Median failed rule rate", "axe_failure_rate", "%"],
            ["Median input-related failures", "axe_input_failed_rules", 1],
            ["Median rules needing review", "axe_incomplete_rules", 1], ["Navigation order changes", "navigation_changes"]],
        extraMetrics: [["Median failed rules", "axe_failed_rules", 1], ["Median affected nodes", "axe_affected_nodes", 1],
            ["Navigation pairs reordered", "navigation_changes", "%"]],
    },
    score: {
        note: "Scores are relative to websites with all three measures. At least two websites must have complete results.",
        columns: [["Complete pages", "complete_pages"], ["Structure score", "structure", 1],
            ["Readability score", "readability", 1], ["WCAG score", "wcag", 1],
            ["Cognitive Efficiency Score", "cognitive_efficiency", 1]],
    },
};

async function api(url, request) {
    const response = await fetch(url, request);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "The request could not be completed.");
    return data;
}

function post(url, payload) {
    return api(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
}

function endpoint(path, run, url) {
    const query = new URLSearchParams({run});
    if (url) query.set("url", url);
    return `/api/${path}?${query}`;
}

function showError(element, message) {
    element.textContent = message || "";
    element.hidden = !message;
}

function showPanel(panel, moveFocus = false) {
    state.panel = ["results", "pages", "crawls"].includes(panel) ? panel : "results";
    document.querySelectorAll("[data-panel]").forEach(section => { section.hidden = section.id !== state.panel; });
    document.querySelectorAll("[data-view]").forEach(link => {
        if (link.dataset.view === state.panel) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    });
    if (state.panel === "pages") renderPages();
    else if (state.panel === "crawls") renderHistory();
    if (moveFocus) $("main").focus();
}

function go(panel) {
    if (location.hash !== `#${panel}`) history.pushState(null, "", `#${panel}`);
    showPanel(panel, true);
    window.scrollTo(0, 0);
}

async function selectRun(id) {
    const request = ++runRequest;
    if (state.run !== id) {
        state.run = id;
        state.runData = null;
        renderHistory();
        renderRunDetails();
    }
    try {
        const data = await api(endpoint("results", id));
        if (request !== runRequest) return;
        state.runData = data;
        renderRunDetails();
    } catch (error) {
        if (request === runRequest) {
            showError($("run-error"), error.message);
            $("run-empty").hidden = true;
        }
    }
}

async function loadAggregate() {
    try {
        state.data = await api("/api/aggregate");
        showError($("app-error"));
        renderResults();
        options($("page-website"), "All websites", state.data.websites.map(site => [site.key, site.site]));
        renderPages();
    } catch (error) {
        showError($("app-error"), error.message);
        if (!state.data) $("results-empty").hidden = true;
    }
}

function options(select, allText, values) {
    const last = select.value;
    select.innerHTML = `<option value="">${allText}</option>` + values.map(([key, name]) =>
        `<option value="${escape(key)}">${escape(name)}</option>`).join("");
    select.value = values.some(([value]) => value === last) ? last : "";
}

function renderResults() {
    const data = state.data;
    $("results-content").hidden = !data?.websites.length;
    $("results-empty").hidden = Boolean(data?.websites.length);
    if (!data?.websites.length) {
        $("results-empty").textContent = data ? "Results will appear here when a crawl saves pages and finishes." : "Loading results…";
        return;
    }
    const [sites, , attempted, usable] = data.counts;
    $("stats").innerHTML = [
        ["Websites", sites, ""], ["Pages attempted", attempted, ""],
        ["Usable pages", usable, "positive"], ["Pages needing review", attempted - usable, "warning"],
    ].map(([name, value, style]) => `<div class="stat ${style}"><dt>${name}</dt><dd>${num(value)}</dd></div>`).join("");
    const sectors = [...new Set(data.websites.map(site => site.sector))].sort((a, b) => a.localeCompare(b));
    options($("sector-filter"), "All sectors", sectors.map(sector => [sector, sector]));
    $("coverage").replaceChildren();
    for (const {name, counts: [sites, withUsable, pages, good, bad, empty, other]} of data.sectors) {
        const group = document.createElement("div");
        group.className = "coverage-group";
        group.innerHTML = `<div class="coverage-title"><strong>${escape(name)}</strong><span>${good} of ${pages} pages usable</span></div>
            <div class="coverage-bar" aria-hidden="true"></div>
            <p class="coverage-caption">${withUsable} of ${sites} sites with usable pages</p>
            <span class="sr-only">${empty} missing text, ${bad} blocked and ${other} other outcomes</span>`;
        const bar = group.querySelector(".coverage-bar");
        for (const [value, type, text] of [[good, "ok", "usable"], [empty, "attention", "missing text"], [bad, "bad", "blocked"], [other, "neutral", "other outcomes"]]) {
            if (!value) continue;
            const segment = document.createElement("span");
            segment.className = type;
            segment.style.flexGrow = value;
            segment.title = `${value} ${text}`;
            bar.append(segment);
        }
        $("coverage").append(group);
    }
    $("medians").innerHTML = [["Maximum DOM depth", data.medians.max_dom_depth, 1],
        ["Elements per 100 visible words", data.medians.structural_density, 1],
        ["Actions per static text node", data.medians.interactivity_ratio, 2],
    ].map(([name, value, precision]) => `<div><dt>${name}</dt><dd>${num(value, precision)}</dd></div>`).join("");
    renderMeasurements();
}

function matches(term, ...values) {
    return !term || values.some(value => value?.toLowerCase().includes(term));
}

function measurementValue(site, key) {
    if (key === "navigation_changes") {
        const {reordered, comparisons} = site.navigation;
        return comparisons ? reordered / comparisons : null;
    }
    return site.medians[key] ?? site.score_domains?.[key] ?? site[key];
}

function sectorMedian(sites, key) {
    const values = sites.map(site => measurementValue(site, key)).filter(Number.isFinite).sort((a, b) => a - b);
    const count = values.length;
    if (!count) return {value: null, count};
    const middle = Math.floor(count / 2);
    const value = count % 2 ? values[middle] : (values[middle - 1] + values[middle]) / 2;
    return {value, count};
}

function roundAxisEnd(value) {
    if (value === 0) return 0;
    const unit = 10 ** Math.floor(Math.log10(Math.abs(value)));
    return Math.sign(value) * Math.ceil(Math.abs(value) / unit) * unit;
}

function renderSectorComparison(websites, metrics, group) {
    const chart = $("sector-chart");
    chart.replaceChildren();
    const sectors = chartSectors.map(([sector, label, style]) => ({
        label, style, sites: websites.filter(site => site.sector === sector),
    }));
    const cards = metrics.map(([label, key, precision]) => ({
        label, key, precision, sectors: sectors.map(sector => ({...sector, ...sectorMedian(sector.sites, key)})),
    }));
    const hasData = cards.some(card => card.sectors.some(sector => sector.count));
    $("sector-chart-empty").hidden = hasData;
    if (!hasData) return;

    for (const {label, key, precision, sectors: readings} of cards) {
        const values = readings.map(sector => sector.value ?? 0);
        const min = roundAxisEnd(Math.min(0, ...values));
        const max = precision === "%" ? 1 : group === "score" ? 100 : roundAxisEnd(Math.max(0, ...values));
        const axisMax = max === min ? min + 1 : max;
        const position = value => (value - min) / (axisMax - min) * 100;
        const zero = position(0);
        const card = document.createElement("article");
        card.className = "sector-metric";
        card.dataset.metric = key;
        card.innerHTML = `<h4>${escape(label)}</h4><dl>${readings.map(({label, style, value, count}) => `
            <div class="sector-reading ${style}">
              <dt>${label}</dt>
              <dd class="sector-value"><strong>${value === null ? "No data" : format(value, precision)}</strong>
                <span>${num(count)} ${count === 1 ? "site" : "sites"}</span></dd>
              <dd class="sector-track" aria-hidden="true"><i class="sector-fill"></i></dd>
            </div>`).join("")}</dl>
            <div class="sector-axis" aria-hidden="true"><span>${format(min, precision === "%" ? "%" : 4)}</span>
                <span>${format(axisMax, precision === "%" ? "%" : 4)}</span></div>`;
        card.querySelectorAll(".sector-track").forEach((track, index) => {
            const end = position(values[index]);
            const fill = track.firstElementChild;
            track.style.setProperty("--zero", `${zero}%`);
            fill.style.left = `${Math.min(zero, end)}%`;
            fill.style.width = `${Math.abs(end - zero)}%`;
        });
        chart.append(card);
    }
}

function renderMeasurements() {
    const sector = $("sector-filter").value;
    const outcome = $("status-filter").value;
    $("usable-sites-only").checked = outcome === "ok";
    const term = $("results-search").value.trim().toLowerCase();
    const websites = state.data?.websites || [];
    const group = $("measurement-group").value;
    const {note, columns, extraMetrics = []} = measurementGroups[group];
    $("measurement-table").dataset.group = group;
    $("measurement-note").textContent = note;
    $("measurement-columns").innerHTML = ["Website", "Outcome", "Usable pages", ...columns.map(([label]) => label)]
        .map(label => `<th scope="col">${escape(label)}</th>`).join("");
    const filtered = websites.filter(site => (!sector || sector === site.sector) &&
        (!outcome || outcome === site.outcome) && matches(term, site.site, site.key));
    renderSectorComparison(filtered, [...columns.filter(([, , precision]) => precision !== undefined), ...extraMetrics], group);
    $("measurement-rows").innerHTML = filtered.map(site => `<tr>
        <th scope="row"><button type="button" class="text-button" data-website="${escape(site.key)}">${escape(site.site)}</button>
        <span class="row-meta">${escape(site.site === site.key ? site.sector : `${site.key} · ${site.sector}`)}</span></th>
        <td>${badge(site.outcome_label, site.usable_pages ? "ok" : "attention")}</td>
        <td class="number">${num(site.usable_pages)} of ${num(site.pages)}</td>
        ${columns.map(([, key, precision]) => {
            const value = key === "navigation_changes" && site.navigation.comparisons
                ? `${num(site.navigation.reordered)} of ${num(site.navigation.comparisons)}`
                : format(measurementValue(site, key), precision);
            return `<td class="number">${escape(value)}</td>`;
        }).join("")}</tr>`).join("");
    $("result-count").textContent = `${filtered.length} of ${websites.length} websites`;
    $("no-results").hidden = Boolean(filtered.length);
}

function thumbnail(page, detail = false) {
    const fallback = `<span class="image-fallback"${page.screenshot ? " hidden" : ""}>Screenshot unavailable</span>`;
    if (!page.screenshot) return fallback;
    const url = escape(endpoint("screenshot", page.run_id, page.requested_url));
    return `<img src="${url}" loading="lazy" alt="${detail ? escape(`Viewport capture of ${title(page)}`) : ""}">${fallback}`;
}

function renderPages() {
    if (!state.data) return;
    const term = $("page-search").value.trim().toLowerCase();
    const website = $("page-website").value;
    const filtered = state.data.pages.map((page, index) => ({page, index}))
        .filter(({page}) => (!website || website === page.website) && matches(term, page.site, page.title, page.requested_url, page.final_url));
    $("page-count").textContent = `${filtered.length} of ${state.data.pages.length} pages`;
    $("pages-empty").hidden = Boolean(filtered.length);
    $("page-grid").innerHTML = filtered.map(({page, index}) => `<article class="surface page-card"><div class="thumbnail">${thumbnail(page)}</div>
        <div class="page-card-body">${badge(page.outcome_label, tone(page.outcome))}
        <h2><button type="button" class="text-button" data-inspect="${index}">${escape(title(page))}</button></h2>
        <p class="secondary">${escape(page.site)} · ${escape(page.page_type)}</p></div></article>`).join("");
}

function renderHistory() {
    $("history-empty").hidden = Boolean(state.runs.length);
    $("history-rows").innerHTML = state.runs.map(run => `<tr><th scope="row"><button type="button" class="text-button" data-run="${escape(run.run_id)}"${run.run_id === state.run ? ' aria-current="true"' : ""}>${escape(run.name)}</button></th>
        <td>${escape(date(run.started_at))}</td><td>${badge(runLabel(run), active(run) ? "attention" : run.state === "completed" ? "ok" : "neutral")}</td><td>${num(run.pages)}</td></tr>`).join("");
    const running = state.runs.find(active);
    $("live").hidden = !running;
    if (running) {
        $("live").innerHTML = `<div class="live-details"><div><h2>${escape(running.name)}</h2><p>${running.pages} pages recorded · ${escape(runLabel(running))}</p></div>
            <div class="live-actions"><button type="button" class="button" data-run="${escape(running.run_id)}">View crawl</button>
            <button type="button" class="button" data-stop="${escape(running.run_id)}" ${running.state === "stopping" ? "disabled" : ""}>Stop crawl</button></div></div>`;
    }
}

function renderRunDetails() {
    $("run-details").hidden = !state.run;
    const data = state.runData;
    const run = data?.run || state.runs.find(run => run.run_id === state.run);
    $("run-heading").textContent = run?.name || "Crawl details";
    $("run-summary").textContent = run ? `${date(run.started_at)} · ${runLabel(run)} · ${num(run.pages)} pages recorded` : "";
    showError($("run-error"), run?.error);
    const hasPages = Boolean(data?.pages.length);
    $("run-export").href = endpoint("export", state.run);
    $("run-export").hidden = !hasPages;
    $("run-table").hidden = !hasPages;
    $("run-empty").hidden = hasPages;
    $("run-empty").textContent = data ? "This crawl has no recorded pages." : "Loading crawl…";
    $("run-rows").innerHTML = (data?.pages || []).map((page, index) => `<tr>
        <th scope="row"><button type="button" class="text-button" data-inspect-run="${index}">${escape(title(page))}</button><span class="row-meta">${escape(page.site)} · ${escape(page.page_type)}</span></th>
        <td>${badge(page.outcome_label, tone(page.outcome))}</td><td class="number">${num(page.http_status)}</td>
        <td class="number">${num(page.max_dom_depth)}</td><td class="number">${num(page.structural_density, 1)}</td><td class="number">${num(page.interactivity_ratio, 2)}</td></tr>`).join("");
}

function externalLink(value) {
    if (!value) return "—";
    try {
        const url = new URL(value);
        if (["http:", "https:"].includes(url.protocol) && !url.username && !url.password) {
            return `<a href="${escape(url.href)}" target="_blank" rel="noreferrer">${escape(value)}</a>`;
        }
    } catch { /* Keep unexpected saved URLs visible as text. */ }
    return escape(value);
}

function renderPageAnalysis(record) {
    const text = record.readability;
    const audit = record.audit;
    const status = {missing_text: "No extracted text", unsupported_language: "English text required",
        too_short: "Fewer than 50 main-text words", text_too_long: "Text exceeds the parser limit",
        no_words: "No English words found", unavailable: "Analysis package missing", error: "Audit failed"};
    const textFields = [
        ["Flesch–Kincaid grade", num(text?.flesch_kincaid_grade, 1)], ["Gunning Fog", num(text?.gunning_fog, 1)],
        ["Flesch Reading Ease", num(text?.flesch_reading_ease, 1)], ["Passive sentences", pct(text?.passive_voice_rate)],
        ["Syllables per word", num(text?.syllables_per_word, 2)], ["Words scored", num(text?.words)],
    ];
    const ruleList = rules => rules.map(rule => `<li>${escape(rule.help)} <code>${escape(rule.id)}</code> · ${num(rule.nodes.length)} nodes</li>`).join("");
    const auditSummary = audit?.status === "ok"
        ? `<p>Axe-core ${escape(audit.version)} · ${num(audit.violations.length)} failed rules · ${num(audit.incomplete.length)} need review</p>
            ${audit.violations.length ? `<h4>Failed rules</h4><ul>${ruleList(audit.violations)}</ul>` : ""}
            ${audit.incomplete.length ? `<h4>Rules needing review</h4><ul>${ruleList(audit.incomplete)}</ul>` : ""}`
        : `<p>${escape(status[audit?.status] || "Audit requires a fresh capture.")}</p>
            ${audit?.error ? `<p class="secondary">${escape(audit.error)}</p>` : ""}`;
    $("page-analysis").innerHTML = `<section><h3>Readability</h3>${text?.status === "ok"
        ? `<dl class="detail-fields">${textFields.map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`).join("")}</dl>`
        : `<p>${escape(status[text?.status] || "Readability pending.")}</p>`}</section>
        <section><h3>Automated WCAG audit</h3>${auditSummary}</section>`;
}

async function openInspector(page) {
    if (!page) return;
    const run = page.run_id;
    const request = ++inspectorRequest;
    $("inspector-title").textContent = title(page);
    $("inspector-context").textContent = `${page.site} · ${page.page_type}`;
    const fields = [
        ["Requested URL", externalLink(page.requested_url), true], ["Final URL", externalLink(page.final_url), true],
        ["HTTP status", num(page.http_status)], ["Redirected", yesNo(page.redirected)],
        ["Render wait", `${num(page.wait_seconds, 1)} s`], ["Browser", page.browser_version || "—"],
        ["Page language", page.language || "—"], ["Consent banner", yesNo(page.consent_banner)],
        ["Main-content words", num(page.main_word_count)], ["DOM depth", num(page.max_dom_depth)],
        ["Visible elements", num(page.visible_element_count)], ["Visible words", num(page.visible_word_count)],
        ["Actionable elements", num(page.actionable_element_count)], ["Static text nodes", num(page.static_text_node_count)],
        ["Elements per 100 visible words", num(page.structural_density, 1)], ["Actions per static text node", num(page.interactivity_ratio, 2)],
    ];
    if (page.shadow_roots != null) {
        fields.push(["Open shadow roots", num(page.shadow_roots)],
            ["Visible elements in shadow trees", num(page.shadow_visible_elements)],
            ["Visible words in shadow trees", num(page.shadow_visible_words)],
            ["Actionable elements in shadow trees", num(page.shadow_actionable_elements)],
            ["Static text nodes in shadow trees", num(page.shadow_static_text_nodes)]);
    }
    $("inspector-body").innerHTML = `${badge(page.outcome_label, tone(page.outcome))}${page.error ? `<p class="alert detail-error">${escape(page.error)}</p>` : ""}
        <dl class="detail-fields">${fields.map(([name, value, link]) => `<div${link ? ' class="url-field"' : ""}><dt>${name}</dt><dd>${link ? value : escape(value)}</dd></div>`).join("")}</dl>
        <div class="page-analysis" id="page-analysis"></div>
        <div class="evidence-grid"><section><h3>Extracted main text</h3><p class="extracted" id="extracted">Loading…</p></section>
        <section><h3>Viewport screenshot</h3><div class="evidence-image">${thumbnail(page, true)}</div></section></div>
        <a class="button source-link" id="source-link" href="${escape(endpoint("source", run, page.requested_url))}" download hidden>Download captured HTML</a>`;
    $("page-dialog").showModal();
    const extracted = $("extracted");
    try {
        const record = await api(endpoint("page", run, page.requested_url));
        if (request !== inspectorRequest) return;
        extracted.textContent = record.main_text || "No main text was recorded.";
        $("source-link").hidden = !record.html_size;
        renderPageAnalysis(record);
    } catch (error) {
        extracted.textContent = error.message;
    }
}

function updateForm() {
    const mode = $("crawl-mode").value;
    $("url-field").hidden = mode !== "url";
    $("crawl-url").required = mode === "url";
    $("sector-field").hidden = mode !== "inventory";
    const sector = $("crawl-sector").value;
    const total = mode === "pilot" ? settings.pilot_count : sector ? settings.inventory_counts?.[sector] : settings.inventory_total;
    $("crawl-scope").textContent = mode === "url" ? "The crawler follows links on the same site." : `${total || 0} sites in this selection.`;
}

async function reloadRuns() {
    if (polling) return;
    polling = true;
    try {
        settings = await api("/api/runs");
        const previous = state.runs;
        state.runs = settings.runs;
        $("crawl-history-error").hidden = true;
        document.querySelectorAll("[data-new-crawl]").forEach(button => { button.disabled = state.runs.some(active); });
        renderHistory();
        const displayedRun = state.runData?.run;
        const newRun = state.runs.find(run => run.run_id === state.run);
        const updates = [];
        if (newRun && (newRun.pages !== displayedRun?.pages || newRun.state !== displayedRun?.state)) {
            updates.push(selectRun(state.run));
        }
        const previouslyFinished = new Set(previous.filter(run => !active(run)).map(run => run.run_id));
        if (state.data && state.runs.some(run => !active(run) && !previouslyFinished.has(run.run_id))) {
            updates.push(loadAggregate());
        }
        await Promise.all(updates);
    } catch (error) {
        showError($("crawl-history-error"), error.message);
    } finally {
        polling = false;
    }
}

document.addEventListener("click", async event => {
    const button = event.target.closest("button");
    if (!button) return;
    if (button.hasAttribute("data-new-crawl")) {
        updateForm();
        showError($("crawl-error"));
        $("crawl-dialog").showModal();
    } else if (button.hasAttribute("data-close")) {
        button.closest("dialog").close();
    } else if (button.hasAttribute("data-run")) {
        const selection = selectRun(button.dataset.run);
        $("run-heading").focus();
        await selection;
    } else if (button.hasAttribute("data-website")) {
        $("page-website").value = button.dataset.website;
        $("page-search").value = "";
        go("pages");
    } else if (button.hasAttribute("data-inspect-run")) {
        await openInspector(state.runData?.pages[Number(button.dataset.inspectRun)]);
    } else if (button.hasAttribute("data-inspect")) {
        await openInspector(state.data?.pages[Number(button.dataset.inspect)]);
    } else if (button.hasAttribute("data-stop")) {
        button.disabled = true;
        try {
            await post("/api/stop", {run_id: button.dataset.stop});
            await reloadRuns();
        } catch (error) {
            showError($("crawl-history-error"), error.message);
            button.disabled = false;
        }
    }
});

document.addEventListener("error", event => {
    const image = event.target;
    if (image instanceof HTMLImageElement && image.nextElementSibling?.classList.contains("image-fallback")) {
        image.hidden = true;
        image.nextElementSibling.hidden = false;
    }
}, true);

$("crawl-form").addEventListener("submit", async event => {
    event.preventDefault();
    if (state.pending) return;
    const payload = Object.fromEntries(new FormData(event.currentTarget));
    payload.page_limit = Number(payload.page_limit);
    payload.wait_seconds = Number(payload.wait_seconds);
    state.pending = true;
    $("start-crawl").disabled = true;
    showError($("crawl-error"));
    try {
        const result = await post("/api/runs", payload);
        $("crawl-dialog").close();
        $("crawl-form").reset();
        go("crawls");
        await selectRun(result.run_id);
        await reloadRuns();
    } catch (error) {
        showError($("crawl-error"), error.message);
    } finally {
        state.pending = false;
        $("start-crawl").disabled = false;
    }
});

for (const id of ["crawl-mode", "crawl-sector"]) $(id).addEventListener("change", updateForm);
for (const id of ["sector-filter", "status-filter", "measurement-group"]) $(id).addEventListener("change", renderMeasurements);
$("usable-sites-only").addEventListener("change", event => {
    $("status-filter").value = event.currentTarget.checked ? "ok" : "";
    renderMeasurements();
});
$("page-search").addEventListener("input", renderPages);
$("page-website").addEventListener("change", renderPages);
$("results-search").addEventListener("input", renderMeasurements);
for (const link of document.querySelectorAll("[data-view]")) {
    link.addEventListener("click", event => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        go(link.dataset.view);
    });
}
window.addEventListener("hashchange", () => {
    if (location.hash !== "#main") showPanel(location.hash.slice(1), true);
});

const initialUrl = new URL(location.href);
if (initialUrl.searchParams.has("run")) {
    initialUrl.searchParams.delete("run");
    history.replaceState(null, "", initialUrl);
}
showPanel(location.hash.slice(1));
renderResults();
await reloadRuns();
await loadAggregate();
setInterval(() => { if (state.runs.some(active)) reloadRuns(); }, 1300);
