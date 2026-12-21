async ([ruleIds, expectedVersion, expectedUrl]) => {
    const previousAxe = window.axe;
    try {
        if (location.href !== expectedUrl) throw new Error("The page URL changed before the audit.");
        // Prevent the page's module loader from intercepting this local copy of axe.
        (function (define, module, exports) {
            /* AXE_SOURCE */
        })();
        if (window.axe === previousAxe || window.axe?.version !== expectedVersion) {
            throw new Error("The installed axe-core version does not match the project version.");
        }
        const engine = window.axe;
        const summarize = rule => ({
            id: rule.id,
            impact: rule.impact,
            help: rule.help,
            help_url: rule.helpUrl,
            criteria: rule.tags.filter(tag => /^wcag\d{3,4}$/.test(tag)),
            nodes: rule.nodes.map(node => ({target: node.target, impact: node.impact})),
        });
        const results = await engine.run(document, {
            runOnly: {type: "rule", values: ruleIds},
            resultTypes: ["violations", "incomplete", "passes", "inapplicable"],
            iframes: false,
        });
        if (location.href !== expectedUrl) throw new Error("The page URL changed during the audit.");
        return {
            status: "ok",
            version: engine.version,
            violations: results.violations.map(summarize),
            incomplete: results.incomplete.map(summarize),
            passes: results.passes.map(rule => rule.id),
            inapplicable: results.inapplicable.map(rule => rule.id),
        };
    } catch (error) {
        return {status: "error", version: expectedVersion, error: String(error).slice(0, 300)};
    } finally {
        window.axe = previousAxe;
    }
}
