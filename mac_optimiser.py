#!/usr/bin/env python3
"""
Mac Optimiser - Storage, memory & performance suggestions.
Run with: sudo python3 mac_optimiser.py
Performs all possible checks and suggests removals category-wise (matching Mac Storage).
"""

from __future__ import annotations

import os
import sys
import subprocess
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_dir_size(path: Path, follow_symlinks: bool = False) -> int:
    """Return total size in bytes of directory (skip inaccessible)."""
    total = 0
    try:
        for entry in path.rglob("*"):
            try:
                if entry.is_symlink() and not follow_symlinks:
                    continue
                if entry.is_file():
                    total += entry.stat().st_size
            except (OSError, PermissionError):
                continue
    except (OSError, PermissionError):
        pass
    return total


def get_path_size(path: Path) -> int:
    """Return size of file or directory."""
    try:
        if path.is_file():
            return path.stat().st_size
        if path.is_dir():
            return get_dir_size(path)
    except (OSError, PermissionError):
        pass
    return 0


def format_size(n: int) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


def safe_iterdir(path: Path):
    """Yield path entries; skip broken symlinks and permission errors."""
    try:
        for p in path.iterdir():
            yield p
    except (OSError, PermissionError):
        pass


def is_sudo() -> bool:
    return os.geteuid() == 0


@dataclass
class Suggestion:
    path: str
    size_bytes: int
    reason: str = ""
    needs_sudo: bool = False


@dataclass
class CategoryResult:
    name: str
    description: str
    items: list[Suggestion] = field(default_factory=list)
    total_bytes: int = 0

    def add(self, path: str | Path, size_bytes: int, reason: str = "", needs_sudo: bool = False):
        path_str = str(path) if isinstance(path, Path) else path
        self.items.append(Suggestion(path=path_str, size_bytes=size_bytes, reason=reason, needs_sudo=needs_sudo))
        self.total_bytes += size_bytes


# ---------------------------------------------------------------------------
# Scanners (all possible checks)
# ---------------------------------------------------------------------------

def scan_user_caches(home: Path, results: dict[str, CategoryResult]) -> None:
    """System Data: User caches (~/Library/Caches)."""
    cat = results["System Data"]
    caches = home / "Library" / "Caches"
    if not caches.is_dir():
        return
    for entry in safe_iterdir(caches):
        if entry.name.startswith("."):
            continue
        size = get_path_size(entry)
        if size > 0:
            cat.add(entry, size, "App/user cache – safe to remove; app will recreate if needed")


def scan_system_caches(results: dict[str, CategoryResult]) -> None:
    """System Data: /Library/Caches (requires sudo)."""
    cat = results["System Data"]
    caches = Path("/Library/Caches")
    if not caches.is_dir():
        return
    for entry in safe_iterdir(caches):
        if entry.name.startswith("."):
            continue
        try:
            size = get_path_size(entry)
            if size > 0:
                cat.add(entry, size, "System cache – safe to remove", needs_sudo=True)
        except (OSError, PermissionError):
            pass


def scan_user_logs(home: Path, results: dict[str, CategoryResult]) -> None:
    """System Data: User logs (~/Library/Logs)."""
    cat = results["System Data"]
    logs = home / "Library" / "Logs"
    if not logs.is_dir():
        return
    for entry in safe_iterdir(logs):
        if entry.name.startswith("."):
            continue
        size = get_path_size(entry)
        if size > 0:
            cat.add(entry, size, "Log files – safe to remove")


def scan_system_logs(results: dict[str, CategoryResult]) -> None:
    """System Data: /Library/Logs, /var/log (requires sudo)."""
    cat = results["System Data"]
    for base in [Path("/Library/Logs"), Path("/var/log")]:
        if not base.is_dir():
            continue
        for entry in safe_iterdir(base):
            if entry.name.startswith("."):
                continue
            try:
                size = get_path_size(entry)
                if size > 0:
                    cat.add(entry, size, "System log – safe to remove", needs_sudo=True)
            except (OSError, PermissionError):
                pass


def scan_tmp(results: dict[str, CategoryResult]) -> None:
    """System Data: /tmp and /private/var/folders temp (requires sudo for full scan)."""
    cat = results["System Data"]
    for tmp in [Path("/tmp"), Path("/private/var/folders")]:
        if not tmp.is_dir():
            continue
        try:
            size = get_path_size(tmp)
            if size > 0:
                cat.add(tmp, size, "Temporary files – safe to remove", needs_sudo=tmp == Path("/private/var/folders"))
        except (OSError, PermissionError):
            pass


