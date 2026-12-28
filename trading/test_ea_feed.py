from django.test import SimpleTestCase

from . import headlines


class HeadlineTests(SimpleTestCase):
    def test_parses_dated_items_only(self):
        xml = ("<rss><channel><item><title>FOMC statement</title><pubDate>Mon, 28 Dec 2026 12:00:00 GMT</pubDate></item>"
               "<item><title>No date</title></item></channel></rss>")
        self.assertEqual([title for _, title in headlines.parse(xml)], ["FOMC statement"])
