"""Small, dependency-free SEO audit tool for publicly accessible HTML pages."""

import argparse
import csv
import io
import json
import time
from collections import deque
from html import escape
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser


USER_AGENT = "OpenSEO-Toolkit/0.2 (+https://github.com/chemtakdp-byte/openseo-toolkit)"
MAX_BYTES = 2_000_000
MAX_ROBOTS_BYTES = 500_000


def normalized_url(url):
    """Keep HTTP(S) URLs only, stripping fragments and normalizing empty paths."""
    parsed = urlsplit(url)
    if (
        parsed.scheme.lower() not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("Expected an HTTP(S) URL without credentials")
    _ = parsed.port  # Validate port before making requests.
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or "/", parsed.query, ""))


def within_scope(candidate, start):
    """Allow the same hostname and explicit port, including HTTP -> HTTPS upgrades."""
    candidate_parts, start_parts = urlsplit(candidate), urlsplit(start)
    return (candidate_parts.hostname == start_parts.hostname and
            candidate_parts.port == start_parts.port)


class Audit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.svg_depth = 0
        self.found_title = False
        self.title_parts = []
        self.description = ""
        self.canonical = ""
        self.robots = ""
        self.lang = ""
        self.h1_count = 0
        self.h1_texts = []
        self.current_h1 = None
        self.images_without_alt = []
        self.links = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "svg":
            self.svg_depth += 1
        elif tag == "title" and self.svg_depth == 0 and not self.found_title:
            self.in_title = True
            self.found_title = True
        elif tag == "html":
            self.lang = attrs.get("lang") or ""
        elif tag == "h1":
            self.h1_count += 1
            self.current_h1 = []
        elif tag == "img" and "alt" not in attrs:
            self.images_without_alt.append(attrs.get("src") or "[missing src]")
        elif tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        elif tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split():
            self.canonical = attrs.get("href") or ""
        elif tag == "meta":
            name = (attrs.get("name") or "").lower()
            if name == "description":
                self.description = attrs.get("content") or ""
            elif name == "robots":
                self.robots = attrs.get("content") or ""

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "svg":
            self.svg_depth = max(0, self.svg_depth - 1)
        elif tag == "h1" and self.current_h1 is not None:
            self.h1_texts.append("".join(self.current_h1).strip()[:200])
            self.current_h1 = None

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if self.current_h1 is not None:
            self.current_h1.append(data)


def audit(html, url):
    """Analyze parsed HTML, without making a network request."""
    parser = Audit()
    parser.feed(html)
    internal, external = set(), set()
    for href in parser.links:
        try:
            link = normalized_url(urljoin(url, href))
        except ValueError:
            continue
        (internal if within_scope(link, url) else external).add(link)

    title = "".join(parser.title_parts).strip()
    issues = []
    if not title:
        issues.append("Missing title")
    if not parser.description.strip():
        issues.append("Missing meta description")
    if parser.h1_count == 0:
        issues.append("Missing H1")
    elif parser.h1_count > 1:
        issues.append("Multiple H1 headings (review manually)")
    if parser.images_without_alt:
        issues.append("Images missing alt attributes")
    if any(part.strip() == "noindex" for part in parser.robots.lower().split(",")):
        issues.append("Page contains a noindex directive (check intent)")

    return {
        "url": url,
        "title": title,
        "meta_description": parser.description,
        "h1_count": parser.h1_count,
        "h1_texts": parser.h1_texts,
        "canonical": parser.canonical,
        "robots": parser.robots,
        "language": parser.lang,
        "images_missing_alt": parser.images_without_alt,
        "internal_links": sorted(internal),
        "external_links": sorted(external),
        "issues": issues,
    }


