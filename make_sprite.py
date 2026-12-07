#!/usr/bin/env python3
"""Convert a character/mascot image into a crisp 64x64 pixel-art SVG sprite fragment.

Requires Pillow (e.g. `apt install python3-pil` or `pip install pillow`).
"""

import argparse
from collections import deque
from pathlib import Path
from PIL import Image, ImageEnhance


def main():
    ap = argparse.ArgumentParser(description="Generate pixel-art SVG sprite for agy-milestokens")
    ap.add_argument("image", help="Input image path (.jpg / .png)")
    ap.add_argument("--out-dir", default="sprite", help="Output directory (default: sprite)")
    ap.add_argument("--grid", type=int, default=64, help="Pixel grid size (default: 64)")
    ap.add_argument("--colors", type=int, default=40, help="Palette size (default: 40)")
    ap.add_argument("--crop-bottom", type=float, default=0.62, help="Crop height ratio from top (default: 0.62, set 1.0 for full image)")
    ap.add_argument("--crop-width", type=float, default=0.68, help="Crop width ratio around center (default: 0.68, set 1.0 for full width)")
    ap.add_argument("--bg-threshold", type=int, default=236, help="White background flood-fill RGB threshold (default: 236)")
    ap.add_argument("--no-remove-bg", action="store_true", help="Keep original background")
    ap.add_argument("--preview", default="", help="Optional PNG preview output path")
    args = ap.parse_args()

    img = Image.open(args.image).convert("RGBA")
    W, H = img.size

    crop_w = max(1, int(W * min(1.0, args.crop_width)))
    crop_h = max(1, int(H * min(1.0, args.crop_bottom)))
    cx = W // 2
    x0 = max(0, cx - crop_w // 2)
    x1 = min(W, x0 + crop_w)
    cropped = img.crop((x0, 0, x1, crop_h))

    side = max(cropped.size)
    sq = Image.new("RGBA", (side, side), (255, 255, 255, 255))
    sq.paste(cropped, ((side - cropped.width) // 2, side - cropped.height))

    sq_rgb = ImageEnhance.Color(sq.convert("RGB")).enhance(1.35)
    sq_rgb = ImageEnhance.Contrast(sq_rgb).enhance(1.12)

    G = args.grid
    small = sq_rgb.resize((G, G), Image.Resampling.LANCZOS).convert("RGBA")
    px = small.load()

    if not args.no_remove_bg:
        visited = [[False] * G for _ in range(G)]
        q = deque()
        th = args.bg_threshold

        def is_bg(r, g, b):
            return r >= th and g >= th and b >= th

        for x in range(G):
            for y in (0, G - 1):
                if is_bg(*px[x, y][:3]):
                    visited[y][x] = True
                    q.append((x, y))
        for y in range(G):
            for x in (0, G - 1):
                if not visited[y][x] and is_bg(*px[x, y][:3]):
                    visited[y][x] = True
                    q.append((x, y))

        while q:
            x, y = q.popleft()
            px[x, y] = (0, 0, 0, 0)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < G and 0 <= ny < G and not visited[ny][nx]:
                    if is_bg(*px[nx, ny][:3]):
                        visited[ny][nx] = True
                        q.append((nx, ny))

    rgb_small = Image.new("RGB", (G, G), (255, 255, 255))
    rgb_small.paste(small, mask=small.split()[3])
    method = getattr(Image.Quantize, "LIBIMAGEQUANT", Image.Quantize.MEDIANCUT)
    try:
        quant = rgb_small.quantize(colors=args.colors, method=method, dither=Image.Dither.NONE).convert("RGB")
    except Exception:
        quant = rgb_small.quantize(colors=args.colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    qpx = quant.load()

    # Fit into 320x320 inside left 340x392 stage
    cell = max(1, 320 // G)
    ox = 24 + (340 - G * cell) // 2
    oy = 42

    palette = {}
    rects = []
    preview = Image.new("RGB", (G * 6, G * 6), (246, 240, 224)) if args.preview else None
    ppx = preview.load() if preview else None

    for y in range(G):
        x = 0
        while x < G:
            if px[x, y][3] == 0:
                x += 1
                continue
            col = qpx[x, y]
            x_start = x
            while x < G and px[x, y][3] > 0 and qpx[x, y] == col:
                x += 1
            w = x - x_start
            hc = f"#{col[0]:02x}{col[1]:02x}{col[2]:02x}"
            if hc not in palette:
                palette[hc] = f"p{len(palette)}"
            cls = palette[hc]
            rects.append(f'<rect x="{ox + x_start * cell}" y="{oy + y * cell}" width="{w * cell}" height="{cell}" class="{cls}"/>')
            if ppx:
                for xx in range(x_start, x):
                    for dy in range(6):
                        for dx in range(6):
                            ppx[xx * 6 + dx, y * 6 + dy] = col

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    css = "".join(f".{cls}{{fill:{hc}}}" for hc, cls in palette.items())
    (out_dir / "agy_cat_sprite.css").write_text(css, encoding="utf-8")
    (out_dir / "agy_cat_sprite.svgfrag").write_text("".join(rects), encoding="utf-8")
    if preview and args.preview:
        preview.save(args.preview)
    print(f"Done! Colors={len(palette)}, Rects={len(rects)}, Saved to {out_dir}/")


if __name__ == "__main__":
    main()
