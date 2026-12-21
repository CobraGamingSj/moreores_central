import json
import logging
import re
import uuid
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache
from django.utils.dateparse import parse_datetime


CURSEFORGE_API = "https://minecraft.curseforge.com/api"
CURSEFORGE_V1_API = "https://api.curseforge.com/v1"
logger = logging.getLogger(__name__)
LOADER_NAMES = {
    "fabric": "Fabric",
    "forge": "Forge",
    "neoforge": "NeoForge",
    "quilt": "Quilt",
}


class _ChangelogText(HTMLParser):
    """Convert CurseForge changelog HTML to Markdown while preserving structure."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.lists = []
        self.links = []

    def _newline(self, count=1):
        trailing = 0
        if self.parts:
            trailing = len(self.parts[-1]) - len(self.parts[-1].rstrip("\n"))
        if trailing < count:
            self.parts.append("\n" * (count - trailing))

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._newline(2)
            self.parts.append("#" * int(tag[1]) + " ")
        elif tag in {"p", "div"}:
            self._newline(2)
        elif tag == "blockquote":
            self._newline(2)
            self.parts.append("> ")
        elif tag in {"ul", "ol"}:
            self._newline()
            self.lists.append({"tag": tag, "count": 0})
        elif tag == "li":
            self._newline()
            depth = max(0, len(self.lists) - 1)
            if self.lists and self.lists[-1]["tag"] == "ol":
                self.lists[-1]["count"] += 1
                marker = f"{self.lists[-1]['count']}. "
            else:
                marker = "- "
            self.parts.append("  " * depth + marker)
        elif tag in {"strong", "b"}:
            self.parts.append("**")
        elif tag in {"em", "i"}:
            self.parts.append("*")
        elif tag == "code":
            self.parts.append("`")
        elif tag == "a":
            href = dict(attrs).get("href", "")
            self.links.append(href)
            if href:
                self.parts.append("[")
        elif tag == "br":
            self.parts.append("  \n")
        elif tag == "hr":
            self._newline(2)
            self.parts.append("---\n\n")

    def handle_endtag(self, tag):
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "blockquote"}:
            self._newline(2)
        elif tag == "li":
            self._newline()
        elif tag in {"ul", "ol"}:
            if self.lists and self.lists[-1]["tag"] == tag:
                self.lists.pop()
            self._newline(2)
        elif tag in {"strong", "b"}:
            self.parts.append("**")
        elif tag in {"em", "i"}:
            self.parts.append("*")
        elif tag == "code":
            self.parts.append("`")
        elif tag == "a" and self.links:
            href = self.links.pop()
            if href:
                safe_markdown_url = href.replace(" ", "%20").replace("(", "%28").replace(")", "%29")
                self.parts.append(f"]({safe_markdown_url})")

    def handle_data(self, data):
        self.parts.append(data)

    def text(self):
        lines = []
        for raw_line in "".join(self.parts).replace("\r", "").split("\n"):
            if not raw_line.strip():
                if lines and lines[-1]:
                    lines.append("")
                continue
            list_prefix = re.match(r"^(\s*(?:[-*+]\s+|\d+\.\s+))(.*)$", raw_line)
            if list_prefix:
                prefix = list_prefix.group(1)
                content = " ".join(list_prefix.group(2).split())
                lines.append(prefix + content)
            else:
                lines.append(" ".join(raw_line.split()))
        while lines and not lines[-1]:
            lines.pop()
        return "\n".join(lines)


def _public_api_headers():
    api_key = getattr(settings, "CURSEFORGE_API_KEY", "") or getattr(settings, "CURSEFORGE_TOKEN", "")
    if not api_key:
        raise ValueError("Set CURSEFORGE_API_KEY in the server environment to load CurseForge releases.")
    return {
        "Accept": "application/json",
        "x-api-key": api_key,
        "User-Agent": "MoreOresCentral/1.0 (https://moreores-central.vercel.app)",
    }


def _curseforge_projects():
    return (
        (str(getattr(settings, "CURSEFORGE_PROJECT_ID", "1034891")), "Fabric", "moreores-plus-fabric"),
        (str(getattr(settings, "CURSEFORGE_NEOFORGE_PROJECT_ID", "1815041")), "NeoForge", "moreores-plus-neoforge"),
    )


def get_releases():
    """Return recent files from the Fabric and NeoForge CurseForge projects."""
    project_key = "_".join(project_id for project_id, _, _ in _curseforge_projects())
    cache_key = f"moreores_curseforge_releases_v1_{project_key}"
    fallback_key = f"{cache_key}_fallback"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached, True
    try:
        headers = _public_api_headers()
        releases = []
        for project_id, loader, slug in _curseforge_projects():
            if not project_id:
                continue
            index = 0
            page_size = 50
            while index < 10000:
                query = urlencode({"index": index, "pageSize": page_size})
                request = Request(f"{CURSEFORGE_V1_API}/mods/{project_id}/files?{query}", headers=headers)
                with urlopen(request, timeout=12) as response:
                    result = json.load(response)
                data = result.get("data", []) if isinstance(result, dict) else []
                for item in data:
                    file_id = item.get("id")
                    if not file_id:
                        continue
                    display_name = str(item.get("displayName") or item.get("fileName") or "Release").strip()
                    number = _version_number_from_display_name(display_name)
                    game_versions = [
                        value for value in item.get("gameVersions", [])
                        if re.match(r"^(?:1\.\d+(?:\.\d+)?|26\.\d+(?:\.\d+)?)$", str(value))
                    ]
                    release_type = item.get("releaseType", 1)
                    release_type = {1: "release", 2: "beta", 3: "alpha"}.get(release_type, "release")
                    releases.append({
                        "id": str(file_id),
                        "project_id": project_id,
                        "project_slug": slug,
                        "name": display_name,
                        "number": number,
                        "type": release_type,
                        "loaders": [loader],
                        "game_versions": game_versions,
                        "published": parse_datetime(str(item.get("fileDate") or "")),
                        "changelog": "",
                        "download_url": item.get("downloadUrl") or "",
                        "page_url": f"https://www.curseforge.com/minecraft/mc-mods/{slug}/files/{file_id}",
                        "platform": "curseforge",
                    })
                pagination = result.get("pagination", {}) if isinstance(result, dict) else {}
                total = pagination.get("totalCount")
                if len(data) < page_size or (total is not None and index + len(data) >= int(total)):
                    break
                index += len(data)
        releases.sort(key=lambda item: item["published"].isoformat() if item["published"] else "", reverse=True)
        cache.set(cache_key, releases, 300)
        cache.set(fallback_key, releases, 86400)
        return releases, True
    except (HTTPError, OSError, ValueError, KeyError, TypeError):
        logger.warning("Could not fetch CurseForge releases", exc_info=True)
        return cache.get(fallback_key, []), False


def get_file_download_url(project_id, file_id):
    """Fetch and cache a CurseForge file's direct download URL when the listing omits it."""
    cache_key = f"moreores_curseforge_download_url_v1_{project_id}_{file_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    try:
        request = Request(
            f"{CURSEFORGE_V1_API}/mods/{project_id}/files/{file_id}/download-url",
            headers=_public_api_headers(),
        )
        with urlopen(request, timeout=8) as response:
            result = json.load(response)
        value = result.get("data", "") if isinstance(result, dict) else ""
        download_url = value if isinstance(value, str) else ""
        cache.set(cache_key, download_url, 300)
        return download_url
    except (HTTPError, OSError, ValueError, KeyError, TypeError):
        logger.info("Could not fetch CurseForge download URL for %s/%s", project_id, file_id)
        cache.set(cache_key, "", 60)
        return ""


