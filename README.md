# folder-tidy

Skill & helper scripts to clean up folders safely (preview-first, reversible where possible):

- `scripts/clean_cache.py` — clear regenerable project/browser caches
- `scripts/find_duplicates.py` — find duplicate files by content (quarantine + `--restore`, strict same-name rule for images)
- `scripts/similar_images.py` — report visually similar images via dHash (requires `pillow`, report-only)
- `scripts/organize.py` — sort top-level files into type folders (`--restore` supported)

See [SKILL.md](./SKILL.md) for usage and safety rules.