def scan_ios_backups(home: Path, results: dict[str, CategoryResult]) -> None:
    """iOS Files: Old backups (suggest keeping only latest)."""
    cat = results["iOS Files"]
    base = home / "Library" / "Application Support" / "MobileSync" / "Backup"
    if not base.is_dir():
        return
    backups = []
    for entry in safe_iterdir(base):
        if not entry.is_dir():
            continue
        size = get_path_size(entry)
        if size > 0:
            try:
                mtime = entry.stat().st_mtime
                backups.append((entry, size, mtime))
            except OSError:
                backups.append((entry, size, 0))
    backups.sort(key=lambda x: x[2], reverse=True)  # newest first
    for i, (path, size, _) in enumerate(backups):
        reason = "Old iOS backup – keep latest only; remove to free space" if i > 0 else "Latest backup – keep unless you don’t need it"
        cat.add(path, size, reason)


def scan_developer_xcode(home: Path, results: dict[str, CategoryResult]) -> None:
    """Developer: Xcode DerivedData, Archives, DeviceSupport, etc."""
    cat = results["Developer"]
    dev = home / "Library" / "Developer"
    if not dev.is_dir():
        return

    targets = [
        ("Xcode/DerivedData", "Build intermediates – safe to delete; next build will be slower once"),
        ("Xcode/Archives", "Old app archives – remove if you don’t need old builds"),
        ("Xcode/iOS DeviceSupport", "Device symbols – Xcode re-downloads when you connect device"),
        ("Xcode/watchOS DeviceSupport", "watchOS device symbols – same as above"),
        ("Xcode/macOS DeviceSupport", "macOS device support – same as above"),
    ]
    for rel, reason in targets:
        path = dev / rel
        if not path.is_dir():
            continue
        size = get_path_size(path)
        if size > 0:
            cat.add(path, size, reason)

    xcode_caches = home / "Library" / "Caches" / "com.apple.dt.Xcode"
    if xcode_caches.is_dir():
        size = get_path_size(xcode_caches)
        if size > 0:
            cat.add(xcode_caches, size, "Xcode download/cache – safe to remove")


def scan_developer_simulators(home: Path, results: dict[str, CategoryResult]) -> None:
    """Developer: CoreSimulator (unavailable / old runtimes)."""
    cat = results["Developer"]
    core = home / "Library" / "Developer" / "CoreSimulator"
    if not core.is_dir():
        return
    size = get_path_size(core)
    if size > 0:
        cat.add(
            core,
            size,
            "Simulator runtimes & data – use 'xcrun simctl delete unavailable' to remove old runtimes",
        )


def scan_applications(home: Path, results: dict[str, CategoryResult]) -> None:
    """Applications: Size of each app; suggest removing rarely used (optional last-used check)."""
    cat = results["Applications"]
    for apps_dir in [Path("/Applications"), home / "Applications"]:
        if not apps_dir.is_dir():
            continue
        for entry in safe_iterdir(apps_dir):
            if not entry.is_dir() or not entry.suffix == ".app":
                continue
            size = get_path_size(entry)
            if size > 0:
                reason = "Unused app – consider uninstalling to free space"
                cat.add(entry, size, reason)


def scan_documents_large_old(home: Path, results: dict[str, CategoryResult]) -> None:
    """Documents: Large files and old Downloads for review."""
    cat = results["Documents"]
    cutoff_size = 100 * 1024 * 1024  # 100 MB
    cutoff_age = datetime.now() - timedelta(days=365)

    for folder_name in ["Documents", "Desktop", "Downloads"]:
        folder = home / folder_name
        if not folder.is_dir():
            continue
        try:
            for entry in folder.rglob("*"):
                try:
                    if not entry.is_file() or entry.is_symlink():
                        continue
                    st = entry.stat()
                    if st.st_size >= cutoff_size:
                        cat.add(entry, st.st_size, "Large file – review and remove if not needed")
                    elif datetime.fromtimestamp(st.st_mtime) < cutoff_age and folder_name == "Downloads":
                        if st.st_size > 0:
                            cat.add(entry, st.st_size, "Old file in Downloads – review and remove if not needed")
                except (OSError, PermissionError):
                    continue
        except (OSError, PermissionError):
            pass


