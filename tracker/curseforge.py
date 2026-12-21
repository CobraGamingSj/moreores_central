import json
import re
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings


CURSEFORGE_API = "https://minecraft.curseforge.com/api"
LOADER_NAMES = {
    "fabric": "Fabric",
    "forge": "Forge",
    "neoforge": "NeoForge",
    "quilt": "Quilt",
}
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


def publish_release(version, files, primary=1):
    """Submit a Modrinth release's files to CurseForge for review."""
    token = getattr(settings, "CURSEFORGE_TOKEN", "")
    project_id = getattr(settings, "CURSEFORGE_PROJECT_ID", "")
    if not token or not project_id:
        raise ValueError("Set CURSEFORGE_TOKEN and CURSEFORGE_PROJECT_ID in the server environment first.")
    if not files:
        raise ValueError("CurseForge needs at least one release file.")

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
        "gameVersionNames": game_version_names,
        "releaseType": version.get("version_type", "release"),
        # CurseForge will make it public automatically once its review approves it.
        "isMarkedForManualRelease": False,
    }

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
