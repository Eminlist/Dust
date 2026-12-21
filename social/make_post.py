"""Build an Instagram post image for two numbers.

Usage: python make_post.py MODE "055 331 13 11|2000" "077 311 31 33|2000" OUT.jpg
MODE: day (white template) or night (black template).
"""
import os, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
T = lambda *p: os.path.join(HERE, *p)
FONT = T("fonts", "Roboto.ttf")
FONT_I = T("fonts", "Roboto-Italic.ttf")

# Operator by prefix (only operators with a badge on the template)
BAKCELL = ("055", "099")
NAR = ("070", "077")

# Row geometry on templates/rows.png (second row is ROW_DY lower)
ROW_DY = 200
NUM_BOX = (664, 446, 1180, 536)       # old number area to clear
NUM_X, NUM_BASE = 668, 532            # new number position
BADGE = {"bakcell": (508, 432, 646, 562), "nar": (508, 632, 646, 762)}
TAG_BOX = (905, 545, 1190, 600)       # price text on the gold tag
TAG_RIGHT, TAG_BASE = 1180, 594


def operator(num):
    p = num.replace(" ", "")[:3]
    if p in BAKCELL:
        return "bakcell"
    if p in NAR:
        return "nar"
    raise SystemExit(f"No badge for operator of {num}")


def font(path, size, wght):
    f = ImageFont.truetype(path, size)
    f.set_variation_by_axes([wght, 75])
    return f


def inpaint(img, box, bright, thr):
    x0, y0, x1, y1 = box
    a = np.array(img)
    roi = a[y0:y1, x0:x1]
    g = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY)
    m = ((g > thr) if bright else (g < thr)).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((7, 7), np.uint8), iterations=2)
    a[y0:y1, x0:x1] = cv2.inpaint(roi, m, 9, cv2.INPAINT_TELEA)
    return Image.fromarray(a)


def gold_number(img, x, base, text, size=140, maxw=512, gap=16):
    groups = text.split(" ")
    while True:
        f = font(FONT, size, 750)
        w = sum(f.getlength(g) for g in groups) + gap * (len(groups) - 1)
        if w <= maxw:
            break
        size -= 2
    mask = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(mask)
    cx = x
    for g in groups:
        d.text((cx, base), g, font=f, fill=255, anchor="ls")
        cx += f.getlength(g) + gap
    bb = mask.getbbox()
    grad = Image.new("RGB", img.size)
    gd = ImageDraw.Draw(grad)
    for y in range(bb[1], bb[3] + 1):
        t = (y - bb[1]) / max(1, bb[3] - bb[1])
        if t < .45:
            c = (255, 255, int(235 - 60 * t / .45))
        else:
            u = (t - .45) / .55
            c = (255, int(228 - 48 * u), int(120 - 70 * u))
        gd.line([(0, y), (img.width, y)], fill=c)
    img.paste((40, 22, 0), (0, 0), mask.filter(ImageFilter.MaxFilter(5)))
    glow = mask.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(min(255, v * .55)))
    img.paste((255, 200, 70), (0, 0), glow)
    img.paste(grad, (0, 0), mask)
    return img


def price_tag(img, dy, price):
    if str(price) == "2000":
        return img  # template already says "- 2000 AZN"
    box = (TAG_BOX[0], TAG_BOX[1] + dy, TAG_BOX[2], TAG_BOX[3] + dy)
    img = inpaint(img, box, bright=False, thr=110)
    f = font(FONT_I, 58, 900)
    d = ImageDraw.Draw(img)
    d.text((TAG_RIGHT, TAG_BASE + dy), f"– {price} AZN", font=f, fill=(24, 16, 6), anchor="rs")
    return img


def build_rows(items):
    img = Image.open(T("templates", "rows.png")).convert("RGB")
    src = img.copy()
    # badges: put the right operator badge on each row
    for i, (num, _) in enumerate(items):
        want = operator(num)
        have = "bakcell" if i == 0 else "nar"
        if want != have:
            b = BADGE[want]
            patch = src.crop(b)
            m = Image.new("L", patch.size, 0)
            ImageDraw.Draw(m).rounded_rectangle((4, 4, patch.width - 5, patch.height - 5), 22, fill=255)
            m = m.filter(ImageFilter.GaussianBlur(3))
            dst = BADGE[have]
            img.paste(patch, (dst[0], dst[1]), m)
    for i, (num, price) in enumerate(items):
        dy = i * ROW_DY
        img = inpaint(img, (NUM_BOX[0], NUM_BOX[1] + dy, NUM_BOX[2], NUM_BOX[3] + dy), True, 70)
        img = gold_number(img, NUM_X, NUM_BASE + dy, num)
        img = price_tag(img, dy, price)
    return img


def rows_mask(size):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    for dy in (0, ROW_DY):
        d.rounded_rectangle((14, 22 + dy, 745, 165 + dy), radius=40, fill=255)
        d.polygon([(398, 143 + dy), (748, 133 + dy), (724, 207 + dy), (383, 207 + dy)], fill=255)
    return m.filter(ImageFilter.GaussianBlur(1.5))


def compose(rows_img, mode):
    rows = rows_img.crop((480, 400, 1254, 830))
    mask = rows_mask(rows.size)
    s = 0.944
    nw, nh = int(rows.width * s), int(rows.height * s)
    rows = rows.resize((nw, nh), Image.LANCZOS)
    mask = mask.resize((nw, nh), Image.LANCZOS)
    base = Image.open(T("templates", f"{mode}.png")).convert("RGB")
    a = np.array(base)
    m = np.zeros(a.shape[:2], np.uint8)
    m[490:880, 566:1250] = 255
    if mode == "night":
        fm = cv2.GaussianBlur(m, (0, 0), 12).astype(np.float32)[..., None] / 255
        a = (a * (1 - fm) + np.array([14, 11, 8]) * fm).astype(np.uint8)
    else:
        a = cv2.inpaint(a, m, 25, cv2.INPAINT_TELEA)
    base = Image.fromarray(a)
    px, py = 532, 484
    sh = Image.new("L", base.size, 0)
    sh.paste(mask, (px + 6, py + 10))
    sh = sh.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * .45))
    base.paste((60, 40, 10), (0, 0), sh)
    base.paste(rows, (px, py), mask)
    return base


def main():
    mode, a, b, out = sys.argv[1:5]
    items = [tuple(x.split("|")) for x in (a, b)]
    img = compose(build_rows(items), mode)
    img.save(out, "JPEG", quality=92)
    print("saved", out)


if __name__ == "__main__":
    main()
