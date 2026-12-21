// Run in the page so visibility and links reflect the rendered document.
const body = document.body;
const ignoredTags = new Set(["SCRIPT", "STYLE", "TEMPLATE", "NOSCRIPT"]);
const mainSelector = "main,[role=main]";
const controls = "a[href],button,input:not([type=hidden]),select,textarea,summary," +
    "[contenteditable]:not([contenteditable=false]),[role~='button'],[role~='link']," +
    "[role~='checkbox'],[role~='radio'],[role~='switch'],[role~='tab']," +
    "[role~='menuitem'],[role~='menuitemcheckbox'],[role~='menuitemradio']," +
    "[role~='combobox'],[role~='listbox'],[role~='option'],[role~='slider']," +
    "[role~='spinbutton'],[role~='textbox'],[role~='searchbox']";
const knownBanners = "#onetrust-banner-sdk,#CybotCookiebotDialog," +
    "#didomi-notice,#usercentrics-root,#cookie-banner,#cookie-consent," +
    "#consent-banner,#cmpbox,#uc-center-container,.cookie-notice";
const boilerplate = "nav,footer,aside,[role=banner],[role=navigation]," +
    "[role=contentinfo],[role=complementary]";
const visibleOptions = {opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true};
const hasArea = rect => rect.width > 0 && rect.height > 0;
const visible = element => element.checkVisibility(visibleOptions) &&
    Array.from(element.getClientRects()).some(hasArea);
const consentWords = /cookie|consent|datenschutz|eväst|küpsis|traceurs/i;
const bannerSelector = knownBanners + ",dialog[open],[role=dialog]";
const banner = Array.from(document.querySelectorAll(bannerSelector))
    .find(element => visible(element) && (element.matches(knownBanners) ||
        consentWords.test(element.innerText || element.getAttribute("aria-label") || "")));
// Some consent widgets render a fixed-position banner inside an open shadow root.
const consentHosts = Array.from(document.querySelectorAll(":defined")).filter(host =>
    host.localName.includes("-") && consentWords.test(host.localName));
const shadowBanner = consentHosts.some(host => {
    if (!host.shadowRoot) return false;
    return Array.from(host.shadowRoot.querySelectorAll(bannerSelector + ",button")).some(element =>
        visible(element) && (element.matches(knownBanners) ||
            /cookie|consent|accept all|reject all|necessary only/i.test(element.innerText)));
});

const language = document.documentElement.lang || "";
let segmenter;
try {
    segmenter = new Intl.Segmenter(language || "en", {granularity: "word"});
} catch (error) {
    segmenter = new Intl.Segmenter("en", {granularity: "word"});
}
const wordCount = text => Array.from(segmenter.segment(text)).filter(word => word.isWordLike).length;
const normalize = text => text.replace(/\s+/g, " ").trim();
const candidates = new Map();
const fallbackText = [];
const preferredLinks = new Set();
const otherLinks = new Set();
let maxDepth = 0;
let visibleElements = 0;
let actionableElements = 0;
let staticTextNodes = 0;
let visibleWords = 0;

// Walk the rendered tree once. The host contributes a level, a ShadowRoot
// does not. Assigned children replace slot fallback and are never walked
// again through their host's light children.
function renderedChildren(element) {
    if (element.shadowRoot) {
        shadow.roots++;
        return element.shadowRoot.childNodes;
    }
    if (element instanceof HTMLSlotElement) {
        const assigned = element.assignedNodes();
        if (assigned.length) return assigned;
    }
    return element.childNodes;
}

