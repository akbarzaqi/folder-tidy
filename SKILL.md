---
name: folder-tidy
description: >-
  Tidy up a folder or computer - find and remove duplicate files, clear cache/junk
  files (pycache, .pytest_cache, .next/cache, node_modules/.cache, .DS_Store,
  Thumbs.db, browser caches), report similar-looking images, and sort loose files
  into type subfolders (Images, Documents, Installers, Videos, Audio, Archives).
  Use this skill whenever the user wants to clean up, declutter, organize, or free
  up space in a folder, Downloads, or a project directory, find duplicate files or
  similar photos, delete cache, or remove junk, even if they don't say "duplicate"
  or "cache" explicitly (e.g. "rapikan folder ini", "Downloads berantakan",
  "bersihin project ini", "storage penuh").
---

# Folder Tidy

Four tools, all preview-first and reversible where possible. Scripts live in this skill's `scripts/` directory.

| Task | Script | Undo? |
| --- | --- | --- |
| Remove duplicate files | [find_duplicates.py](./scripts/find_duplicates.py) | Yes (quarantine + `--restore`) |
| Clear cache / junk | [clean_cache.py](./scripts/clean_cache.py) | No (everything is regenerable) |
| Report similar images | [similar_images.py](./scripts/similar_images.py) | Report only, changes nothing |
| Sort files into type folders | [organize.py](./scripts/organize.py) | Yes (`--restore`) |

## Safety rules (always follow)

1. Always run without `--apply` first, show the user a short summary, and get an explicit "yes" before running with `--apply`.
2. Confirm the target folder. The scripts refuse drive roots, the home folder itself, and system folders.
3. **IMAGE RULE (hard rule from the user):** never delete an image whose file name differs from the copy that is kept. `find_duplicates.py` enforces this: images with identical content but different names are listed as "kept (different name)" and are never moved. Do not work around it (no `--exclude` tricks, no manual deletion). Similar-but-not-identical images are report only: never delete or move them; let the user decide.
4. Duplicates are moved to `_duplicates_quarantine/<timestamp>/`, never permanently deleted. Tell the user they can delete that folder themselves once satisfied.
5. Cache cleaning touches only the allow-list in `clean_cache.py`. Never extend it on the fly to arbitrary paths.
6. Never touch `.git` or symlinks. `node_modules` is never deleted, only `node_modules/.cache`.
7. Browser cache (`--browser`): tell the user to close all browsers first. Only cache folders are removed. Cookies, history, passwords, bookmarks are never touched.
8. `organize.py` refuses code projects (folders with `.git`, `package.json`, etc.) unless `--force`, and never moves hidden files or unfinished downloads (`.crdownload`, `.part`, `.tmp`).

## Workflow

### 1. Duplicates

```bash
python3 <skill_dir>/scripts/find_duplicates.py <folder>                      # preview
python3 <skill_dir>/scripts/find_duplicates.py <folder> --prefer-dir <keep>  # always keep copies inside <keep>
python3 <skill_dir>/scripts/find_duplicates.py <folder> --keep newest        # tie-break: oldest (default) | newest | shortest-path
python3 <skill_dir>/scripts/find_duplicates.py <folder> --apply              # after user confirms
python3 <skill_dir>/scripts/find_duplicates.py --restore <folder>/_duplicates_quarantine/<ts>/manifest.json
```

- Detection is by content (size, then SHA-256), not name. Empty files are ignored.
- `--prefer-dir` files are protected: they are never removed, even if several copies live there.
- Ask the user if any folder should be the "master" location. If yes, pass it with `--prefer-dir`.
- Use `--exclude '<glob>'` (repeatable) to skip files.

### 2. Cache and junk

```bash
python3 <skill_dir>/scripts/clean_cache.py <folder>            # project/folder caches, preview
python3 <skill_dir>/scripts/clean_cache.py --browser           # browser caches, preview
python3 <skill_dir>/scripts/clean_cache.py <folder> --browser --apply
```

Covers `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.ipynb_checkpoints`, `.parcel-cache`, `.turbo`, `.next/cache`, `.angular/cache`, `node_modules/.cache`, `*.pyc`, `.DS_Store`, `Thumbs.db`, plus Chrome/Edge/Brave/Firefox caches with `--browser`.

### 3. Similar images (report only)

```bash
python3 <skill_dir>/scripts/similar_images.py <folder> [--threshold 5]
```

Needs Pillow (`pip install pillow`). Lower threshold = stricter (0-64). Show the groups, say which looks highest quality (largest dimensions/bytes), and let the user choose. Do not delete anything.

### 4. Organize into type folders

```bash
python3 <skill_dir>/scripts/organize.py <folder>                                   # preview (top-level files only)
python3 <skill_dir>/scripts/organize.py <folder> --folder-format kebab             # title (default) | kebab | snake | pascal
python3 <skill_dir>/scripts/organize.py <folder> --rename-folders                  # also normalize existing subfolder names
python3 <skill_dir>/scripts/organize.py <folder> --min-ext-group 2                 # group >= N loose files of same unknown format (0 disables)
python3 <skill_dir>/scripts/organize.py <folder> --only Images,Documents
python3 <skill_dir>/scripts/organize.py <folder> --apply
python3 <skill_dir>/scripts/organize.py --restore <folder>/_organize_manifest-<ts>.json
```

Loose files with unknown extensions (e.g. `.sql`, `.json`, `.ipynb`) are grouped into a folder for that format when at least `--min-ext-group` files share the extension (default: `2`, skipped when `--only` is set). Use `--folder-format` (`title`, `kebab`, `snake`, `pascal`) to standardize destination folder names, and `--rename-folders` to normalize existing top-level subfolders (undoable via `--restore`). Name clashes become `name (1).ext`. To change category names or extensions, edit `CATEGORIES` in `organize.py`.

## Suggested order for a full cleanup

1. `clean_cache.py` -> 2. `find_duplicates.py` -> 3. `similar_images.py` (review only) -> 4. `organize.py`.
Do duplicates before organizing so copies in different folders are caught first.

## Notes

- `--json` is available on `find_duplicates.py`, `clean_cache.py`, and `similar_images.py`.
- `similar_images.py` compares all pairs, so very large photo libraries (10k+ images) may be slow; run it on subfolders.
- Reply in the user's language.