def _version_number_from_display_name(display_name):
    value = re.sub(r"^.*?\bv?([0-9]+(?:\.[0-9]+)*(?:[-+][A-Za-z0-9.+_-]+)?)\b.*$", r"\1", display_name, count=1)
    return value if value != display_name else display_name


def get_release_changelog(project_id, file_id):
    """Fetch one file's changelog on demand and cache it separately from file listings."""
    # Bump the key because v2 preserves HTML structure as Markdown instead of
    # caching the previous plain-text conversion.
    cache_key = f"moreores_curseforge_changelog_v2_{project_id}_{file_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    try:
        request = Request(
            f"{CURSEFORGE_V1_API}/mods/{project_id}/files/{file_id}/changelog",
            headers=_public_api_headers(),
        )
        with urlopen(request, timeout=8) as response:
            result = json.load(response)
        raw = result.get("data", "") if isinstance(result, dict) else ""
        parser = _ChangelogText()
        parser.feed(str(raw or ""))
        changelog = parser.text()
        cache.set(cache_key, changelog, 3600)
        return changelog
    except (HTTPError, OSError, ValueError, KeyError, TypeError):
        logger.info("Could not fetch CurseForge changelog for %s/%s", project_id, file_id)
        cache.set(cache_key, "", 300)
        return ""