def scan_trash(home: Path, results: dict[str, CategoryResult]) -> None:
    """Trash: Size of user Trash."""
    cat = results["Trash"]
    trash = home / ".Trash"
    if not trash.is_dir():
        return
    size = get_path_size(trash)
    if size > 0:
        cat.add(trash, size, "Empty Trash to free space permanently")


def scan_mail(home: Path, results: dict[str, CategoryResult]) -> None:
    """Mail: Mail data size; suggest emptying Deleted and Junk."""
    cat = results["Mail"]
    mail = home / "Library" / "Mail"
    if not mail.is_dir():
        return
    size = get_path_size(mail)
    if size > 0:
        cat.add(
            mail,
            size,
            "Mail data – use Mail app to empty Deleted/Junk and compact mailboxes",
        )


def scan_messages(home: Path, results: dict[str, CategoryResult]) -> None:
    """Messages: Attachment and cache size."""
    cat = results["Messages"]
    base = home / "Library" / "Messages"
    if not base.is_dir():
        return
    size = get_path_size(base)
    if size > 0:
        cat.add(base, size, "Messages/attachments – manage in Messages preferences to free space")


def scan_other_caches(home: Path, results: dict[str, CategoryResult]) -> None:
    """Other: Homebrew, npm, pip, Yarn, Docker, Gradle, Cargo, etc."""
    cat = results["Other"]

    checks = [
        (home / "Library" / "Caches" / "Homebrew", "Homebrew cache – safe to remove; brew will re-download"),
        (Path("/Library") / "Caches" / "Homebrew", "Homebrew system cache – safe to remove", True),
        (home / ".npm", "npm cache – safe to remove"),
        (home / "Library" / "Caches" / "Yarn", "Yarn cache – safe to remove"),
        (home / "Library" / "Caches" / "pip", "pip cache – safe to remove"),
        (home / ".gradle" / "caches", "Gradle caches – safe to remove"),
        (home / ".cargo" / "registry", "Cargo registry cache – safe to remove"),
        (home / "go" / "pkg" / "mod" / "cache", "Go module cache – safe to remove"),
        (home / ".m2" / "repository", "Maven repository – remove only if you don’t need offline builds"),
    ]
    for path, reason, *rest in checks:
        needs_sudo = bool(rest and rest[0])
        if not path.is_dir():
            continue
        try:
            size = get_path_size(path)
            if size > 0:
                cat.add(path, size, reason, needs_sudo=needs_sudo)
        except (OSError, PermissionError):
            pass

    # Docker (common path)
    docker = home / "Library" / "Containers" / "com.docker.docker"
    if docker.is_dir():
        size = get_path_size(docker)
        if size > 0:
            cat.add(docker, size, "Docker data – use Docker Desktop to prune images/containers/volumes")


