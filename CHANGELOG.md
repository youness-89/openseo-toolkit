# Changelog

## Unreleased

## 0.2.0 - 2026-11-27

### Added

- Breadth-first multi-page crawling (up to 25 pages) with robots.txt checks and request delays.
- CSV output and responsive, self-contained HTML reports.
- Tests for parsing, exports, crawl limits and localhost HTTP requests.
- Installable CLI metadata in `pyproject.toml`.
- Manually triggered GitHub Actions workflow to produce reports for authorized public websites.

### Improved

- Detection of selected SEO metadata and clearer network error handling.
- Exclude SVG icon titles from the page title and record H1 heading texts for easier debugging.
- Basic CSV formula-injection protection for exported page data.
- Documentation for responsible crawling and report formats.

## Initial prototype

- Single-page HTML SEO audit CLI and JSON output.
- Initial unit tests and MIT license.
