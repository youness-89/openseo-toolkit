# OpenSEO Toolkit

A lightweight, open-source command-line SEO auditing tool for websites, including WordPress sites.

## Features

- Inspect page titles and meta descriptions.
- Count H1 headings.
- Identify images without an alt attribute (empty alt attributes are allowed for decorative images).
- List internal and external HTTP(S) links.
- Export structured JSON or HTML reports.
- Extract canonical URL, robots directives and page language.
- No third-party Python dependencies.

## Getting started

Requires Python 3.8 or newer.

```bash
git clone https://github.com/chemtakdp-byte/openseo-toolkit.git
cd openseo-toolkit
python openseo.py https://example.com
```

Save a report:

```bash
python openseo.py https://example.com --output report.json
```

Generate an HTML report:

```bash
python openseo.py https://example.com --format html --output report.html
```

## License

MIT. See [LICENSE](LICENSE).

## Testing

```bash
python -m unittest discover -v
```

## Limitations

This early version audits one page at a time using server-returned HTML. It does not execute JavaScript, verify link status, crawl entire websites, or predict search rankings. Responses larger than 2 MB are rejected. Only audit sites you are authorized to access.

## Roadmap

- Multi-page crawling with rate limits and robots.txt support.
- Improved error handling and SEO checks.
- Richer HTML reports and broader automated test coverage.

## Contributing

Bug reports, reproducible examples, documentation improvements and pull requests are welcome. Open an issue before proposing major changes. Do not include credentials or private website data in reports.

## Project status

Early development. Features listed in the roadmap are not yet implemented.
