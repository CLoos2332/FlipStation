"""Detached updater. Validates the package, swaps atomically where possible, and rolls back on failure."""
from __future__ import annotations
import ctypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

MAX_FILES = 2500
MAX_UNCOMPRESSED = 250_000_000
REQUIRED_FILES = {
    "flipstation.py", "version.py", "Run_FlipStation.bat", "update_helper.py",
    "inventory.py", "deal_scoring.py", "feed_matching.py",
}


def wait_for_parent(pid: int) -> None:
    if os.name == "nt":
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x00100000, False, pid)
        if handle:
            try:
                kernel32.WaitForSingleObject(handle, 120000)
            finally:
                kernel32.CloseHandle(handle)
            return
    for _ in range(240):
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.5)


def safe_extract(archive: Path, destination: Path, expected_version: str | None = None) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    with zipfile.ZipFile(archive) as zf:
        infos = zf.infolist()
        if len(infos) > MAX_FILES:
            raise RuntimeError("Update archive contains too many files.")
        if sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:
            raise RuntimeError("Update archive expands beyond the permitted size.")
        roots = set()
        seen_paths = set()
        for item in infos:
            name = item.filename.replace("\\", "/")
            is_dir = item.is_dir() or name.endswith("/")
            clean_name = name.rstrip("/") if is_dir else name
            parts = clean_name.split("/")
            normalized = "/".join(parts).casefold()
            if normalized in seen_paths:
                raise RuntimeError("Update archive contains duplicate file paths.")
            seen_paths.add(normalized)
            reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
            if (not clean_name or clean_name.startswith("/") or
                any(p in ("", ".", "..") or ":" in p or p.endswith((".", " ")) for p in parts) or
                any(p.split(".", 1)[0].upper() in reserved for p in parts)):
                raise RuntimeError("Update archive contains an unsafe path.")
            roots.add(parts[0])
            target = (destination / clean_name).resolve()
            if target != root and root not in target.parents:
                raise RuntimeError("Update archive contains an unsafe path.")
            # Reject links and special filesystem entries; only regular files/directories are valid.
            mode = (item.external_attr >> 16) & 0o170000
            if mode not in (0, 0o100000, 0o040000):
                raise RuntimeError("Update archive contains an unsupported special file.")
            if is_dir and mode == 0o100000:
                raise RuntimeError("Update archive contains an inconsistent directory entry.")
        if roots != {"FlipStation"}:
            raise RuntimeError("Update archive must contain exactly one top-level FlipStation folder.")
        zf.extractall(destination)
    staged = destination / "FlipStation"
    if not staged.is_dir() or not REQUIRED_FILES.issubset({p.name for p in staged.iterdir()}):
        raise RuntimeError("Update archive is missing required FlipStation application files.")
    version_source = (staged / "version.py").read_text(encoding="utf-8")
    match = re.search(r'^VERSION\s*=\s*[\"\']([^\"\']+)[\"\']', version_source, re.MULTILINE)
    if not match:
        raise RuntimeError("Update package has no readable authoritative version.")
    if expected_version and match.group(1) != expected_version:
        raise RuntimeError(f"Release tag says {expected_version}, but package contains {match.group(1)}.")
    return staged


def launch_app(install_dir: Path, log) -> None:
    try:
        subprocess.Popen(["cmd", "/c", "start", "", str(install_dir / "Run_FlipStation.bat")], cwd=str(install_dir), close_fds=True)
    except Exception as exc:
        log(f"Application relaunch failed: {exc}")


def refresh_desktop_shortcut(install_dir: Path, log) -> None:
    """Refresh the user's existing desktop shortcut to the new bundled icon."""
    if os.name != "nt":
        return
    script = install_dir / "Refresh_Desktop_Shortcut.ps1"
    if not script.is_file():
        log("Desktop shortcut refresh skipped: PowerShell helper is missing.")
        return
    try:
        python_exe = Path(sys.executable)
        if python_exe.name.lower() == "python.exe":
            sibling = python_exe.with_name("pythonw.exe")
            if sibling.is_file():
                python_exe = sibling
        completed = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-File", str(script), "-AppDirectory", str(install_dir),
             "-PythonExecutable", str(python_exe)],
            cwd=str(install_dir), capture_output=True, text=True, timeout=30, check=False
        )
        if completed.returncode == 0:
            log("Desktop shortcut refreshed with the current FlipStation icon.")
        else:
            detail = (completed.stderr or completed.stdout or "PowerShell returned an error.").strip()
            log(f"Desktop shortcut refresh failed (application update remains installed): {detail}")
    except Exception as exc:
        log(f"Desktop shortcut refresh failed (application update remains installed): {exc}")


def main() -> int:
    if len(sys.argv) != 5:
        return 2
    archive = Path(sys.argv[1]).resolve()
    install_dir = Path(sys.argv[2]).resolve()
    parent_pid = int(sys.argv[3])
    expected_version = sys.argv[4]
    log_dir = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "FlipStation"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / "update.log"
    def write(message: str) -> None:
        with log.open("a", encoding="utf-8") as f:
            f.write(message.rstrip() + "\n")
    wait_for_parent(parent_pid)
    work = Path(tempfile.mkdtemp(prefix="flipstation-apply-"))
    stage_sibling = install_dir.with_name(install_dir.name + "_new")
    backup = install_dir.with_name(install_dir.name + "_previous")
    old_moved = False
    try:
        extracted = safe_extract(archive, work / "package", expected_version)
        if stage_sibling.exists():
            shutil.rmtree(stage_sibling, ignore_errors=True)
        shutil.copytree(extracted, stage_sibling, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        if backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
        if install_dir.exists():
            install_dir.rename(backup)
            old_moved = True
        stage_sibling.rename(install_dir)
        write(f"Update to {expected_version} applied successfully.")
        refresh_desktop_shortcut(install_dir, write)
    except Exception as exc:
        write(f"Update failed: {exc}")
        if old_moved and backup.exists():
            if install_dir.exists():
                shutil.rmtree(install_dir, ignore_errors=True)
            try:
                backup.rename(install_dir)
                write("Previous application restored.")
            except Exception as rollback_exc:
                write(f"Rollback failed: {rollback_exc}")
        launch_app(install_dir, write)
        return 1
    finally:
        try: archive.unlink(missing_ok=True)
        except Exception: pass
        shutil.rmtree(work, ignore_errors=True)
        if stage_sibling.exists():
            shutil.rmtree(stage_sibling, ignore_errors=True)
    launch_app(install_dir, write)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
