"""GitHub Releases updater with strict version, asset and checksum validation."""
from __future__ import annotations
import hashlib
import json
import os
import re
import tempfile
import urllib.request
import urllib.error
from dataclasses import dataclass
from typing import Optional
from version import VERSION

USER_AGENT = f"FlipStation-Updater/{VERSION}"
TIMEOUT = 25
MAX_ARCHIVE_BYTES = 120_000_000

class NoPublishedReleaseError(RuntimeError):
    """Raised when the repository exists but has no published GitHub Release."""


@dataclass(frozen=True)
class Release:
    version: str
    zip_url: str
    checksum_url: str
    release_url: str


def parse_version(value: str) -> tuple[int, ...]:
    value = value.strip().lower().removeprefix("v")
    if not re.fullmatch(r"\d+(?:\.\d+){1,3}", value):
        raise ValueError(f"Unsupported release version: {value!r}")
    return tuple(int(part) for part in value.split("."))


def is_newer(candidate: str, current: str = VERSION) -> bool:
    a, b = parse_version(candidate), parse_version(current)
    width = max(len(a), len(b))
    return a + (0,) * (width - len(a)) > b + (0,) * (width - len(b))


def _read_url(url: str, max_bytes: int = 2_000_000) -> bytes:
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ValueError("Only HTTPS update URLs are allowed.")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("Update data is unexpectedly large.")
    return data


def check_latest_release(repository: str) -> Optional[Release]:
    repository = repository.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Enter a valid public GitHub repository as owner/repository.")
    api = f"https://api.github.com/repos/{repository}/releases/latest"
    try:
        raw = _read_url(api)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            # GitHub's /releases/latest returns the same 404 for an existing
            # repository with zero releases and for an inaccessible repository.
            # Verify the repository separately before reporting the first case.
            repo_api = f"https://api.github.com/repos/{repository}"
            try:
                _read_url(repo_api)
            except urllib.error.HTTPError as repo_exc:
                if repo_exc.code == 404:
                    raise RuntimeError(
                        f"GitHub could not find or access {repository}. Check the owner/repository setting and make sure it is public."
                    ) from repo_exc
                if repo_exc.code in (403, 429):
                    raise RuntimeError("GitHub temporarily rate-limited the update check. Wait a minute and try again.") from repo_exc
                raise RuntimeError(f"GitHub repository verification returned HTTP {repo_exc.code}.") from repo_exc
            raise NoPublishedReleaseError(
                f"Update channel connected to {repository}. No stable FlipStation release has been published yet. "
                "This is expected for the initial setup. The updater will become active after a versioned release "
                "and its Windows ZIP plus SHA-256 checksum are published."
            ) from exc
        if exc.code == 403 or exc.code == 429:
            raise RuntimeError("GitHub temporarily rate-limited the update check. Wait a minute and try again.") from exc
        raise RuntimeError(f"GitHub update service returned HTTP {exc.code}.") from exc
    payload = json.loads(raw.decode("utf-8"))
    if payload.get("draft") or payload.get("prerelease"):
        raise ValueError("The latest GitHub release must be a published stable release.")
    tag = str(payload.get("tag_name", ""))
    version = tag.removeprefix("v")
    if not is_newer(version):
        return None
    expected_zip = f"FlipStation_v{version}_Windows.zip"
    expected_sum = expected_zip + ".sha256"
    assets = {a.get("name"): a.get("browser_download_url") for a in payload.get("assets", []) if isinstance(a, dict)}
    zip_url, checksum_url = assets.get(expected_zip), assets.get(expected_sum)
    if not zip_url or not checksum_url:
        raise ValueError(f"Release {tag} is missing {expected_zip} or its .sha256 checksum asset.")
    for url in (zip_url, checksum_url):
        if not isinstance(url, str) or not url.startswith("https://"):
            raise ValueError("The release contains an invalid download URL.")
    return Release(version, zip_url, checksum_url, str(payload.get("html_url", "")))


def download_verified_release(release: Release) -> str:
    """Download, verify and stage a release ZIP; return its temporary path."""
    archive = _read_url(release.zip_url, max_bytes=MAX_ARCHIVE_BYTES)
    checksum_text = _read_url(release.checksum_url, max_bytes=4096).decode("ascii", "strict").strip()
    expected = checksum_text.split()[0].lower() if checksum_text else ""
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("Release checksum file is malformed.")
    actual = hashlib.sha256(archive).hexdigest()
    if actual != expected:
        raise ValueError("The downloaded update failed its SHA-256 integrity check. Nothing was installed.")
    fd, path = tempfile.mkstemp(prefix="flipstation-update-", suffix=".zip")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(archive)
        return path
    except Exception:
        try: os.unlink(path)
        except OSError: pass
        raise
