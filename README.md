# folder-tidy

Skill & helper scripts to clean up folders safely (preview-first, reversible where possible):

- `scripts/clean_cache.py` — clear regenerable project/browser caches
- `scripts/find_duplicates.py` — find duplicate files by content (quarantine + `--restore`, strict same-name rule for images)
- `scripts/similar_images.py` — report visually similar images via dHash (requires `pillow`, report-only)
- `scripts/organize.py` — sort top-level files into type folders (`--restore` supported)

See [SKILL.md](./SKILL.md) for usage and safety rules.

## Install via npx

Interactive installer (prompts for target agent directories):

```bash
npx folder-tidy
```

Non-interactive examples:

```bash
# Install to specific target(s): gemini, claude, agents, local, all
npx folder-tidy --target gemini,claude

# Install to all global agent directories (~/.gemini/config/skills, ~/.claude/skills, ~/.agents/skills)
npx folder-tidy --global

# Install to current project (.claude/skills & .agents/skills)
npx folder-tidy --local

# Preview without modifying files
npx folder-tidy --target all --dry-run

# Uninstall
npx folder-tidy --uninstall --target local
```
