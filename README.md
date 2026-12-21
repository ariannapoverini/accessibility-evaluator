# Accessibility evaluator

Measure structure, readability, and selected WCAG checks on rendered web pages with Python 3.13, Playwright, and Chrome. The [study protocol](pilot/protocol.md) defines the measures, the [pilot registry](pilot/sites.csv) lists the ten sites, and the [pilot report](pilot/results.md) records coverage and the settings chosen for the next run.

## Setup

Install Chrome and Node.js, then create the environment from the repository root.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
```

Playwright uses the installed Google Chrome browser. Set `CHROME_BINARY` to use a specific Chrome executable.

The pinned Python requirements include the English spaCy model and the pronunciation dictionary. Readability and axe-core run locally once the dependencies are installed.

## Capture one page

Serve the fixture in one terminal.

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory tests/fixtures
```

From another terminal using the same environment, run the capture.

```sh
python -m accessibility_evaluator capture \
  --url http://127.0.0.1:8000/capture.html --run-id fixture \
  --db output/fixture.sqlite
```

The command prints a JSON summary and writes the rendered HTML, visible main text, raw counts, readability results, and live axe-core and navigation evidence to `captures`. The fixture yields a maximum depth of 3, four visible elements, four visible words, one actionable element, and one static text node. Its text is too short for a readability score. The fixed pair of run ID and requested URL identifies the row. Repeating that pair overwrites its outcome. A failed capture writes a status and exits with code 1.

## Shadow DOM coverage

New captures follow open shadow roots, including nested components, when measuring structure and extracting text. The evaluator counts slotted content once where the browser displays it. The whole-page counts include navigation and controls, while the main text for readability excludes navigation and other recognised boilerplate. The two word counts can therefore differ.

The page inspector and CSV report show the number of open roots and the visible elements, words, actionable elements and static text nodes inside those roots. These counts are already included in the totals. A zero means the evaluator checked the page and found none. Missing shadow data means the capture has no such measurement. Closed roots and iframe documents remain outside the structural traversal.

Use a fresh run ID to compare sites under this method. Saved outer HTML omits the contents of shadow roots. Analysing an older run preserves its original counts, so it takes a live capture to update those measurements.

## Probe one page

Use the same local fixture server from the capture example.

```sh
python -m accessibility_evaluator.browser_probe --url http://127.0.0.1:8000/capture.html
```

The probe prints one JSON result with the main response status, detected challenges, and a short text excerpt and structural counts for accessible pages. It uses the same Playwright settings and extractor as the main capture command and exits with code 1 when it cannot capture usable text.

## Test with Firefox

Install Playwright's Firefox build from the activated project environment. Use it for local fixtures or site-owner-approved compatibility tests.

```sh
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/playwright-browsers"
python -m playwright install firefox
python -m accessibility_evaluator.browser_probe --browser firefox --url http://127.0.0.1:8000/capture.html
```

`capture`, `pilot`, and `serve` also accept `--browser firefox`. Install WebKit with `python -m playwright install webkit` in the same environment to use `--browser webkit`. On `serve`, the selection applies to new dashboard crawls. Each engine sends its own browser user agent with the evaluator's crawler identifier. Detection of consent controls inside closed shadow roots is available in Chrome. Firefox and WebKit use the DOM-based consent checks.

## Measure coverage across saved runs

The inventory command checks the 100 websites in [WEBSITES.md](WEBSITES.md), using the registered canonical seed for Eesti.ee. It reads `output/pilot/captures.sqlite` and any additional captures in the specified directory. Use `--source PATH` for another saved database. The default check is offline.

```sh
python -m accessibility_evaluator.inventory --output-dir output/inventory-2026-12-14
```

Each website contributes its most recent qualifying entry page. A qualifying capture has an in-scope HTTP 200 result, rendered HTML, extracted main text, word count, DOM depth, screenshot and successful axe audit. A later failure leaves prior valid evidence eligible. If no capture qualifies, the report shows the latest attempt. Preview-only logs and verification pages are excluded from measured coverage.

Use `--export PATH` to create a new report directory after all sites have an attempt. It contains `index.html`, `results.csv`, `sites.csv`, local screenshots and a separate `captures.sqlite` with the selected records and original run IDs. Open the HTML directly or use `python -m accessibility_evaluator serve --db PATH/captures.sqlite` and select **Results**. Report coverage separately from readability eligibility and metric availability. The selected records can span browsers and dates.

For a new collection, choose a separate output directory. With `--collect`, the command visits only missing entry pages, once per selected browser in that directory. It uses three seconds of render time and a 30-second timeout. Workers run on distinct hosts. Use `--retry-dns` in place of `--collect` for one follow-up to failed name lookups. A DNS follow-up skips sites that returned an HTTP response. Like the bounded pilot, collection starts at the entry page directly.

```sh
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/playwright-browsers"
python -m accessibility_evaluator.inventory --output-dir output/new-inventory --collect --browser firefox
python -m accessibility_evaluator.inventory --output-dir output/new-inventory --export output/new-inventory/report
```

## Pilot and repeats

