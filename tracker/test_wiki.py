from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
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
        for key in (
            "dc7961e4165e380e765cdb2c0ce852a5",
            "28df5f673cf7b8f832fbb6b8d5703e5b",
            "443dd404f34b362d05e24b97fb29f6ce",
            "170e1bbc04067a9971abb22d4ebc69ea",
        ):
            self.assertContains(response, key)
        self.assertEqual(response.content.count(b"'height': 600"), 4)
        self.assertNotContains(response, "8ce9a6351eab57fd2d8c03af87b3193c")
        self.assertNotContains(response, "7a465c34ca0bc2af175c570b3374de8c")
        self.assertNotContains(response, "f49978770f8b3a685679926e03887894")
        self.assertNotContains(response, "e9dc10e8d159e26723199b74afb1b330")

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

    @patch("tracker.views.get_curseforge_releases", return_value=([], True))
    @patch("tracker.views.get_releases", return_value=([], True))
    def test_release_platforms_load_the_four_300px_units(self, _get_releases, _get_curseforge):
        keys = (
            "8ce9a6351eab57fd2d8c03af87b3193c",
            "7a465c34ca0bc2af175c570b3374de8c",
            "f49978770f8b3a685679926e03887894",
            "e9dc10e8d159e26723199b74afb1b330",
        )
        for platform in ("modrinth", "curseforge"):
            with self.subTest(platform=platform):
                response = self.client.get(reverse("releases"), {"platform": platform})
                self.assertEqual(response.status_code, 200)
                for key in keys:
                    self.assertContains(response, key)
                self.assertEqual(response.content.count(b"'height': 300"), 4)
                self.assertEqual(response.content.count(b"'height': 600"), 4)
                self.assertContains(response, "dc7961e4165e380e765cdb2c0ce852a5")

    def test_authentication_pages_do_not_load_ads(self):
        for route in ("login", "signup"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertNotContains(response, "bauval.org/22/")
        user = get_user_model().objects.create_user(username="wiki-ad-check", password="test-password")
        self.client.force_login(user)
        self.assertNotContains(self.client.get(reverse("profile")), "bauval.org/22/")
