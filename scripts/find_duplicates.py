#!/usr/bin/env python3
"""Find duplicate files by content. Dry-run by default; --apply moves duplicates to a quarantine folder.

Rules:
  * --prefer-dir DIR  : files inside DIR are protected and always kept.
  * --keep STRATEGY   : tie-break when no preferred dir applies (oldest | newest | shortest-path).
  * IMAGES: an image is only removed if its FILE NAME is the same as a kept copy.
            Same content but different name -> kept and listed as "skipped".
"""
import argparse, fnmatch, hashlib, json, os, shutil, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# Cache/junk is handled by clean_cache.py, so skip it here to avoid double handling.
SKIP_DIRS = {".git", "node_modules", "_duplicates_quarantine", "__pycache__", ".pytest_cache",
             ".mypy_cache", ".ruff_cache", ".ipynb_checkpoints", ".parcel-cache", ".turbo", ".sass-cache"}
JUNK_FILES = ["*.pyc", "*.pyo", ".DS_Store", "Thumbs.db", "desktop.ini", ".eslintcache"]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".bmp", ".tif", ".tiff",
              ".svg", ".raw", ".cr2", ".nef", ".arw", ".dng", ".ico", ".avif"}
DANGEROUS = {"/", "/usr", "/etc", "/bin", "/sbin", "/var", "/boot", "/lib", "/System", "/Library"}


def human(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


def check_root(root: Path):
    r = root.resolve()
    if str(r) in DANGEROUS or r == Path.home().resolve() or r.parent == r:
        sys.exit(f"Refusing to operate on {r}: choose a specific subfolder.")
    if not r.is_dir():
        sys.exit(f"Not a folder: {r}")
    return r


def sha256(path, limit=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        remaining = limit
        while True:
            chunk = f.read(1024 * 1024 if remaining is None else min(1024 * 1024, remaining))
            if not chunk:
                break
            h.update(chunk)
            if remaining is not None:
                remaining -= len(chunk)
                if remaining <= 0:
                    break
    return h.hexdigest()


def scan(root, excludes):
    by_size = defaultdict(list)
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            p = Path(dp) / fn
            if p.is_symlink() or any(fnmatch.fnmatch(fn, j) for j in JUNK_FILES) \
                    or any(fnmatch.fnmatch(fn, x) or fnmatch.fnmatch(str(p), x) for x in excludes):
                continue
            try:
                size = p.stat().st_size
            except OSError:
                continue
            if size > 0:
                by_size[size].append(p)
    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_head = defaultdict(list)
        for p in paths:
            try:
                by_head[sha256(p, 65536)].append(p)
            except OSError:
                pass
        for cand in by_head.values():
            if len(cand) < 2:
                continue
            by_full = defaultdict(list)
            for p in cand:
                try:
                    by_full[sha256(p)].append(p)
                except OSError:
                    pass
            for digest, same in by_full.items():
                if len(same) > 1:
                    groups.append((size, digest, same))
    return groups


def pick_keep(paths, strategy):
    if strategy == "newest":
        return max(paths, key=lambda p: p.stat().st_mtime)
    if strategy == "shortest-path":
        return min(paths, key=lambda p: (len(str(p)), p.stat().st_mtime))
    return min(paths, key=lambda p: (p.stat().st_mtime, len(str(p))))


def is_under(p, folders):
    rp = p.resolve()
    return any(rp.is_relative_to(f) for f in folders)


def decide(paths, strategy, prefer):
    """Return (kept, duplicates_to_remove, skipped_images)."""
    protected = [p for p in paths if prefer and is_under(p, prefer)]
    kept = protected if protected else [pick_keep(paths, strategy)]
    others = [p for p in paths if p not in kept]
    if any(p.suffix.lower() in IMAGE_EXTS for p in paths):
        kept_names = {k.name.casefold() for k in kept}
        remove = [p for p in others if p.name.casefold() in kept_names]
        skipped = [p for p in others if p.name.casefold() not in kept_names]
        return kept, remove, skipped
    return kept, others, []


def restore(manifest_path):
    m = json.loads(Path(manifest_path).read_text())
    ok = 0
    for e in m["moved"]:
        src, dst = Path(e["quarantined"]), Path(e["original"])
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            ok += 1
    print(f"Restored {ok} of {len(m['moved'])} files.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--apply", action="store_true", help="actually move duplicates to quarantine")
    ap.add_argument("--keep", choices=["oldest", "newest", "shortest-path"], default="oldest")
    ap.add_argument("--prefer-dir", action="append", default=[], metavar="DIR",
                    help="always keep copies inside this folder (repeatable)")
    ap.add_argument("--exclude", action="append", default=[], help="glob pattern to skip (repeatable)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--restore", metavar="MANIFEST", help="undo a previous --apply")
    a = ap.parse_args()

    if a.restore:
        return restore(a.restore)
    if not a.folder:
        ap.error("folder is required")

    root = check_root(Path(a.folder))
    prefer = [Path(d).resolve() for d in a.prefer_dir]
    for d in prefer:
        if not d.is_dir():
            sys.exit(f"--prefer-dir is not a folder: {d}")

    report, reclaim = [], 0
    for size, digest, paths in sorted(scan(root, a.exclude), key=lambda g: -g[0] * (len(g[2]) - 1)):
        kept, remove, skipped = decide(paths, a.keep, prefer)
        if not remove and not skipped:
            continue
        reclaim += size * len(remove)
        report.append({"size": size, "keep": [str(k) for k in kept],
                       "duplicates": [str(p) for p in remove],
                       "skipped_images_different_name": [str(p) for p in skipped]})

    n_skipped = sum(len(g["skipped_images_different_name"]) for g in report)
    if a.json:
        print(json.dumps({"groups": report, "reclaimable_bytes": reclaim}, indent=2))
    else:
        print(f"Folder: {root}")
        print(f"Duplicate groups: {len(report)} | Reclaimable: {human(reclaim)}")
        if n_skipped:
            print(f"Images with identical content but different names (NOT touched): {n_skipped}")
        print()
        for g in report[:50]:
            print(f"[{human(g['size'])}] keep: {', '.join(g['keep'])}")
            for d in g["duplicates"]:
                print(f"    dup  : {d}")
            for s in g["skipped_images_different_name"]:
                print(f"    kept : {s}  (image, different name)")
        if len(report) > 50:
            print(f"... and {len(report) - 50} more groups")

    if not a.apply:
        print("\nDRY RUN: nothing changed. Re-run with --apply to move duplicates to quarantine.")
        return
    todo = [(g, d) for g in report for d in g["duplicates"]]
    if not todo:
        print("\nNothing to move.")
        return
    qdir = root / "_duplicates_quarantine" / datetime.now().strftime("%Y%m%d-%H%M%S")
    moved = []
    for g, d in todo:
        src = Path(d)
        dst = qdir / src.relative_to(root)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        moved.append({"original": str(src), "quarantined": str(dst), "kept": g["keep"][0]})
    (qdir / "manifest.json").write_text(json.dumps({"moved": moved}, indent=2))
    print(f"\nMoved {len(moved)} files to {qdir}\nUndo: python3 {sys.argv[0]} --restore {qdir / 'manifest.json'}")


if __name__ == "__main__":
    main()