ENVIRONMENT_NAMES = {
    "client_and_server": ("Client", "Server"),
    "client_only": ("Client",),
    "client_only_server_optional": ("Client", "Server"),
    "singleplayer_only": ("Client",),
    "server_only": ("Server",),
    "server_only_client_optional": ("Client", "Server"),
    "dedicated_server_only": ("Server",),
    "client_or_server": ("Client", "Server"),
    "client_or_server_prefers_both": ("Client", "Server"),
}


def required_java_version(game_version):
    """Return the minimum Java version required by a Minecraft version."""
    value = str(game_version).strip().lower()
    # Mojang's year-based versions (26.1 and later) use Java 25.
    if re.match(r"^26\.", value):
        return 25

    match = re.match(r"^1\.(\d+)(?:\.(\d+))?", value)
    if not match:
        return None
    minor = int(match.group(1))
    patch = int(match.group(2) or 0)
    if minor > 21 or minor == 21 or (minor == 20 and patch >= 5):
        return 21
    if minor >= 18:
        return 17
    if minor == 17:
        return 16
    return 8


def is_configured():
    return bool(
        getattr(settings, "CURSEFORGE_TOKEN", "")
        and getattr(settings, "CURSEFORGE_PROJECT_ID", "")
    )


def _multipart(metadata, uploaded_file):
    boundary = uuid.uuid4().hex
    filename = uploaded_file.name.replace('"', "_").replace("\r", "_").replace("\n", "_")
    chunks = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"metadata\"\r\n"
        "Content-Type: application/json\r\n\r\n".encode("utf-8"),
        json.dumps(metadata).encode("utf-8"),
        f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        "Content-Type: application/octet-stream\r\n\r\n".encode("utf-8"),
    ]
    uploaded_file.seek(0)
    chunks.extend([uploaded_file.read(), f"\r\n--{boundary}--\r\n".encode("utf-8")])
    return boundary, b"".join(chunks)


def _request_headers():
    token = getattr(settings, "CURSEFORGE_TOKEN", "")
    if not token:
        raise ValueError("Set CURSEFORGE_TOKEN in the server environment first.")
    return {
        "X-Api-Token": token,
        "User-Agent": "MoreOresCentral/1.0 (https://moreores-central.vercel.app)",
    }


def _file_metadata(version, include_file_id=None, include_game_versions=True):
    version_number = str(version["version_number"]).strip()
    clean_version = version_number[1:] if version_number.lower().startswith("v") else version_number
    base_name = str(version.get("name") or f"{settings.MODRINTH_DISPLAY_NAME} {version_number}").strip()
    if clean_version in base_name:
        version_offset = base_name.find(clean_version)
        already_prefixed = version_offset > 0 and base_name[version_offset - 1].lower() == "v"
        display_name = base_name if already_prefixed else base_name.replace(clean_version, f"v{clean_version}", 1)
    elif version_number in base_name:
        display_name = base_name
    else:
        display_name = f"{base_name} v{clean_version}"

    selected_game_versions = [str(value) for value in version.get("game_versions", [])]
    java_versions = [required_java_version(value) for value in selected_game_versions]
    required_java = max((value for value in java_versions if value is not None), default=None)
    game_version_names = list(dict.fromkeys(
        selected_game_versions
        + ([f"Java {required_java}"] if required_java is not None else [])
        + [LOADER_NAMES[value] for value in version.get("loaders", []) if value in LOADER_NAMES]
        + list(ENVIRONMENT_NAMES.get(version.get("environment"), ()))
    ))
    metadata = {
        "changelog": version.get("changelog", ""),
        "changelogType": "markdown",
        "displayName": display_name,
        "releaseType": version.get("version_type", "release"),
    }
    if include_game_versions:
        metadata["gameVersionNames"] = game_version_names
    if include_file_id is not None:
        metadata["fileID"] = int(include_file_id)
    return display_name, metadata


