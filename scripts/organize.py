#!/usr/bin/env python3
"""Sort loose files in a folder into type subfolders. Dry-run by default; --apply moves files.

Only files directly inside FOLDER are moved (not recursive) unless --recursive is given.
Unknown file types stay where they are. Nothing is ever deleted. Undo with --restore MANIFEST.
Edit CATEGORIES below to change folder names or extensions.
"""
import argparse, json, shutil, sys
from datetime import datetime
from pathlib import Path

CATEGORIES = {
    "Images": {"jpg", "jpeg", "png", "gif", "webp", "heic", "heif", "bmp", "tif", "tiff", "svg", "raw", "cr2", "nef", "arw", "dng", "avif"},
    "Documents": {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "md", "rtf", "odt", "ods", "odp", "csv", "epub"},
    "Installers": {"exe", "msi", "dmg", "pkg", "apk", "deb", "rpm", "appimage"},
    "Videos": {"mp4", "mov", "mkv", "avi", "webm", "wmv", "flv", "m4v"},
    "Audio": {"mp3", "wav", "flac", "aac", "m4a", "ogg", "opus"},
    "Archives": {"zip", "rar", "7z", "tar", "gz", "bz2", "xz", "tgz", "iso"},
}
PARTIAL_EXTS = {"crdownload", "part", "tmp", "download", "partial"}  # unfinished downloads: never move
PROJECT_MARKERS = [".git", "package.json", "pyproject.toml", "requirements.txt", "Cargo.toml",
                   "go.mod", "pom.xml", "build.gradle", "Makefile", "composer.json"]
DANGEROUS = {"/", "/usr", "/etc", "/bin", "/sbin", "/var", "/boot", "/lib", "/System", "/Library"}
EXT_TO_CAT = {e: c for c, exts in CATEGORIES.items() for e in exts}


def unique(dst: Path):
    if not dst.exists():
        return dst
    i = 1
    while True:
        cand = dst.with_name(f"{dst.stem} ({i}){dst.suffix}")
        if not cand.exists():
            return cand
        i += 1


def restore(manifest):
    m = json.loads(Path(manifest).read_text())
    ok = 0
    for e in m["moved"]:
        src, dst = Path(e["to"]), Path(e["from"])
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            ok += 1
    for cat in {Path(e["to"]).parent for e in m["moved"]}:
        try:
            cat.rmdir()  # only removes if empty
        except OSError:
            pass
    print(f"Restored {ok} of {len(m['moved'])} files.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--recursive", action="store_true", help="also organize files in subfolders (not into category folders)")
    ap.add_argument("--only", help="comma-separated categories, e.g. Images,Documents")
    ap.add_argument("--force", action="store_true", help="allow running inside a code project (not recommended)")
    ap.add_argument("--restore", metavar="MANIFEST")
    a = ap.parse_args()

    if a.restore:
        return restore(a.restore)
    if not a.folder:
        ap.error("folder is required")
    root = Path(a.folder).resolve()
    if str(root) in DANGEROUS or root == Path.home().resolve() or root.parent == root:
        sys.exit(f"Refusing to operate on {root}: choose a specific subfolder (e.g. Downloads).")
    if not root.is_dir():
        sys.exit(f"Not a folder: {root}")
    found = [m for m in PROJECT_MARKERS if (root / m).exists()]
    if found and not a.force:
        sys.exit(f"{root} looks like a code project ({', '.join(found)}). Moving files would break it. Use --force to override.")

    only = {c.strip() for c in a.only.split(",")} if a.only else set(CATEGORIES)
    bad = only - set(CATEGORIES)
    if bad:
        sys.exit(f"Unknown categories: {', '.join(bad)}. Valid: {', '.join(CATEGORIES)}")

    cat_dirs = set(CATEGORIES)
    plan = []
    it = root.rglob("*") if a.recursive else root.iterdir()
    for p in it:
        rel = p.relative_to(root)
        if not p.is_file() or p.is_symlink() or p.name.startswith(".") or p.name.startswith("_organize_manifest"):
            continue
        if rel.parts[0] in cat_dirs or rel.parts[0].startswith("_duplicates_quarantine") or ".git" in rel.parts:
            continue
        ext = p.suffix.lower().lstrip(".")
        if ext in PARTIAL_EXTS:
            continue
        cat = EXT_TO_CAT.get(ext)
        if cat and cat in only:
            plan.append((p, cat))

    counts = {}
    for _, c in plan:
        counts[c] = counts.get(c, 0) + 1
    print(f"Folder: {root}\nFiles to organize: {len(plan)}")
    for c, n in sorted(counts.items()):
        examples = ", ".join([p.name for p, cc in plan if cc == c][:3])
        print(f"  {c:<11} {n:>4}  e.g. {examples}")
    if not a.apply:
        print("\nDRY RUN: nothing moved. Re-run with --apply to organize.")
        return
    moved = []
    for p, c in plan:
        dst = unique(root / c / p.name)
        dst.parent.mkdir(exist_ok=True)
        shutil.move(str(p), str(dst))
        moved.append({"from": str(p), "to": str(dst)})
    if moved:
        mf = root / f"_organize_manifest-{datetime.now():%Y%m%d-%H%M%S}.json"
        mf.write_text(json.dumps({"moved": moved}, indent=2))
        print(f"\nMoved {len(moved)} files.\nUndo: python3 {sys.argv[0]} --restore {mf}")


if __name__ == "__main__":
    main()
