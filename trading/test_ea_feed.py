from django.test import SimpleTestCase

from . import headlines


class HeadlineTests(SimpleTestCase):
    def test_parses_dated_items_only(self):
        xml = ("<rss><channel><item><title>FOMC statement</title><pubDate>Mon, 28 Dec 2026 12:00:00 GMT</pubDate></item>"
               "<item><title>No date</title></item></channel></rss>")
        self.assertEqual([title for _, title, _ in headlines.parse(xml)], ["FOMC statement"])

    def test_impact_and_word_matching(self):
        self.assertEqual(headlines.impact("FOMC rate decision due"), "H")
        self.assertEqual(headlines.impact("Schnabel: Interview"), "M")
        self.assertEqual(headlines.impact("Software award announced"), "L")  # "war" inside a word

    def test_events_route_exists(self):
        from django.urls import reverse
        self.assertTrue(reverse("api:events").endswith("/events"))
