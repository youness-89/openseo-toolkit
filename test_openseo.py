import unittest
from openseo import audit, render_html
class Tests(unittest.TestCase):
    def test_audit(self):
        r=audit('<title>Demo</title><h1>Hello</h1><img src="a.jpg"><img alt="" src="b.jpg"><a href="/about">About</a><a href="https://other.org">Other</a>','https://example.org')
        self.assertEqual(r['title'],'Demo'); self.assertEqual(r['images_missing_alt'],['a.jpg']); self.assertEqual(r['internal_links'],['https://example.org/about']); self.assertEqual(r['external_links'],['https://other.org']); self.assertIn('Missing meta description',r['issues'])
    def test_metadata(self):
        r=audit('<html lang="en"><link rel="canonical" href="/home"><meta name="robots" content="noindex">','https://example.org')
        self.assertEqual(r['canonical'],'/home')
        self.assertEqual(r['robots'],'noindex')
        self.assertEqual(r['language'],'en')
    def test_html_escape(self):
        self.assertNotIn('<script>',render_html({'title':'<script>'}))
        self.assertIn('&lt;script&gt;',render_html({'title':'<script>'}))
if __name__=='__main__': unittest.main()