def scan_time_machine_snapshots(results: dict[str, CategoryResult]) -> None:
    """System Data: Time Machine local snapshots (requires sudo to delete)."""
    cat = results["System Data"]
    try:
        out = subprocess.run(
            ["tmutil", "listlocalsnapshots", "/"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if out.returncode != 0 or not out.stdout.strip():
            return
        # Size is not easily available per snapshot; mention they can be deleted
        # tmutil deletelocalsnapshots <date> (run with sudo)
        lines = [l.strip() for l in out.stdout.strip().splitlines() if l.strip()]
        if lines:
            cat.add(
                "(Time Machine local snapshots – tmutil listlocalsnapshots / ; tmutil deletelocalsnapshots <date>)",
                0,
                f"Local snapshots present: {len(lines)} – delete with: sudo tmutil deletelocalsnapshots <date>",
                needs_sudo=True,
            )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass


def scan_system_data_other(home: Path, results: dict[str, CategoryResult]) -> None:
    """System Data: Additional caches (e.g. Safari, browser caches in Caches already)."""
    cat = results["System Data"]
    safari = home / "Library" / "Caches" / "com.apple.Safari"
    if safari.is_dir():
        size = get_path_size(safari)
        if size > 0:
            cat.add(safari, size, "Safari cache – safe to remove")


def scan_memory_top_processes(results: dict[str, CategoryResult]) -> None:
    """Performance: Top memory-using processes (suggestion only, no path/size)."""
    try:
        out = subprocess.run(
            ["ps", "-eo", "rss,comm", "-c"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if out.returncode != 0:
            return
        lines = [l.strip().split(None, 1) for l in out.stdout.strip().splitlines() if l.strip()]
        # rss in KB; sort by rss desc
        procs = []
        for parts in lines:
            if len(parts) >= 2:
                try:
                    rss_kb = int(parts[0])
                    name = parts[1]
                    procs.append((rss_kb, name))
                except ValueError:
                    continue
        procs.sort(key=lambda x: x[0], reverse=True)
        # Add as a single "suggestion" in a virtual way - we don't have a CategoryResult for Performance
        # So we'll print this in report as extra section. Store in a special key.
        results["_memory_top"] = procs[:15]
    except (FileNotFoundError, subprocess.TimeoutExpired):
        results["_memory_top"] = []


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_categories() -> dict[str, CategoryResult]:
    return {
        "Applications": CategoryResult("Applications", "Installed apps and suggested removals"),
        "Documents": CategoryResult("Documents", "Large/old files in Documents, Desktop, Downloads"),
        "iOS Files": CategoryResult("iOS Files", "iOS backups"),
        "System Data": CategoryResult("System Data", "Caches, logs, temp files (run with sudo for full scan)"),
        "Developer": CategoryResult("Developer", "Xcode and developer tool data"),
        "Mail": CategoryResult("Mail", "Mail data and cleanup suggestions"),
        "Messages": CategoryResult("Messages", "Messages and attachments"),
        "Trash": CategoryResult("Trash", "Trash contents"),
        "Other": CategoryResult("Other", "Homebrew, npm, pip, Docker, etc."),
    }


def run_all_checks(home: Path, results: dict[str, CategoryResult]) -> None:
    scan_user_caches(home, results)
    scan_user_logs(home, results)
    scan_system_caches(results)
    scan_system_logs(results)
    scan_tmp(results)
    scan_ios_backups(home, results)
    scan_developer_xcode(home, results)
    scan_developer_simulators(home, results)
    scan_applications(home, results)
    scan_documents_large_old(home, results)
    scan_trash(home, results)
    scan_mail(home, results)
    scan_messages(home, results)
    scan_other_caches(home, results)
    scan_time_machine_snapshots(results)
    scan_system_data_other(home, results)
    scan_memory_top_processes(results)


def print_report(results: dict[str, CategoryResult]) -> None:
    total_reclaimable = 0
    width = 80

    print()
    print("=" * width)
    print("  MAC OPTIMISER – Storage & performance suggestions (category-wise)")
    print("=" * width)
    if not is_sudo():
        print("\n  Run with sudo for full system checks (e.g. system caches, logs, /tmp):")
        print("    sudo python3 mac_optimiser.py")
    print()

    # Memory / performance (top processes)
    top = results.get("_memory_top", [])
    if top:
        print("-" * width)
        print("  MEMORY & PERFORMANCE – Top memory-using processes (consider quitting unused apps)")
        print("-" * width)
        for rss_kb, name in top:
            print(f"    {format_size(rss_kb * 1024):>12}  {name}")
        print()

    for key in [
        "Applications",
        "Documents",
        "iOS Files",
        "System Data",
        "Developer",
        "Mail",
        "Messages",
        "Trash",
        "Other",
    ]:
        cat = results[key]
        if not cat.items:
            continue

        total_reclaimable += cat.total_bytes
        print("-" * width)
        print(f"  {cat.name.upper()}")
        print(f"  {cat.description}")
        print("-" * width)
        for s in cat.items:
            size_str = format_size(s.size_bytes) if s.size_bytes > 0 else "(see reason)"
            sudo_note = " [requires sudo]" if s.needs_sudo else ""
            print(f"    {size_str:>12}  {s.path}{sudo_note}")
            if s.reason:
                print(f"                 → {s.reason}")
        print(f"  Category total: {format_size(cat.total_bytes)}")
        print()

    print("=" * width)
    print(f"  TOTAL SUGGESTED RECLAIMABLE (approximate): {format_size(total_reclaimable)}")
    print("=" * width)
    print("\n  Remove only what you don’t need. Back up important data before deleting.")
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    home = Path.home()
    results = build_categories()
    run_all_checks(home, results)
    print_report(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
