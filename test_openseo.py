"""Offline and localhost integration tests for OpenSEO Toolkit."""

import csv
import io
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from openseo import (
    audit,
    crawl,
    fetch_html,
    main,
    normalized_url,
    render_csv,
    render_html,
    robots_policy,
)


class AuditTests(unittest.TestCase):
    def test_original_behavior(self):
        report = audit(
            '<title>Demo</title><h1>Hi</h1><img src="a.jpg">'
            '<img alt="" src="b.jpg"><a href="/about">About</a>'
            '<a href="https://other.org">Other</a>',
            "https://example.org",
        )
        self.assertEqual(report["title"], "Demo")
        self.assertEqual(report["images_missing_alt"], ["a.jpg"])
        self.assertEqual(report["internal_links"], ["https://example.org/about"])
        self.assertEqual(report["external_links"], ["https://other.org/"])
        self.assertIn("Missing meta description", report["issues"])

    def test_metadata_and_nested_title_text(self):
        report = audit(
            '<html lang="en"><title>A &amp; B</title><link rel="canonical" href="/home">'
            '<meta name="robots" content="noindex, follow"><meta name="description" content="Hello">'
            '<h1>First</h1><h1>Second</h1>',
            "https://example.org",
        )
        self.assertEqual(report["title"], "A & B")
        self.assertEqual(report["canonical"], "/home")
        self.assertEqual(report["robots"], "noindex, follow")
        self.assertEqual(report["language"], "en")
        self.assertIn("Multiple H1 headings (review manually)", report["issues"])
        self.assertEqual(report["h1_texts"], ["First", "Second"])
        self.assertIn("Page contains a noindex directive (check intent)", report["issues"])

    def test_ignores_non_web_links_and_fragments(self):
        report = audit(
            '<a href="mailto:x@example.com">Mail</a><a href="javascript:alert(1)">JS</a>'
            '<a href="/welcome#top">Here</a><a href="/welcome#bottom">Again</a>',
            "https://example.org/",
        )
        self.assertEqual(report["internal_links"], ["https://example.org/welcome"])

    def test_invalid_urls(self):
        for url in ("ftp://example.org", "https://", "https://user:pass@example.org", "https://example.org:bad"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalized_url(url)

    def test_different_port_is_external(self):
        report = audit('<a href="http://localhost:9001/">Other service</a>', "http://localhost:9000/")
        self.assertEqual(report["internal_links"], [])
        self.assertEqual(report["external_links"], ["http://localhost:9001/"])

    def test_svg_titles_do_not_pollute_document_title(self):
        page = '<head><title>Real SEO Title</title></head><body>' \
               '<svg><title>Search</title></svg><svg><title>Toggle Menu</title></svg></body>'
        report = audit(page, "https://example.org/")
        self.assertEqual(report["title"], "Real SEO Title")


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.page = audit('<title>=HYPERLINK(1)</title><h1>Hi</h1>', "https://example.org/")

    def test_html_escapes_untrusted_page_data(self):
        page = audit('<title><script>alert(1)</script></title>', "https://example.org/")
        page["title"] = '<script>alert(1)</script>'
        rendered = render_html(page)
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertIn("Pages analyzed", rendered)

    def test_csv_has_correct_columns_and_formula_protection(self):
        parsed = list(csv.DictReader(io.StringIO(render_csv(self.page))))
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["title"], "'=HYPERLINK(1)")
        self.assertEqual(parsed[0]["images_missing_alt_count"], "0")

    def test_aggregate_renderers(self):
        aggregate = {"pages": [self.page, self.page], "issues_found": 2}
        self.assertEqual(len(list(csv.DictReader(io.StringIO(render_csv(aggregate))))), 2)
        self.assertIn("2</strong>Pages analyzed", render_html(aggregate))
        self.assertIn("pages", json.dumps(aggregate))


class CrawlTests(unittest.TestCase):
    def test_crawl_limited_to_start_host_and_robots(self):
        pages = {
            "https://example.org/": '<title>Home</title><a href="/second">Two</a>'
            '<a href="/hidden">Hidden</a><a href="https://external.org/">External</a>',
            "https://example.org/second": '<title>Second</title><h1>H1</h1><a href="/">Home</a>',
        }
        fetched, sleeps = [], []

        def fetch(url, timeout):
            fetched.append(url)
            return pages[url], url

        result = crawl(
            "https://example.org", max_pages=5, fetcher=fetch,
            allowed=lambda url: not url.endswith("/hidden"), sleeper=sleeps.append,
        )
        self.assertEqual(result["pages_audited"], 2)
        self.assertEqual(fetched, ["https://example.org/", "https://example.org/second"])
        self.assertEqual(result["skipped_by_robots"], ["https://example.org/hidden"])
        self.assertEqual(sleeps, [0.5])

    def test_failed_page_does_not_stop_other_pages(self):
        def fetch(url, timeout):
            if url.endswith("/bad"):
                raise OSError("Network error")
            return '<a href="/bad">Bad</a><a href="/good">Good</a>', url

        result = crawl("https://example.org/", max_pages=3, fetcher=fetch,
                       allowed=lambda url: True, sleeper=lambda seconds: None)
        self.assertEqual(result["pages_audited"], 2)
        self.assertEqual(result["errors"][0]["url"], "https://example.org/bad")

    def test_rejects_excessive_rate(self):
        with self.assertRaises(ValueError):
            crawl("https://example.org/", delay=0)
        with self.assertRaises(ValueError):
            crawl("https://example.org/", max_pages=26)


class LocalHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/robots.txt":
            data = b"User-agent: *\nDisallow: /private\n"
            content_type, status = "text/plain", 200
        elif self.path == "/":
            data = b'<title>Home</title><h1>Home</h1><a href="/second">Second</a><a href="/private">Private</a>'
            content_type, status = "text/html", 200
        elif self.path == "/second":
            data = b"<title>Second</title><h1>Second</h1>"
            content_type, status = "text/html", 200
        elif self.path == "/private":
            data = b"<title>Private</title>"
            content_type, status = "text/html", 200
        else:
            data = b"{}"
            content_type, status = "application/json", 200
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        pass


class LocalIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_real_http_fetch_and_robots(self):
        html, final = fetch_html(self.base + "/")
        self.assertIn("Home", html)
        self.assertEqual(final, self.base + "/")
        policy = robots_policy(self.base)
        self.assertTrue(policy(self.base + "/second"))
        self.assertFalse(policy(self.base + "/private"))

    def test_real_crawl(self):
        with patch("openseo.time.sleep"):
            result = crawl(self.base, max_pages=5)
        self.assertEqual(result["pages_audited"], 2)
        self.assertEqual(result["skipped_by_robots"], [self.base + "/private"])
        self.assertEqual(result["errors"], [])

    def test_rejects_non_html_response(self):
        with self.assertRaisesRegex(ValueError, "Expected an HTML page"):
            fetch_html(self.base + "/json")

    def test_cli_crawl_csv_output(self):
        buffer = io.StringIO()
        with patch("openseo.time.sleep"), patch("sys.stdout", buffer):
            main([self.base, "--max-pages", "5", "--delay", "0.25", "--format", "csv"])
        rows = list(csv.DictReader(io.StringIO(buffer.getvalue())))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["title"], "Home")


if __name__ == "__main__":
    unittest.main()
