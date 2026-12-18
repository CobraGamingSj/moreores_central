import json
import logging
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache
from django.utils.dateparse import parse_datetime

logger = logging.getLogger(__name__)


def get_releases():
    cached = cache.get("moreores_modrinth_releases")
    if cached is not None:
        return cached, True
    project = getattr(settings, "MODRINTH_PROJECT", "moreores-plus-fabric")
    request = Request(
        f"https://api.modrinth.com/v2/project/{project}/version?include_changelog=true",
        headers={"User-Agent": "MoreOresCentral/1.0 (https://moreores-central.vercel.app)"},
    )
    try:
        with urlopen(request, timeout=8) as response:
            versions = json.load(response)
        releases = []
        for version in versions:
            if version.get("status") != "listed":
                continue
            files = version.get("files", [])
            primary = next((file for file in files if file.get("primary")), files[0] if files else {})
            url = primary.get("url", "")
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname != "cdn.modrinth.com":
                url = ""
            releases.append({
                "name": version.get("name") or version.get("version_number", "Release"),
                "number": version.get("version_number", ""),
                "type": version.get("version_type", "release"),
                "loaders": version.get("loaders", []),
                "game_versions": version.get("game_versions", []),
                "published": parse_datetime(version.get("date_published", "")),
                "changelog": version.get("changelog") or "",
                "download_url": url,
                "page_url": f"https://modrinth.com/mod/{project}/version/{version['id']}",
            })
        releases.sort(key=lambda item: item["published"].isoformat() if item["published"] else "", reverse=True)
        cache.set("moreores_modrinth_releases", releases, 300)
        cache.set("moreores_modrinth_releases_fallback", releases, 86400)
        return releases, True
    except (URLError, OSError, ValueError, KeyError, TypeError):
        logger.warning("Could not fetch Modrinth releases", exc_info=True)
        return cache.get("moreores_modrinth_releases_fallback", []), False