class SameHostRedirects(HTTPRedirectHandler):
    """Prevent crawling onto an unrelated host through a redirect."""

    def __init__(self, url):
        self.start_url = url

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not within_scope(newurl, self.start_url):
            raise ValueError("Redirect to a different hostname blocked: " + newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download(url, timeout, limit):
    opener = build_opener(SameHostRedirects(url))
    with opener.open(Request(url, headers={"User-Agent": USER_AGENT}), timeout=timeout) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Response exceeds size limit")
        return data, response.headers, response.geturl()


def fetch_html(url, timeout=15):
    """Download up to 2 MB of HTML. Reject cross-host redirects and other content types."""
    url = normalized_url(url)
    data, headers, final_url = _download(url, timeout, MAX_BYTES)
    if headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
        raise ValueError("Expected an HTML page")
    charset = headers.get_content_charset() or "utf-8"
    return data.decode(charset, errors="replace"), normalized_url(final_url)


def robots_policy(start_url, timeout=15):
    """Return a robots.txt checker; fail closed if the policy cannot be loaded."""
    parsed = urlsplit(normalized_url(start_url))
    url = urlunsplit((parsed.scheme, parsed.netloc, "/robots.txt", "", ""))
    try:
        data, _, _ = _download(url, timeout, MAX_ROBOTS_BYTES)
    except HTTPError as exc:
        if exc.code in (404, 410):
            return lambda target: True
        if exc.code in (401, 403):
            return lambda target: False
        raise RuntimeError("Unable to check robots.txt: HTTP " + str(exc.code)) from exc
    except (OSError, ValueError) as exc:
        raise RuntimeError("Unable to check robots.txt: " + str(exc)) from exc
    parser = RobotFileParser(url)
    parser.parse(data.decode("utf-8", errors="replace").splitlines())
    return lambda target: parser.can_fetch(USER_AGENT, target)


def crawl(start_url, max_pages=10, delay=0.5, timeout=15, fetcher=None, allowed=None, sleeper=None):
    """Polite breadth-first crawl, restricted to the starting hostname."""
    if not 1 <= max_pages <= 25:
        raise ValueError("max_pages must be between 1 and 25")
    if delay < 0.25:
        raise ValueError("delay must be at least 0.25 seconds")
    start_url = normalized_url(start_url)
    fetcher = fetcher or fetch_html
    allowed = allowed or robots_policy(start_url, timeout)
    sleeper = sleeper or time.sleep
    pending = deque([start_url])
    seen = set()
    pages, errors, blocked = [], [], []
    attempted = 0

    while pending and attempted < max_pages:
        url = pending.popleft()
        if url in seen:
            continue
        seen.add(url)
        if not allowed(url):
            blocked.append(url)
            continue
        if attempted:
            sleeper(delay)
        attempted += 1
        try:
            html, final_url = fetcher(url, timeout)
            final_url = normalized_url(final_url)
            if not within_scope(final_url, start_url):
                raise ValueError("Page redirected off the starting hostname")
            page = audit(html, final_url)
        except (OSError, RuntimeError, ValueError, UnicodeError, LookupError) as exc:
            errors.append({"url": url, "error": str(exc)})
            continue
        pages.append(page)
        seen.add(final_url)
        for link in page["internal_links"]:
            if within_scope(link, start_url) and link not in seen:
                pending.append(link)

    return {
        "start_url": start_url,
        "pages_audited": len(pages),
        "issues_found": sum(len(page["issues"]) for page in pages),
        "pages": pages,
        "errors": errors,
        "skipped_by_robots": blocked,
    }


def _pages(report):
    return report["pages"] if "pages" in report else [report]


def _csv_safe(value):
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def render_csv(report):
    output = io.StringIO(newline="")
    fields = ("url", "title", "meta_description", "h1_count", "canonical", "robots", "language",
              "images_missing_alt_count", "internal_links_count", "external_links_count", "issues")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for page in _pages(report):
        row = {key: _csv_safe(page.get(key, "")) for key in fields[:7]}
        row.update(images_missing_alt_count=len(page["images_missing_alt"]),
                   internal_links_count=len(page["internal_links"]),
                   external_links_count=len(page["external_links"]),
                   issues=_csv_safe("; ".join(page["issues"])))
        writer.writerow(row)
    return output.getvalue()


def render_html(report):
    pages = _pages(report)
    total_issues = sum(len(page["issues"]) for page in pages)
    rows = []
    for page in pages:
        url, title = escape(page["url"], quote=True), escape(page["title"] or "(no title)")
        items = "".join("<li>" + escape(issue) + "</li>" for issue in page["issues"])
        issues = "<ul>" + items + "</ul>" if items else "<span class='good'>No issues detected</span>"
        if page.get("h1_count", 0) > 1:
            headings = "".join("<li>" + escape(heading) + "</li>" for heading in page.get("h1_texts", []))
            issues += "<details><summary>View H1 headings</summary><ol>" + headings + "</ol></details>"
        rows.append("<tr><td><a href='" + url + "' rel='noopener noreferrer'>" + url +
                    "</a></td><td>" + title + "</td><td>" + issues + "</td></tr>")
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenSEO Toolkit Report</title><style>
body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f5f8fb;color:#102a43}
main{max-width:1100px;margin:32px auto;padding:0 20px}h1{margin-bottom:4px}
.stats{display:flex;gap:16px;flex-wrap:wrap;margin:24px 0}.stat{background:white;padding:20px 28px;border-radius:12px;box-shadow:0 1px 5px #0001}
.stat strong{display:block;font-size:2rem;color:#096b70}table{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden}
th,td{text-align:left;vertical-align:top;padding:16px;border-bottom:1px solid #e2e8f0}th{background:#e9f2f5}
td:first-child{overflow-wrap:anywhere}ul{margin:0;padding-left:20px}li{color:#8a3f11}.good{color:#087f4e}
@media(max-width:650px){table,thead,tbody,tr,th,td{display:block}thead{display:none}td{border-bottom:0;padding:8px 16px}tr{border-bottom:1px solid #ddd;padding:12px 0}}
</style></head><body><main><h1>OpenSEO Toolkit</h1><p>SEO audit report • HTML source analysis</p>
<div class="stats"><div class="stat"><strong>""" + str(len(pages)) + """</strong>Pages analyzed</div>
<div class="stat"><strong>""" + str(total_issues) + """</strong>Potential issues</div></div>
<table><thead><tr><th>URL</th><th>Page title</th><th>Findings</th></tr></thead><tbody>""" + "".join(rows) + """</tbody></table>
<p>Results are indicative; always review SEO findings manually.</p></main></body></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit page-level SEO, optionally crawling internal pages")
    parser.add_argument("url", help="Starting HTTP(S) URL")
    parser.add_argument("-o", "--output", help="Save a report to this path")
    parser.add_argument("--format", choices=("json", "html", "csv"), default="json")
    parser.add_argument("--max-pages", type=int, default=1, metavar="N", help="Crawl up to 25 pages (default: 1)")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds between crawl requests (minimum: 0.25)")
    parser.add_argument("--timeout", type=float, default=15, help="Request timeout in seconds")
    args = parser.parse_args(argv)
    try:
        url = normalized_url(args.url)
        if not 1 <= args.max_pages <= 25:
            parser.error("--max-pages must be between 1 and 25")
        if not 1 <= args.timeout <= 30:
            parser.error("--timeout must be between 1 and 30 seconds")
        if args.max_pages > 1 and args.delay < 0.25:
            parser.error("--delay must be at least 0.25 seconds for a crawl")
        if args.max_pages == 1:
            html, final = fetch_html(url, args.timeout)
            report = audit(html, final)
        else:
            report = crawl(url, args.max_pages, args.delay, args.timeout)
        rendered = {"json": lambda: json.dumps(report, ensure_ascii=False, indent=2),
                    "html": lambda: render_html(report), "csv": lambda: render_csv(report)}[args.format]()
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="") as output:
                output.write(rendered)
        else:
            print(rendered)
    except (OSError, RuntimeError, ValueError, UnicodeError, LookupError) as exc:
        parser.exit(1, "Audit failed: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
