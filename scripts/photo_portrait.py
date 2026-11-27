# /// script
# dependencies = ["pillow", "numpy"]
# ///
"""Convert an image to a Braille portrait, light on dark.

    uv run scripts/photo_portrait.py IMAGE OUT.txt --cols 28 --crop .26 .03 .70 .60

Crop is left top right bottom as fractions of the image. --mask takes a polygon
("x,y x,y ...", in pixels) around the subject; everything outside goes dark.
"""
import argparse

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

BITS = ((1, 8), (2, 16), (4, 32), (64, 128))


def blur(a, r):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype("uint8"))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r))) / 255


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("out")
    ap.add_argument("--cols", type=int, default=28)
    ap.add_argument("--crop", type=float, nargs=4, default=[0, 0, 1, 1])
    ap.add_argument("--mask")
    ap.add_argument("--mask-image", help="grayscale cutout the same size as the image")
    ap.add_argument("--rim", type=float, default=0, help="brighten the outline, for dark hair on dark")
    ap.add_argument("--lift", type=float, default=.62, help="tone that counts as white")
    ap.add_argument("--gamma", type=float, default=1.15, help="higher is darker")
    ap.add_argument("--local", type=float, default=1.1, help="local contrast")
    ap.add_argument("--sharp", type=float, default=1.4, help="edge sharpening")
    ap.add_argument("--dither", type=float, default=.8, help="0 is hard black and white")
    ap.add_argument("--floor", type=float, default=.1, help="dots darker than this stay off")
    a = ap.parse_args()

    src = ImageOps.exif_transpose(Image.open(a.image)).convert("L")
    # blur radii assume a crop about 524px wide
    f = 524 / ((a.crop[2] - a.crop[0]) * src.width)
    if abs(f - 1) > .1:
        src = src.resize((round(src.width * f), round(src.height * f)), Image.LANCZOS)
    w, h = src.size
    raw = np.asarray(src) / 255
    mean = blur(raw, 60)
    std = np.sqrt(np.maximum(blur((raw - mean) ** 2 * 4, 60) / 4, 0)) + .07
    v = np.clip(raw / a.lift, 0, 1) ** a.gamma + a.local * (raw - mean) / std * .12
    v = np.clip(v + a.sharp * (v - blur(v, 5)), 0, 1)
    if a.mask:
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).polygon([tuple(map(float, p.split(","))) for p in a.mask.split()], fill=255)
        v = v * blur(np.asarray(m) / 255, 3)
    if a.mask_image:
        m = np.asarray(Image.open(a.mask_image).convert("L").resize((w, h), Image.LANCZOS)) / 255
        edge = np.clip(m - blur(m, 7), 0, 1) * 2
        v = np.clip(v * m + a.rim * edge, 0, 1)
    x0, y0, x1, y1 = int(a.crop[0] * w), int(a.crop[1] * h), int(a.crop[2] * w), int(a.crop[3] * h)
    im = Image.fromarray((v[y0:y1, x0:x1] * 255).astype("uint8"))
    rows = round(a.cols * 2 * im.height / im.width / 4)
    tone = np.asarray(im.resize((a.cols * 2, rows * 4), Image.BOX)) / 255

    err, on = tone.copy(), np.zeros(tone.shape, bool)
    H, W = tone.shape
    for y in range(H):
        s = 1 if y % 2 == 0 else -1
        for x in range(W)[::s]:
            on[y, x] = err[y, x] > .5 and tone[y, x] > a.floor
            d = (err[y, x] - on[y, x]) * a.dither
            for dx, dy, k in ((s, 0, 7), (-s, 1, 3), (0, 1, 5), (s, 1, 1)):
                if 0 <= x + dx < W and y + dy < H:
                    err[y + dy, x + dx] += d * k / 16
    lines = ["".join(chr(0x2800 + sum(BITS[j][i] for j in range(4) for i in range(2)
                                      if on[r * 4 + j, c * 2 + i]))
                     for c in range(a.cols)).rstrip("\u2800") for r in range(rows)]
    with open(a.out, "w") as f:
        f.write("\n".join(lines).strip("\n") + "\n")


if __name__ == "__main__":
    main()
