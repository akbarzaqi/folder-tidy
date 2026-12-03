#!/usr/bin/env python3
"""Report visually similar (not identical) images using a perceptual hash (dHash). REPORT ONLY.

This script never moves, renames or deletes anything. Similar images have different content
(resized, recompressed, slightly edited, burst photos...) and must be reviewed by the user.
Requires Pillow: pip install pillow
"""
import argparse, json, os, sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow is required: pip install pillow")

EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff"}
SKIP_DIRS = {".git", "node_modules", "_duplicates_quarantine"}
RESAMPLE = getattr(getattr(Image, "Resampling", Image), "LANCZOS")


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"


def dhash(path, size=8):
    with Image.open(path) as im:
        w, h = im.size
        small = im.convert("L").resize((size + 1, size), RESAMPLE)
        px = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
    bits = 0
    for r in range(size):
        for c in range(size):
            bits = (bits << 1) | (px[r * (size + 1) + c] > px[r * (size + 1) + c + 1])
    return bits, (w, h)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder")
    ap.add_argument("--threshold", type=int, default=5,
                    help="max hash distance (0-64). Lower = stricter. Default 5")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    root = Path(a.folder).resolve()
    if not root.is_dir():
        sys.exit(f"Not a folder: {root}")

    imgs = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            p = Path(dp) / fn
            if p.suffix.lower() in EXTS and not p.is_symlink():
                try:
                    h, dims = dhash(p)
                    imgs.append({"path": p, "hash": h, "dims": dims, "size": p.stat().st_size})
                except Exception:
                    pass

    parent = list(range(len(imgs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(imgs)):
        for j in range(i + 1, len(imgs)):
            if bin(imgs[i]["hash"] ^ imgs[j]["hash"]).count("1") <= a.threshold:
                parent[find(i)] = find(j)
    clusters = {}
    for i in range(len(imgs)):
        clusters.setdefault(find(i), []).append(imgs[i])
    groups = [g for g in clusters.values() if len(g) > 1]

    out = [[{"path": str(x["path"]), "width": x["dims"][0], "height": x["dims"][1], "bytes": x["size"]}
            for x in sorted(g, key=lambda x: -x["size"])] for g in groups]
    if a.json:
        print(json.dumps({"images_scanned": len(imgs), "similar_groups": out}, indent=2))
        return
    print(f"Folder: {root}\nImages scanned: {len(imgs)} | Similar groups: {len(out)} (threshold {a.threshold})\n")
    for n, g in enumerate(out, 1):
        print(f"Group {n}:")
        for x in g:
            print(f"    {x['width']}x{x['height']}  {human(x['bytes']):>9}  {x['path']}")
    print("\nREPORT ONLY: nothing was moved or deleted. Review these manually.")


if __name__ == "__main__":
    main()