```sh
python -m accessibility_evaluator pilot --run-id baseline \
  --db output/pilot.sqlite --screenshots output/baseline-images

python -m accessibility_evaluator pilot --run-id repeat --repeat-from baseline \
  --site lifeindenmark --site ikea-ie --db output/pilot.sqlite
```

The pilot starts at the registered seed and schedules at most five page attempts per site. The default wait is three seconds after `DOMContentLoaded`. Use `--wait` to adjust it and `--timeout` to change the 20-second navigation and script timeouts. The pilot prints one JSON object per attempted page, including skipped or failed attempts. Use each row’s `status` to assess coverage. Use a fresh run ID for a separate crawl and `--repeat-from` to revisit the URLs successfully captured in an earlier run.

## Score previously saved text

```sh
python -m accessibility_evaluator backfill-readability --db output/pilot/captures.sqlite
```

This reads the saved text and adds readability results in place. Supply `--run-id` to limit the backfill to one run, or `--force` to recompute existing readability records. A fresh browser capture supplies axe-core and navigation evidence for pages saved before those collectors were added.

## Analyse a study run

```sh
python -m accessibility_evaluator analyse --run-id baseline \
  --db output/pilot/captures.sqlite --output-dir output/analysis/baseline
```

- `pages.csv` contains the original page attempts, structural counts, readability scores and audit summaries.
- `sites.csv` contains one row per website, page and metric coverage, website medians, and the Cognitive Efficiency Score for sites with complete data.
- `statistics.json` records website-level Mann–Whitney U and Spearman tests, sample sizes, effect estimates, settings, and context from the published AMEEW benchmark.
- `navigation.json` contains the comparable landmark pairs and link orders behind the consistent navigation flags.

Use a fixed study run and pass `--registry PATH` for custom site labels. The [measurement protocol](pilot/protocol.md#readability-wcag-and-study-analysis) documents eligibility, score direction, statistical methods, and missing evidence.

## View a saved run

```sh
python -m accessibility_evaluator report --run-id baseline \
  --db output/pilot/captures.sqlite --output-dir output/reports/baseline
```

Open the generated `index.html` in a browser. The report shows coverage by sector, filters by site and status, and expandable capture details with metrics, extracted text, and available screenshots. `results.csv` has one row per capture and includes the raw counts used in each ratio. Keep the report, CSV, and `screenshots` directory together when moving the export.

The report reads the saved database and uses the pilot, reserve, and retired registries for sector labels. Use `--registry PATH` for a custom site registry. Every report covers one run ID.

## Extend a saved sample to ten distinct pages per website

The expansion tool uses a page index with the host, source database, original run, timestamp, depth, entry flag and requested and final URLs. It validates each record against the source database. This example rebuilds the December sample offline using the reviewed index and the saved collection. Use a fresh export directory on each run.

```sh
python -m accessibility_evaluator.expand \
  --index output/ten-pages-2026-12-14/reviewed-index.csv \
  --output output/ten-pages-2026-12-14 \
  --export output/ten-pages-2026-12-14/rebuilt
```

For a new collection, use a separate output directory and add `--collect`. Collection checks the host's crawler rules and follows public links within the registered scope. It skips sites already recorded in the progress log unless explicitly selected with `--host`. Use `--prefer-info` to prioritize information and support pages. The original databases and screenshots stay in place.

The export includes a coverage summary, individual page evidence, source run IDs, collection attempts and a self-contained database. Use run ID `combined` with that database. The site counts combine dates and browser engines. Each site contributes up to ten pages after excluding repeated URLs, identical normalized main text and canonical aliases with matching titles.

## Use the local dashboard

From the project root with the virtual environment active, run:

```sh
python -m accessibility_evaluator serve
```

Open [the local dashboard](http://127.0.0.1:8765/) for the saved pilot results. Use **New crawl** to enter a website URL, run the pilot registry, or select sites by sector from the study inventory. The crawl runs in the background and saves each attempted page as it finishes. **Crawls** shows progress and lets you stop before the next page starts.

**Results** shows one row per website and exports that summary as CSV. For each website, it uses the crawl with the most usable pages, breaking ties by the time of that crawl's first capture for the website. A usable page has a successful capture and extracted main text. Use **Only sites with usable pages** in Results or a saved report to limit the view to sites with a usable capture. Coverage includes all attempts from the selected crawl for each site. Overall medians give equal weight to each website with a recorded median.

Use **Measures** to switch between structural metrics, readability, WCAG audit summaries, and the Cognitive Efficiency Score. The sector chart compares public e-government and private e-commerce sites for the selected measures and filters. Each metric shows the median of website values and the number of sites with a value. **Captured pages** shows evidence for those same results, including screenshots, extracted text, audit rule results, raw counts, and saved HTML. Open **Crawls** to see individual runs, including their progress, measurements, and CSV exports.

The server binds to this computer and defaults to `output/pilot/captures.sqlite`. Use `--db PATH` to work with another SQLite file or `--port` to change the local port.

Run `python -m unittest discover -s tests -v` to verify captures against the local fixture server and check the report export. The capture tests use Chrome and require loopback connections.
