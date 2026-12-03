#!/usr/bin/env python3
"""Clear regenerable cache/junk files. Dry-run by default; --apply deletes them.

  clean_cache.py FOLDER            project/folder caches (__pycache__, .next/cache, node_modules/.cache, ...)
  clean_cache.py --browser         browser caches only (Chrome, Edge, Brave, Firefox). CLOSE THE BROWSER FIRST.
  Both can be combined. Cookies, history, passwords and bookmarks are never touched.
"""
import argparse, fnmatch, json, os, platform, shutil, sys
from pathlib import Path

# Allow-list ONLY. Everything here is regenerated automatically by the tool that created it.
CACHE_DIRS = {
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".ipynb_checkpoints",
    ".parcel-cache", ".turbo", ".sass-cache",
}
# parent dir name -> cache subfolder inside it (parent itself is never deleted or descended into)
NESTED_CACHE = {"node_modules": ".cache", ".next": "cache", ".angular": "cache"}
CACHE_FILE_PATTERNS = ["*.pyc", "*.pyo", ".DS_Store", "Thumbs.db", "desktop.ini", ".eslintcache"]
SKIP_DIRS = {".git", "_duplicates_quarantine"}
DANGEROUS = {"/", "/usr", "/etc", "/bin", "/sbin", "/var", "/boot", "/lib", "/System", "/Library"}
CHROMIUM_CACHE_SUBDIRS = ("Cache", "Code Cache", "GPUCache")


def human(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


def size_of(p: Path):
    if p.is_file():
        return p.stat().st_size
    total = 0
    for dp, _, fns in os.walk(p):
        for f in fns:
            try:
                total += (Path(dp) / f).stat().st_size
            except OSError:
                pass
    return total


def folder_targets(root: Path):
    targets = []
    for dp, dns, fns in os.walk(root):
        keep_dirs = []
        for d in dns:
            p = Path(dp) / d
            if p.is_symlink():
                continue
            if d in CACHE_DIRS:
                targets.append(p)
            elif d in NESTED_CACHE:
                c = p / NESTED_CACHE[d]
                if c.is_dir() and not c.is_symlink():
                    targets.append(c)
            elif d not in SKIP_DIRS:
                keep_dirs.append(d)
        dns[:] = keep_dirs
        for f in fns:
            p = Path(dp) / f
            if not p.is_symlink() and any(fnmatch.fnmatch(f, pat) for pat in CACHE_FILE_PATTERNS):
                targets.append(p)
    return targets


def browser_targets():
    home, system = Path.home(), platform.system()
    if system == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        chromium = [base / "Google/Chrome/User Data", base / "Microsoft/Edge/User Data",
                    base / "BraveSoftware/Brave-Browser/User Data"]
        firefox = base / "Mozilla/Firefox/Profiles"
    elif system == "Darwin":
        base = home / "Library/Caches"
        chromium = [base / "Google/Chrome", base / "Microsoft Edge", base / "BraveSoftware/Brave-Browser"]
        firefox = base / "Firefox/Profiles"
    else:
        base = home / ".cache"
        chromium = [base / "google-chrome", base / "chromium", base / "microsoft-edge",
                    base / "BraveSoftware/Brave-Browser"]
        firefox = base / "mozilla/firefox"
    targets = []
    for root in chromium:
        if root.is_dir():
            for prof in root.iterdir():
                if prof.is_dir() and (prof.name == "Default" or prof.name.startswith("Profile ")):
                    targets += [prof / s for s in CHROMIUM_CACHE_SUBDIRS if (prof / s).is_dir()]
    if firefox.is_dir():
        targets += [prof / "cache2" for prof in firefox.iterdir() if (prof / "cache2").is_dir()]
    return targets


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--browser", action="store_true", help="also/only clean browser caches (close browsers first)")
    ap.add_argument("--apply", action="store_true", help="actually delete")
    ap.add_argument("--exclude", action="append", default=[], help="glob pattern to skip (repeatable)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not a.folder and not a.browser:
        ap.error("give a folder and/or --browser")

    targets, root = [], None
    if a.folder:
        root = Path(a.folder).resolve()
        if str(root) in DANGEROUS or root == Path.home().resolve() or root.parent == root:
            sys.exit(f"Refusing to operate on {root}: choose a specific subfolder.")
        if not root.is_dir():
            sys.exit(f"Not a folder: {root}")
        targets += folder_targets(root)
    if a.browser:
        targets += browser_targets()
    targets = [t for t in targets if not any(fnmatch.fnmatch(t.name, x) or fnmatch.fnmatch(str(t), x) for x in a.exclude)]

    items = [{"path": str(t), "type": "dir" if t.is_dir() else "file", "size": size_of(t)} for t in targets]
    total = sum(i["size"] for i in items)

    if a.json:
        print(json.dumps({"items": items, "total_bytes": total}, indent=2))
    else:
        print(f"Scope: {root or ''}{' + ' if root and a.browser else ''}{'browser caches' if a.browser else ''}")
        print(f"Cache/junk items: {len(items)} | Total: {human(total)}\n")
        for i in sorted(items, key=lambda x: -x["size"])[:50]:
            print(f"  [{human(i['size']):>9}] {i['path']}")
        if len(items) > 50:
            print(f"  ... and {len(items) - 50} more")
        if root and (root / "node_modules").is_dir():
            print("\nNote: node_modules itself is never deleted (only node_modules/.cache). Remove manually if wanted.")
        if a.browser:
            print("\nNote: close all browsers before --apply. Sites may load slower once while caches rebuild.")

    if not a.apply:
        print("\nDRY RUN: nothing deleted. Re-run with --apply to delete.")
        return
    n = 0
    for t in targets:
        try:
            shutil.rmtree(t) if t.is_dir() else t.unlink()
            n += 1
        except OSError as e:
            print(f"Could not delete {t}: {e}")
    print(f"\nDeleted {n} items, freed about {human(total)}.")


if __name__ == "__main__":
    main()
