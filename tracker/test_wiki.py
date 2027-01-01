from unittest.mock import patch

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils.html import escape

from .models import WikiPage


GUIDE_SLUGS = (
    "tier-1-gemstones", "gem-purifier", "tier-2-gemstones", "gem-crystallizer",
    "blocks-and-energy", "armor-and-tools", "other-items-and-combat",
    "villagers-loot-and-notifications",
)


class WikiHubTests(TestCase):
    def assert_ad_rails(self, response):
        self.assertContains(response, 'class="ad-rail ad-rail-left"')
        self.assertContains(response, 'class="ad-rail ad-rail-right"')
        self.assertContains(response, "ADSTERRA_LEFT_TOP")
        self.assertContains(response, "ADSTERRA_LEFT_BOTTOM")
        self.assertContains(response, "ADSTERRA_RIGHT_TOP")
        self.assertContains(response, "ADSTERRA_RIGHT_BOTTOM")
        self.assertNotContains(response, "bauval.org/22/")

    def test_overview_and_guides(self):
        overview = self.client.get(reverse("wiki"))
        self.assertContains(overview, "MoreOres+ Wiki Overview")
        self.assertEqual(WikiPage.objects.filter(is_published=True).count(), 8)
        self.assert_ad_rails(overview)
        for slug in GUIDE_SLUGS:
            with self.subTest(slug=slug):
                page = WikiPage.objects.get(slug=slug, is_published=True)
                url = reverse("wiki_detail", args=[slug])
                self.assertTrue(page.summary)
                self.assertNotIn("...", page.summary)
                self.assertContains(overview, url)
                response = self.client.get(url)
                self.assertContains(response, "<title>" + str(escape(page.title)))
                self.assertContains(response, 'name="description" content="' + str(escape(page.summary)) + '"')
                self.assertContains(response, 'rel="canonical" href="' + settings.SITE_URL + url + '"')
                self.assert_ad_rails(response)

    def test_sitemap_and_legacy_redirects(self):
        sitemap = self.client.get(reverse("sitemap"))
        for slug in GUIDE_SLUGS:
            self.assertContains(sitemap, settings.SITE_URL + reverse("wiki_detail", args=[slug]))
        for old, new in (
            ("blocks-and-energy-items", "blocks-and-energy"),
            ("villagers-and-loot", "villagers-loot-and-notifications"),
            ("website-announcements-in-game", "villagers-loot-and-notifications"),
        ):
            self.assertRedirects(self.client.get(reverse("wiki_detail", args=[old])),
                                 reverse("wiki_detail", args=[new]), status_code=301)

    @patch("tracker.views.get_releases", return_value=([], False))
    def test_homepage_feature_links(self, _get_releases):
        response = self.client.get(reverse("home"))
        for slug in ("tier-1-gemstones", "gem-purifier", "gem-crystallizer", "armor-and-tools"):
            self.assertContains(response, reverse("wiki_detail", args=[slug]))

    def test_authentication_pages_do_not_load_ads(self):
        for route in ("login", "signup"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertNotContains(response, "bauval.org/22/")
