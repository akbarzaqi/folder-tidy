# folder-tidy

An AI agent skill and suite of safe, preview-first Python helper scripts to clean up folders, remove duplicate files, clear regenerable caches, detect visually similar images, and organize loose files into type subfolders.

Works with **Antigravity / Gemini**, **Claude Code**, and **universal `.agents/skills`**.

---

## Features

| Tool | Purpose | Reversible? |
| --- | --- | --- |
| [`scripts/find_duplicates.py`](./scripts/find_duplicates.py) | Find & quarantine duplicate files by content (size + SHA-256) | Yes (`_duplicates_quarantine/` + `--restore`) |
| [`scripts/clean_cache.py`](./scripts/clean_cache.py) | Clear regenerable project, OS, and browser caches | No (all targets are regenerable) |
| [`scripts/similar_images.py`](./scripts/similar_images.py) | Report visually similar images using perceptual dHash | Report-only (changes nothing) |
| [`scripts/organize.py`](./scripts/organize.py) | Sort top-level loose files into type subfolders (`Images`, `Documents`, `Installers`, `Videos`, `Audio`, `Archives`) | Yes (`_organize_manifest-*.json` + `--restore`) |

---

## Installation via `npx` (GitHub)

No npm registry publish required — install directly from GitHub.

### Interactive

Prompts you to choose which agent skill directories to install into:

```bash
npx github:akbarzaqi/folder-tidy
```

### Non-interactive

```bash
# Install to specific target(s): gemini, claude, agents, local, all
npx github:akbarzaqi/folder-tidy --target gemini,claude

# Install to all global agent directories
npx github:akbarzaqi/folder-tidy --global

# Install to current project (.claude/skills & .agents/skills)
npx github:akbarzaqi/folder-tidy --local

# Overwrite existing installation without prompting
npx github:akbarzaqi/folder-tidy --global --force

# Preview what would be installed without modifying files
npx github:akbarzaqi/folder-tidy --target all --dry-run

# Uninstall from selected target(s)
npx github:akbarzaqi/folder-tidy --uninstall --target local
```

### Supported Targets

| Target ID | Path |
| --- | --- |
| `gemini` | `~/.gemini/config/skills/folder-tidy` |
| `claude` | `~/.claude/skills/folder-tidy` |
| `agents` | `~/.agents/skills/folder-tidy` |
| `local` | `./.claude/skills/folder-tidy` and `./.agents/skills/folder-tidy` |

### CLI Options

| Flag | Description |
| --- | --- |
| `-t, --target <list>` | Comma-separated targets (`gemini`, `claude`, `agents`, `local`, `all`) |
| `-g, --global` | Install to all global targets (`gemini,claude,agents`) |
| `-l, --local` | Install to project-local directories |
| `-f, --force` | Overwrite existing installations without prompting |
| `--dry-run` | Preview actions without modifying files |
| `--uninstall` | Remove `folder-tidy` from the selected target(s) |
| `-h, --help` | Show help message |

---

## Requirements

- **Installer:** Node.js `>= 18` (uses built-in Node modules only, zero npm dependencies)
- **Scripts:** Python 3
- **Optional:** `pillow` for [`scripts/similar_images.py`](./scripts/similar_images.py):
  ```bash
  pip install pillow
  ```

---

## Safety Guarantees

- **Preview-first:** Every destructive script runs in dry-run/preview mode by default and requires `--apply` to make changes.
- **Protected paths:** Refuses to operate on drive roots, the home directory itself, or system folders.
- **Reversible duplicates & organization:** Duplicates are moved to `_duplicates_quarantine/<timestamp>/` (never permanently deleted) and can be restored with `--restore`. `organize.py` also supports `--restore`.
- **Strict image duplicate rule:** Images with identical content but *different* file names are kept and reported rather than moved. Visually similar images are report-only.
- **Allow-listed cache cleaning:** `clean_cache.py` only removes known regenerable caches (`__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.ipynb_checkpoints`, `.parcel-cache`, `.turbo`, `.next/cache`, `.angular/cache`, `node_modules/.cache`, `*.pyc`, `.DS_Store`, `Thumbs.db`, and browser caches with `--browser` — never cookies, history, passwords, or bookmarks).
- **Safe around code & downloads:** Never touches `.git` or symlinks. `organize.py` refuses code projects (folders with `.git`, `package.json`, etc.) unless `--force` is passed, and skips hidden files and incomplete downloads (`.crdownload`, `.part`, `.tmp`).

---

## Script Usage

Recommended order for a full cleanup: **1. Cache -> 2. Duplicates -> 3. Similar Images -> 4. Organize** (catching duplicates before organizing ensures copies across subfolders are found first).

### 1. Clean Cache & Junk

```bash
python3 scripts/clean_cache.py <folder>                  # preview project/folder caches
python3 scripts/clean_cache.py --browser                 # preview browser caches (close browsers first)
python3 scripts/clean_cache.py <folder> --browser --apply
```

### 2. Find & Quarantine Duplicates

```bash
python3 scripts/find_duplicates.py <folder>                      # preview
python3 scripts/find_duplicates.py <folder> --prefer-dir <keep>  # protect copies inside <keep>
python3 scripts/find_duplicates.py <folder> --keep newest        # tie-break: oldest (default) | newest | shortest-path
python3 scripts/find_duplicates.py <folder> --apply              # move duplicates to quarantine
python3 scripts/find_duplicates.py --restore <folder>/_duplicates_quarantine/<ts>/manifest.json
```

### 3. Report Similar Images

```bash
python3 scripts/similar_images.py <folder> [--threshold 5]
```

Lower `--threshold` (`0`–`64`) means stricter matching. Report-only — never deletes or moves files.

### 4. Organize Loose Files & Folder Naming

```bash
python3 scripts/organize.py <folder>                           # preview top-level files
python3 scripts/organize.py <folder> --folder-format kebab     # title (default) | kebab | snake | pascal
python3 scripts/organize.py <folder> --rename-folders          # normalize existing subfolder names
python3 scripts/organize.py <folder> --min-ext-group 2         # group >= N loose files of same unknown format (0 disables)
python3 scripts/organize.py <folder> --only Images,Documents
python3 scripts/organize.py <folder> --apply
python3 scripts/organize.py --restore <folder>/_organize_manifest-<ts>.json
```

Loose files with unknown extensions (e.g. `.sql`, `.json`, `.ipynb`) are automatically grouped into a folder for that format when at least `--min-ext-group` files share the extension (default: `2`). Use `--folder-format` (`title`, `kebab`, `snake`, `pascal`) and `--rename-folders` to standardize folder naming safely with full `--restore` support. See [SKILL.md](./SKILL.md) for full agent instructions.

---

## Example Prompts

Once installed, trigger the skill naturally in your AI agent:

- *"Clean up my Downloads folder"* / *"Rapikan folder Downloads"*
- *"Find duplicate files in ~/Documents"*
- *"Clear caches in this project"* / *"Bersihin cache project ini"*
- *"Storage is full, check for junk and similar photos in ~/Pictures"*

---

## Repository Structure

```text
folder-tidy/
├── bin/
│   └── install.mjs          # npx CLI installer
├── scripts/
│   ├── clean_cache.py       # regenerable cache & junk cleaner
│   ├── find_duplicates.py   # content-based duplicate finder + quarantine/restore
│   ├── organize.py          # top-level file organizer + restore
│   └── similar_images.py    # perceptual dHash similar-image reporter
├── SKILL.md                 # agent skill instructions & safety rules
├── package.json             # npx/package metadata
└── README.md
```

## License

MIT
