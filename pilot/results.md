# Structural capture pilot results

Collected on 19 November 2026 with Chrome 157.0.8103.80. The `baseline` run recorded 26 attempts across the 10 original sites. Twenty-one captures reported `ok`, including one blank loading screen. All five inaccessible seeds remain in the coverage denominator.

## Original cohort coverage

| Sector | Site | Original outcome |
| --- | --- | --- |
| Government | gov.ie | robots.txt returned HTTP 403 |
| Government | Life in Denmark | 5 usable pages |
| Government | NetherlandsWorldwide | 5 usable pages |
| Government | Suomi.fi | 5 usable pages |
| Government | Eesti.ee | 1 HTTP 200 response with a blank loading screen |
| Commerce | IKEA Ireland | 5 usable pages |
| Commerce | Decathlon Ireland | Seed returned HTTP 403 |
| Commerce | bol Netherlands | Seed returned HTTP 403 |
| Commerce | Fnac France | robots.txt returned HTTP 403 |
| Commerce | Zalando Germany | robots.txt request timed out |

A longer capture revealed that Eesti.ee’s original `/eraisik/en/avaleht` seed led to `/en/avaleht-eraisik`. The registry now uses the canonical path. The corrected crawl queried all three layers and captured five pages, including public service pages for marriage and divorce. The original blank response stays in the database.

## Direct-seed follow-up

After removing the `robots.txt` preflight for the bounded pilot, the `direct-seeds` run attempted gov.ie, Fnac France, and Zalando Germany. Each seed itself returned HTTP 403, so the follow-up added zero usable pages. The original run records the preflight outcomes shown above.

## Manual check and repeatability

Compared browser screenshots, rendered markup, and extracted text for a homepage and an interior page in each sector.

| Page | Finding |
| --- | --- |
| NetherlandsWorldwide homepage | The quick links and service topics appeared in the extracted text. |
| NetherlandsWorldwide visa checker | The page title was visible inside a content header. The extractor now keeps headers inside the main content region. |
| IKEA Ireland homepage | The rendered storefront showed a consent overlay supplied by a shadow-DOM widget. |
| IKEA Ireland Offers | The extractor captured the heading and offer text. Browser accessibility data confirmed the consent overlay, and the corrected detector flagged it on all five IKEA pages. |

Repeated Life in Denmark and NetherlandsWorldwide from government and IKEA and Thomann Ireland from commerce. Thomann was the first [reserve storefront](reserve.csv) to yield a usable homepage and interior pages after Coolblue’s robots.txt request and LEGO’s seed were blocked. Thomann provided three repeatable URLs and returned HTTP 429 on two second-hop attempts during reserve discovery. The crawler now ends a site pass on the first HTTP 429 and replays successful captures only.

At the same one-second wait, all five raw structural counts were identical on **10 of 18** paired URLs. Maximum depth and actionable-element count each matched on **17 of 18**. With a three-second wait, the NetherlandsWorldwide visa checker yielded 168 main-text words compared with 134 at one second. Life in Denmark also exposed its consent state more consistently at three seconds. Dynamic content still changed some counts across visits.

## Settings for the next run

- **Five attempted pages per site.** Allow one seed, two first-hop pages, and two second-hop pages. Four original sites filled all three layers. Keep the cap while improving the balance of accessible storefronts.
- **Three seconds after `DOMContentLoaded`.** Use the new CLI default with the existing 20-second timeout. Continue logging effective page state and partial coverage.
- **50 visible main-text words for readability eligibility.** Apply this provisional threshold when implementing readability. It retains 19 of the 20 nonempty pages in the corrected one-second re-captures of the original cohort and excludes the 21-word landing page. Keep structural metrics and the observed word count regardless of readability eligibility. Review body-fallback pages for boilerplate before scoring.

The original commerce cohort yielded usable pages from one of five sites. Use these results to tune collection. A larger comparison needs documented access coverage by sector and page layer before interpreting sector differences.

Local evidence is in `output/pilot/captures.sqlite` and the companion JSONL files. Run IDs include `baseline`, `verified`, `reserve`, `repeat`, `longer-wait`, `canonical-final`, `consent-check`, and `direct-seeds`.
