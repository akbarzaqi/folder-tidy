#!/usr/bin/env python3
"""Sort loose files in a folder into type/format subfolders and optionally normalize folder names.

Dry-run by default; --apply moves files and renames folders.
Unknown extensions with at least --min-ext-group loose files (default: 2) are grouped into a folder for that format.
Use --folder-format (title|kebab|snake|pascal) to control folder naming, and --rename-folders to normalize existing subfolders.
Nothing is ever deleted. Undo with --restore MANIFEST.
"""
import argparse, json, re, shutil, sys
from collections import Counter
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
FOLDER_FORMATS = ("title", "kebab", "snake", "pascal")


def split_words(name: str) -> list[str]:
    s = re.sub(r"[^A-Za-z0-9]+", " ", name)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    s = re.sub(r"([a-zA-Z])([0-9])", r"\1 \2", s)
    s = re.sub(r"([0-9])([a-zA-Z])", r"\1 \2", s)
    return [w for w in s.split() if w]


def format_folder_name(name: str, fmt: str) -> str:
    words = split_words(name)
    if not words:
        return name
    if fmt == "kebab":
        return "-".join(w.lower() for w in words)
    if fmt == "snake":
        return "_".join(w.lower() for w in words)
    if fmt == "pascal":
        return "".join(w if (w.isupper() and len(w) > 1) else w.capitalize() for w in words)
    return " ".join(w if (w.isupper() and len(w) > 1) else w.capitalize() for w in words)


def unique(dst: Path) -> Path:
    if not dst.exists():
        return dst
    i = 1
    while True:
        cand = dst.with_name(f"{dst.stem} ({i}){dst.suffix}")
        if not cand.exists():
            return cand
        i += 1


def unique_dir(dst: Path) -> Path:
    if not dst.exists():
        return dst
    i = 1
    while True:
        cand = dst.with_name(f"{dst.name} ({i})")
        if not cand.exists():
            return cand
        i += 1


def restore(manifest):
    m = json.loads(Path(manifest).read_text())
    ok_files = 0
    for e in m.get("moved", []):
        src, dst = Path(e["to"]), Path(e["from"])
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            ok_files += 1
    for cat in {Path(e["to"]).parent for e in m.get("moved", [])}:
        try:
            cat.rmdir()  # only removes if empty
        except OSError:
            pass
    ok_dirs = 0
    for e in reversed(m.get("renamed_folders", [])):
        src, dst = Path(e["to"]), Path(e["from"])
        if src.exists() and not dst.exists():
            shutil.move(str(src), str(dst))
            ok_dirs += 1
    print(f"Restored {ok_files} of {len(m.get('moved', []))} files and {ok_dirs} of {len(m.get('renamed_folders', []))} folders.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--recursive", action="store_true", help="also organize files in subfolders (not into category folders)")
    ap.add_argument("--only", help="comma-separated categories, e.g. Images,Documents")
    ap.add_argument("--folder-format", choices=FOLDER_FORMATS, default="title", help="naming format for destination/renamed folders (default: title)")
    ap.add_argument("--min-ext-group", type=int, default=2, help="min loose files with same unknown extension to group into a format folder (0 to disable, default: 2)")
    ap.add_argument("--rename-folders", action="store_true", help="normalize existing top-level subfolder names using --folder-format")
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

    rename_plan = []
    if a.rename_folders:
        for d in sorted(root.iterdir()):
            if not d.is_dir() or d.is_symlink() or d.name.startswith(".") or d.name.startswith("_duplicates_quarantine"):
                continue
            new_name = format_folder_name(d.name, a.folder_format)
            if new_name != d.name:
                rename_plan.append((d, root / new_name))

    cat_dirs = set(CATEGORIES) | {format_folder_name(c, a.folder_format) for c in CATEGORIES}
    candidates = []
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
        candidates.append((p, ext))

    unknown_counts = Counter(ext for _, ext in candidates if ext and ext not in EXT_TO_CAT)
    plan = []
    for p, ext in candidates:
        cat = EXT_TO_CAT.get(ext)
        if cat:
            if cat in only:
                plan.append((p, format_folder_name(cat, a.folder_format)))
        elif not a.only and ext and a.min_ext_group > 0 and unknown_counts[ext] >= a.min_ext_group:
            plan.append((p, format_folder_name(ext.upper(), a.folder_format)))

    counts = {}
    for _, c in plan:
        counts[c] = counts.get(c, 0) + 1
    print(f"Folder: {root} (format: {a.folder_format})")
    if a.rename_folders:
        print(f"Folders to rename: {len(rename_plan)}")
        for src_d, dst_d in rename_plan[:10]:
            print(f"  {src_d.name} -> {dst_d.name}")
        if len(rename_plan) > 10:
            print(f"  ... and {len(rename_plan) - 10} more")
    print(f"Files to organize: {len(plan)}")
    for c, n in sorted(counts.items()):
        examples = ", ".join([p.name for p, cc in plan if cc == c][:3])
        print(f"  {c:<16} {n:>4}  e.g. {examples}")
    if not a.apply:
        print("\nDRY RUN: nothing moved. Re-run with --apply to organize.")
        return

    renamed_folders = []
    for src_d, target_d in rename_plan:
        dst_d = unique_dir(target_d) if target_d != src_d else target_d
        if dst_d != src_d:
            shutil.move(str(src_d), str(dst_d))
            renamed_folders.append({"from": str(src_d), "to": str(dst_d)})

    dir_map = {Path(e["from"]): Path(e["to"]) for e in renamed_folders}
    moved = []
    for p, c in plan:
        for old_d, new_d in dir_map.items():
            if p.is_relative_to(old_d):
                p = new_d / p.relative_to(old_d)
                break
        dst = unique(root / c / p.name)
        dst.parent.mkdir(exist_ok=True)
        shutil.move(str(p), str(dst))
        moved.append({"from": str(p), "to": str(dst)})
    if moved or renamed_folders:
        mf = root / f"_organize_manifest-{datetime.now():%Y%m%d-%H%M%S}.json"
        mf.write_text(json.dumps({"moved": moved, "renamed_folders": renamed_folders}, indent=2))
        print(f"\nMoved {len(moved)} files, renamed {len(renamed_folders)} folders.\nUndo: python3 {sys.argv[0]} --restore {mf}")


if __name__ == "__main__":
    main()