const shadow = {roots: 0, visible_elements: 0, visible_words: 0, actionable_elements: 0, static_text_nodes: 0};
const shadowRegions = new Set();
const landmarks = [];
let shadowConsent = false;
if (body) {
    const stack = [[body, 0, {hidden: getComputedStyle(document.documentElement).opacity === "0"}]];
    const range = document.createRange();
    while (stack.length) {
        const [node, depth, parent] = stack.pop();
        if (node.nodeType === Node.ELEMENT_NODE) {
            if (ignoredTags.has(node.tagName)) continue;
            maxDepth = Math.max(maxDepth, depth);
            const style = getComputedStyle(node);
            const inShadow = node.getRootNode() instanceof ShadowRoot;
            const hidden = parent.hidden || style.opacity === "0" || style.contentVisibility === "hidden" ||
                style.display === "none";
            const shown = depth > 0 && !hidden && visible(node);
            const control = node.matches(controls);
            const disabled = parent.disabled || node.matches("[aria-disabled=true],[inert]");
            const main = node.matches(mainSelector) ? node : parent.main;
            const article = node.matches("article") ? node : parent.article;
            const region = main || article;
            const header = node.matches("header") ? node : parent.header;
            const footer = node.matches("footer") ? node : parent.footer;
            const inHeader = node === header ? Boolean(region) :
                (node === region ? false : parent.inHeader);
            const excluded = parent.excluded || node.matches(boilerplate);
            const consent = inShadow && shown && node.matches(bannerSelector) &&
                (node.matches(knownBanners) || consentWords.test(node.innerText || node.getAttribute("aria-label") || ""));
            if (consent) shadowConsent = true;
            const inBanner = parent.inBanner || node === banner || consent;
            let nav = parent.nav;
            if (shown) {
                visibleElements++;
                if (inShadow) shadow.visible_elements++;
                if (control && !node.matches(":disabled") && !disabled) {
                    actionableElements++;
                    if (inShadow) shadow.actionable_elements++;
                }
                if (!inBanner && node.matches("nav,[role~='navigation']")) {
                    const root = node.getRootNode();
                    const labels = (node.getAttribute("aria-labelledby") || "").split(/\s+/)
                        .map(id => root.getElementById(id)?.innerText || "").join(" ");
                    nav = {region: header ? "header" : footer ? "footer" : main ? "main" : "other",
                        label: normalize(labels || node.getAttribute("aria-label") || "").toLowerCase(),
                        links: new Set(), parent: nav};
                    landmarks.push(nav);
                }
                if (!inBanner && node.matches("a[href]")) {
                    const href = node.getAttribute("href");
                    if (URL.canParse(href, document.baseURI)) {
                        const url = new URL(href, document.baseURI);
                        (region && !excluded ? preferredLinks : otherLinks).add(url.href);
                        if (["http:", "https:"].includes(url.protocol)) {
                            for (let n = nav; n; n = n.parent) n.links.add(url.origin + url.pathname + url.hash);
                        }
                    }
                }
            }
            // Carry ancestry through hosts and slots. closest() stops at the
            // shadow boundary and parentElement may be null for direct text.
            const context = {main, article, header, footer, inHeader, excluded, inBanner, nav,
                disabled, control: control || parent.control, hidden, visibility: style.visibility};
            const children = renderedChildren(node);
            for (let i = children.length - 1; i >= 0; i--) {
                const child = children[i];
                if (child.nodeType === Node.ELEMENT_NODE || child.nodeType === Node.TEXT_NODE) {
                    stack.push([child, depth + 1, context]);
                }
            }
        } else {
            if (parent.hidden || parent.visibility !== "visible") continue;
            const text = normalize(node.data);
            if (!text) continue;
            range.selectNodeContents(node);
            if (!Array.from(range.getClientRects()).some(hasArea)) continue;
            const count = wordCount(text);
            const inShadow = node.getRootNode() instanceof ShadowRoot;
            visibleWords += count;
            if (inShadow) shadow.visible_words += count;
            if (!parent.control) {
                staticTextNodes++;
                if (inShadow) shadow.static_text_nodes++;
            }
            if (parent.inBanner || parent.excluded || (parent.header && !parent.inHeader)) continue;
            fallbackText.push(text);
            const region = parent.main || parent.article;
            if (region) {
                if (!candidates.has(region)) candidates.set(region, []);
                candidates.get(region).push(text);
            }
            if (inShadow) {
                shadowRegions.add(region);
                shadowRegions.add(body);
            }
        }
    }
}

const regions = Array.from(candidates.keys());
const main = regions.find(region => region.matches(mainSelector));
const article = regions.filter(region => region.matches("article"))
    .reduce((longest, region) => !longest || candidates.get(region).join(" ").length >
        candidates.get(longest).join(" ").length ? region : longest, null);
const mainText = (candidates.get(main || article) || fallbackText).join(" ");
const source = main ? "main" : article ? "article" : "body";
const mainSource = shadowRegions.has(main || article || body) ? "shadow_" + source : source;
const title = document.title || "";
const markup = document.documentElement.outerHTML;
const navigation = landmarks.map(({region, label, links}) => ({region, label, links: [...links]}));
return {
    final_url: location.href,
    title,
    language,
    content_type: document.contentType,
    consent_banner: Boolean(banner || shadowBanner || shadowConsent),
    consent_host: consentHosts.length > 0,
    challenge: /^(just a moment[.!…]*|access denied|request blocked|attention required!?|robot check|verify (that )?you are human)(\s*\|.*)?$/i.test(title.trim()) ||
        Boolean(document.querySelector("#challenge-form,#cf-challenge-running")) ||
        /^(the url you requested has been blocked|request rejected|.+ - security block)$/i.test(title.trim()) ||
        /^the requested url was rejected\. please consult with your administrator/i.test(mainText) ||
        (!mainText && Array.from(document.querySelectorAll("iframe")).some(frame =>
            /Request unsuccessful\. Incapsula incident ID:/i.test(frame.textContent))) ||
        (Boolean(document.querySelector("#captcha_audio")) && /testing whether you are a human visitor/i.test(mainText)),
    rendered_html: markup,
    main_text: mainText,
    main_text_source: mainSource,
    main_word_count: wordCount(mainText),
    max_dom_depth: body ? maxDepth : null,
    visible_element_count: visibleElements,
    visible_word_count: visibleWords,
    actionable_element_count: actionableElements,
    static_text_node_count: staticTextNodes,
    shadow,
    links: [...new Set([...preferredLinks, ...otherLinks])],
    navigation,
};
