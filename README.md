# OpenSEO Toolkit

[![Tests](https://github.com/chemtakdp-byte/openseo-toolkit/actions/workflows/tests.yml/badge.svg)](https://github.com/chemtakdp-byte/openseo-toolkit/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

OpenSEO Toolkit is a small, **free and open-source** SEO audit CLI for website owners and developers, including WordPress users. It analyzes server-rendered HTML with Python's standard library. **No API keys or paid services required.**

> **Project status:** Early alpha (v0.2.0). The audits are starting points for manual review—not search-ranking guarantees.

## Features

- Check the document title (excluding SVG icon titles), meta description, H1 headings, HTML language, canonical link and robots meta directives.
- List images without an `alt` attribute (an **empty** `alt=""` is valid for decorative images).
- Distinguish internal and external HTTP(S) links.
- Audit **one page** or crawl up to **25 pages** on the starting hostname.
- Crawl breadth-first, respect `robots.txt`, pause between requests and block redirects to another hostname or port.
- Export machine-readable **JSON**, spreadsheet-friendly **CSV**, or a standalone **HTML report**.
- Run offline tests, including a tiny localhost HTTP server, without external Python dependencies.

## Requirements

Python 3.9 or later. Windows, macOS and Linux are supported wherever Python runs.

## Quick start

Clone the repository:

```bash
git clone https://github.com/chemtakdp-byte/openseo-toolkit.git
cd openseo-toolkit
python openseo.py https://example.com
```

Or optionally install the CLI from the checked-out source (requires a packaging tool such as `pip`):

```bash
python -m pip install .
openseo https://example.com
```

No packages need to be installed to run `python openseo.py` directly.

## Examples

Audit one webpage and save JSON:

```bash
python openseo.py https://example.com --format json --output report.json
```

Crawl up to 10 internal pages and save a shareable HTML report:

```bash
python openseo.py https://example.com --max-pages 10 --delay 1 --format html --output report.html
```

Create a CSV file for Excel, Google Sheets or LibreOffice:

```bash
python openseo.py https://example.com --max-pages 10 --format csv --output report.csv
```

By default, the tool audits **one page** and prints JSON to the terminal. Use `--help` to see all options.

| Option | Purpose | Default |
| --- | --- | --- |
| `--max-pages N` | Crawl up to `N` HTML pages, 1–25 | `1` |
| `--delay S` | Time between crawl page requests (minimum 0.25 s) | `0.5` |
| `--timeout S` | Timeout for each network request (1–30 s) | `15` |
| `--format` | Output type: `json`, `csv`, `html` | `json` |
| `--output` / `-o` | File to save the report | Prints to stdout |

### Reading the reports

- **JSON** keeps detailed data for every URL. A one-page scan returns a page object; a crawl returns a `pages` list and `errors`/`skipped_by_robots` lists.
- **CSV** summarizes each scanned page in one row, with counts of links, missing `alt` attributes and potential issues.
- **HTML** creates a responsive, self-contained report that can be opened locally in a web browser.
- **JSON** also includes the text of each H1 heading to help investigate repeated headings. The HTML report shows these texts in expandable sections.

"Missing" findings are diagnostic hints, not definitive SEO errors. For instance, a `noindex` meta directive or multiple H1 elements can be intentional.

## Responsible crawling

Use this tool **only on websites you own or have permission to audit**. Crawl mode:

- Checks `robots.txt` first; if unavailable due to a server/network error, it stops rather than bypassing the policy. If robots access is forbidden, it skips all crawl pages.
- Stays on the *same hostname and explicit port*; links to other subdomains, ports and cross-host redirects are not followed.
- Limits requested HTML documents to 2 MB, robots files to 500 KB and the crawl to 25 page requests.
- Waits at least 0.25 seconds between page requests (set a larger delay for slow websites).

An explicit **single-page** audit does not consult `robots.txt`; you are responsible for permission. The tool does not execute JavaScript, perform login, follow sitemaps, test links for reachability, or replace a full professional SEO audit. Sites that redirect between `www` and non-`www` hostnames should be audited using their final hostname.

## Run tests

```bash
python -m unittest discover -v
```

GitHub Actions also runs tests on Python 3.10, 3.11, 3.12 and 3.13 after pushes and pull requests.

### Run an audit without installing Python

Repository maintainers can use the [**Manual website audit** workflow](https://github.com/chemtakdp-byte/openseo-toolkit/actions/workflows/site-audit.yml):

1. Select **Run workflow** on the default branch.
2. Enter the public website URL you have permission to audit and choose 5, 10 or 20 pages.
3. After the run finishes, download the **openseo-reports** artifact (HTML, CSV, JSON).

The workflow crawls **once** with a 2-second delay between page requests, generates all three formats from the same crawl, and keeps artifacts for seven days. Since the repository is public, **do not submit private or confidential website data**. This workflow only runs when a maintainer manually starts it; it is not scheduled.

## Contributing

Issues, reproducible bug reports, small improvements, translations and tests are welcome. Please see [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Do not publish credentials or private site data.

## Roadmap

- Smarter internal link coverage and duplicate content detection.
- Optional sitemap import and structured-data checks.
- More accessible HTML reports and expanded tests.
- User feedback and real-world validation before a stable release.

## License

OpenSEO Toolkit is distributed under the [MIT License](LICENSE).