def find_release_file_ids(version):
    """Find existing CurseForge files by their exact version display name."""
    project_id = getattr(settings, "CURSEFORGE_PROJECT_ID", "")
    if not project_id or not getattr(settings, "CURSEFORGE_TOKEN", ""):
        raise ValueError("CurseForge is not configured for release edits.")
    display_name, _ = _file_metadata(version)
    token = getattr(settings, "CURSEFORGE_API_KEY", "") or getattr(settings, "CURSEFORGE_TOKEN", "")
    headers = {
        "Accept": "application/json",
        "x-api-key": token,
        "User-Agent": "MoreOresCentral/1.0 (https://moreores-central.vercel.app)",
    }
    matches = []
    index = 0
    page_size = 50
    while index < 5000:
        query = urlencode({"index": index, "pageSize": page_size})
        request = Request(f"https://api.curseforge.com/v1/mods/{project_id}/files?{query}", headers=headers)
        with urlopen(request, timeout=20) as response:
            result = json.load(response)
        data = result.get("data", []) if isinstance(result, dict) else []
        for item in data:
            if str(item.get("displayName", "")).strip().casefold() == display_name.casefold():
                matches.append(int(item["id"]))
        pagination = result.get("pagination", {}) if isinstance(result, dict) else {}
        total = pagination.get("totalCount")
        if len(data) < page_size or (total is not None and index + len(data) >= int(total)):
            break
        index += len(data)
    return matches


def update_release_file(file_id, version, include_game_versions=True):
    """Update an existing CurseForge file's metadata without replacing the jar."""
    project_id = getattr(settings, "CURSEFORGE_PROJECT_ID", "")
    if not project_id:
        raise ValueError("Set CURSEFORGE_PROJECT_ID in the server environment first.")
    _, metadata = _file_metadata(
        version,
        include_file_id=file_id,
        include_game_versions=include_game_versions,
    )
    boundary = uuid.uuid4().hex
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"metadata\"\r\n"
        "Content-Type: application/json\r\n\r\n"
    ).encode("utf-8") + json.dumps(metadata).encode("utf-8") + f"\r\n--{boundary}--\r\n".encode("utf-8")
    headers = _request_headers()
    headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    request = Request(
        f"{CURSEFORGE_API}/projects/{project_id}/update-file",
        data=body,
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", errors="replace").strip()
        suffix = f": {detail}" if detail else ""
        raise ValueError(f"CurseForge rejected the edit for file {file_id} (HTTP {exc.code}){suffix}") from exc


def publish_release(version, files, primary=1):
    """Submit a Modrinth release's files to CurseForge for review."""
    token = getattr(settings, "CURSEFORGE_TOKEN", "")
    project_id = getattr(settings, "CURSEFORGE_PROJECT_ID", "")
    if not token or not project_id:
        raise ValueError("Set CURSEFORGE_TOKEN and CURSEFORGE_PROJECT_ID in the server environment first.")
    if not files:
        raise ValueError("CurseForge needs at least one release file.")

    _, metadata = _file_metadata(version)
    # CurseForge will make it public automatically once its review approves it.
    metadata["isMarkedForManualRelease"] = False

    ordered_files = list(files)
    if 1 <= primary <= len(ordered_files):
        ordered_files.insert(0, ordered_files.pop(primary - 1))

    headers = {
        "X-Api-Token": token,
        "User-Agent": "MoreOresCentral/1.0 (https://moreores-central.vercel.app)",
    }
    project_url = f"{CURSEFORGE_API}/projects/{project_id}/upload-file"
    uploaded = []
    parent_id = None
    for uploaded_file in ordered_files:
        file_metadata = dict(metadata)
        if parent_id is not None:
            # Additional JARs are grouped under the primary file and inherit its game tags.
            file_metadata.pop("gameVersionNames", None)
            file_metadata["parentFileID"] = parent_id
        boundary, body = _multipart(file_metadata, uploaded_file)
        request_headers = dict(headers, **{"Content-Type": f"multipart/form-data; boundary={boundary}"})
        request = Request(project_url, data=body, headers=request_headers, method="POST")
        try:
            with urlopen(request, timeout=90) as response:
                result = json.load(response)
        except HTTPError as exc:
            detail = exc.read(1000).decode("utf-8", errors="replace").strip()
            suffix = f": {detail}" if detail else ""
            if uploaded:
                earlier = ", ".join(f"{entry['name']} (ID {entry['id']})" for entry in uploaded)
                suffix += f". Earlier CurseForge upload(s) succeeded: {earlier}. Check the project before retrying."
            raise ValueError(
                f"CurseForge rejected {uploaded_file.name} (HTTP {exc.code}){suffix}"
            ) from exc
        file_id = result.get("id") if isinstance(result, dict) else None
        if not file_id:
            raise ValueError(f"CurseForge returned an invalid upload response for {uploaded_file.name}.")
        parent_id = parent_id or file_id
        uploaded.append({"id": file_id, "name": uploaded_file.name})
    return uploaded
