import json
import logging
import uuid
from urllib.error import HTTPError
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache
from django.utils.dateparse import parse_datetime

logger = logging.getLogger(__name__)
SUPPORTED_MOD_LOADERS = ("fabric", "forge", "neoforge", "quilt")


def release_choices():
    cached = cache.get("modrinth_release_choices_v2")
    if cached:
        return cached
    headers = {"User-Agent": "MoreOresCentral/1.0 (https://moreores-central.vercel.app)"}
    def fetch(path):
        with urlopen(Request("https://api.modrinth.com/v2/" + path, headers=headers), timeout=8) as response:
            return json.load(response)
    try:
        games = [v["version"] for v in fetch("tag/game_version")]
        result = (games, SUPPORTED_MOD_LOADERS)
        cache.set("modrinth_release_choices_v2", result, 3600)
        return result
    except (URLError, OSError, ValueError, KeyError):
        return [], []


def publish_release(data, files, primary):
    token = getattr(settings, "MODRINTH_TOKEN", "")
    if not token:
        raise ValueError("Set MODRINTH_TOKEN in the server environment first.")
    project = getattr(settings, "MODRINTH_PROJECT", "moreores-plus-fabric")
    headers = {"User-Agent": "MoreOresCentral/1.0 (https://moreores-central.vercel.app)"}
    with urlopen(Request(f"https://api.modrinth.com/v2/project/{project}", headers=headers), timeout=8) as response:
        project_id = json.load(response)["id"]
    parts = [f"file_{i}" for i in range(len(files))]
    data.update(project_id=project_id, file_parts=parts)
    if parts:
        data["primary_file"] = parts[primary - 1]
    boundary = uuid.uuid4().hex
    chunks = []
    def part(name, content, filename=None):
        disposition = f'Content-Disposition: form-data; name="{name}"'
        if filename:
            filename = filename.replace('"', "_").replace("\r", "_").replace("\n", "_")
            disposition += f'; filename="{filename}"'
        chunks.extend([f"--{boundary}\r\n{disposition}\r\n".encode("utf-8"),
                       b"Content-Type: application/octet-stream\r\n\r\n" if filename else b"Content-Type: application/json\r\n\r\n",
                       content, b"\r\n"])
    part("data", json.dumps(data).encode("utf-8"))
    for name, file in zip(parts, files):
        part(name, file.read(), file.name)
    chunks.append(f"--{boundary}--\r\n".encode())
    headers.update({"Authorization": token, "Content-Type": f"multipart/form-data; boundary={boundary}"})
    request = Request("https://api.modrinth.com/v2/version", data=b"".join(chunks), headers=headers, method="POST")
    try:
        with urlopen(request, timeout=60) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise ValueError(f"Modrinth rejected the upload (HTTP {exc.code}). Check the version fields and project access.") from exc
    cache.delete("moreores_modrinth_releases_v2")
    cache.delete("moreores_modrinth_releases_fallback_v2")
    return result


def get_releases():
    cached = cache.get("moreores_modrinth_releases_v2")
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
            client_side = version.get("client_side", "required")
            server_side = version.get("server_side", "required")
            environment = {
                ("required", "required"): "client_and_server",
                ("required", "unsupported"): "client_only",
                ("required", "optional"): "client_only_server_optional",
                ("optional", "unsupported"): "singleplayer_only",
                ("optional", "required"): "server_only_client_optional",
                ("unsupported", "required"): "server_only",
                ("unsupported", "optional"): "dedicated_server_only",
                ("optional", "optional"): "client_or_server",
            }.get((client_side, server_side), "client_or_server")
            releases.append({
                "id": version.get("id", ""),
                "name": version.get("name") or version.get("version_number", "Release"),
                "number": version.get("version_number", ""),
                "type": version.get("version_type", "release"),
                "loaders": version.get("loaders", []),
                "game_versions": version.get("game_versions", []),
                "environment": environment,
                "published": parse_datetime(version.get("date_published", "")),
                "changelog": version.get("changelog") or "",
                "download_url": url,
                "page_url": f"https://modrinth.com/mod/{project}/version/{version['id']}",
            })
        releases.sort(key=lambda item: item["published"].isoformat() if item["published"] else "", reverse=True)
        cache.set("moreores_modrinth_releases_v2", releases, 300)
        cache.set("moreores_modrinth_releases_fallback_v2", releases, 86400)
        return releases, True
    except (URLError, OSError, ValueError, KeyError, TypeError):
        logger.warning("Could not fetch Modrinth releases", exc_info=True)
        return cache.get("moreores_modrinth_releases_fallback_v2", []), False


def update_release(version_id, data):
    """Update a listed release's metadata on Modrinth."""
    token = getattr(settings, "MODRINTH_TOKEN", "")
    if not token:
        raise ValueError("Set MODRINTH_TOKEN in the server environment first.")
    body = json.dumps(data).encode("utf-8")
    request = Request(
        f"https://api.modrinth.com/v2/version/{version_id}",
        data=body,
        headers={
            "Authorization": token,
            "Content-Type": "application/json",
            "User-Agent": "MoreOresCentral/1.0 (https://moreores-central.vercel.app)",
        },
        method="PATCH",
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response) if response.status != 204 else {}
    except HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", errors="replace").strip()
        suffix = f": {detail}" if detail else ""
        raise ValueError(f"Modrinth rejected the edit (HTTP {exc.code}){suffix}") from exc
    cache.delete("moreores_modrinth_releases_v2")
    cache.delete("moreores_modrinth_releases_fallback_v2")
    return result
