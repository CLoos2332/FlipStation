"""Safe FlipStation cache and verified duplicate cleanup.

Only regenerable cache/temp files and byte-identical, non-executable duplicate
copies inside the application folder are eligible. User data is always outside
this cleanup boundary and is never modified.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

CACHE_SUFFIXES = {".pyc", ".pyo", ".tmp", ".temp"}
PROTECTED_DIRS = {".git", "venv", ".venv", "FlipStation-backups", "backups", "backup"}
PROTECTED_SUFFIXES = {
    ".db", ".sqlite", ".sqlite3", ".dpapi", ".pem", ".key", ".p12", ".pfx",
    ".json", ".ini", ".cfg", ".conf", ".toml", ".yaml", ".yml", ".env",
    ".py", ".pyw", ".bat", ".cmd", ".ps1", ".sh", ".dll", ".exe", ".ico",
}
REQUIRED_FILES = {
    "flipstation.py", "version.py", "updater.py", "update_helper.py",
    "ebay_client.py", "resale_math.py", "maintenance.py",
    "Run_FlipStation.bat", "Run_FlipStation_Debug.bat", "Create_Desktop_Shortcut.bat",
}
MAX_HASH_BYTES = 50 * 1024 * 1024
MAX_SCAN_FILES = 5000
OLD_VERSION_DIR = re.compile(r"^(?:flipstation[-_ ]?(?:v?\d+\.\d+|old|backup)|old[-_ ]?flipstation)", re.I)


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def _blocked(path: Path, app_dir: Path, data_dir: Path) -> bool:
    try:
        if path.is_symlink() or not _inside(path, app_dir):
            return True
        resolved = path.resolve()
        if _inside(resolved, data_dir):
            return True
        rel = resolved.relative_to(app_dir)
        if any(part in PROTECTED_DIRS or OLD_VERSION_DIR.match(part) or part.startswith(".") for part in rel.parts[:-1]):
            return True
        if path.name.startswith(".") or path.name in REQUIRED_FILES:
            return True
        if path.suffix.lower() in PROTECTED_SUFFIXES:
            return True
        return False
    except (OSError, ValueError):
        return True


def _digest(path: Path) -> str | None:
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_HASH_BYTES:
            return None
        h = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _walk_files(app_dir: Path):
    """Yield up to MAX_SCAN_FILES and report whether the scan was truncated."""
    count = 0
    for current, dirs, files in os.walk(app_dir, topdown=True, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in PROTECTED_DIRS and not OLD_VERSION_DIR.match(d)
                         and not d.startswith(".") and not (Path(current) / d).is_symlink())
        for name in sorted(files):
            count += 1
            if count > MAX_SCAN_FILES:
                return True
            path = Path(current) / name
            if not path.is_symlink() and path.is_file():
                yield path
    return False


def _scan_files(app_dir: Path) -> tuple[list[Path], bool]:
    """Collect bounded candidates and preserve the walker's truncation flag."""
    paths = []
    iterator = _walk_files(app_dir)
    while True:
        try:
            paths.append(next(iterator))
        except StopIteration as stop:
            return paths, bool(stop.value)


def preview_cache_clear(app_dir: Path, data_dir: Path) -> dict:
    """Return a non-mutating summary for the single confirmation dialog."""
    app_dir, data_dir = Path(app_dir).resolve(), Path(data_dir).resolve()
    cache_paths, duplicate_groups = [], {}
    paths, scan_limited = _scan_files(app_dir)
    for path in paths:
        if _blocked(path, app_dir, data_dir):
            # Cache bytecode is safe even though it is inside __pycache__, which
            # is a hidden-style runtime folder excluded from duplicate scanning.
            if path.suffix.lower() not in CACHE_SUFFIXES or not _inside(path, app_dir):
                continue
            try:
                rel = path.resolve().relative_to(app_dir)
                if any(part in PROTECTED_DIRS for part in rel.parts):
                    continue
            except (OSError, ValueError):
                continue
        if path.suffix.lower() in CACHE_SUFFIXES or "__pycache__" in path.parts:
            cache_paths.append(path)
            continue
        if _blocked(path, app_dir, data_dir):
            continue
        value = _digest(path)
        if value:
            duplicate_groups.setdefault(value, []).append(path)
    duplicate_paths = []
    for paths in duplicate_groups.values():
        if len(paths) > 1:
            # Keep the first copy; remove only redundant byte-identical copies.
            duplicate_paths.extend(paths[1:])
    unique = {p.resolve(): p for p in cache_paths + duplicate_paths}
    total_bytes = 0
    for path in unique.values():
        try:
            total_bytes += path.stat().st_size
        except OSError:
            pass
    return {
        "cache_files": len({p.resolve() for p in cache_paths}),
        "duplicate_files": len({p.resolve() for p in duplicate_paths}),
        "files": len(unique),
        "bytes": total_bytes,
        "scan_limited": scan_limited,
    }


def clear_cache(app_dir: Path, data_dir: Path) -> dict:
    """Delete regenerable cache/temp files and redundant verified copies only."""
    app_dir, data_dir = Path(app_dir).resolve(), Path(data_dir).resolve()
    preview = preview_cache_clear(app_dir, data_dir)
    removed, bytes_removed, errors = [], 0, []
    # Cache/temp files, including bytecode in __pycache__, are regenerable.
    paths, _ = _scan_files(app_dir)
    for path in paths:
        try:
            if path.suffix.lower() not in CACHE_SUFFIXES and "__pycache__" not in path.parts:
                continue
            rel = path.resolve().relative_to(app_dir)
            if any(part in PROTECTED_DIRS or OLD_VERSION_DIR.match(part) for part in rel.parts) or path.is_symlink():
                continue
            size = path.stat().st_size
            path.unlink()
            removed.append(str(path))
            bytes_removed += size
        except OSError as exc:
            errors.append(f"{path}: {exc}")
        except ValueError:
            continue

    # Re-scan after cache removal; remove duplicate copies only when another
    # identical, non-protected copy is still present and re-hashes identically.
    groups = {}
    paths, _ = _scan_files(app_dir)
    for path in paths:
        if _blocked(path, app_dir, data_dir):
            continue
        value = _digest(path)
        if value:
            groups.setdefault(value, []).append(path)
    for paths in groups.values():
        if len(paths) < 2:
            continue
        keeper = paths[0]
        keeper_hash = _digest(keeper)
        if not keeper_hash:
            continue
        for candidate in paths[1:]:
            try:
                if _blocked(candidate, app_dir, data_dir):
                    continue
                if _digest(keeper) != keeper_hash or _digest(candidate) != keeper_hash:
                    continue
                size = candidate.stat().st_size
                candidate.unlink()
                removed.append(str(candidate))
                bytes_removed += size
            except OSError as exc:
                errors.append(f"{candidate}: {exc}")

    # Remove empty __pycache__ directories only; never remove other folders.
    for current, dirs, _ in os.walk(app_dir, topdown=False, followlinks=False):
        for name in dirs:
            folder = Path(current) / name
            if name == "__pycache__" and not folder.is_symlink():
                try:
                    folder.rmdir()
                except OSError:
                    pass
    return {
        "removed": removed,
        "removed_count": len(removed),
        "bytes_removed": bytes_removed,
        "errors": errors,
        "preview": preview,
    }
