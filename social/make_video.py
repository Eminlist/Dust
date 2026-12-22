"""Write two numbers over the base video: make_video.py NUM1|PRICE NUM2|PRICE OUT.mp4"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda *f: os.path.join(HERE, *f)
# Bakcell / Nar logo areas on templates/rows.png
BADGE = {"bakcell": (508, 432, 646, 562), "nar": (508, 632, 646, 762)}
BAKCELL = ("055", "099")


def cut(ref, box, k=1.32):
    p = ref.crop(box)
    p = p.resize((round(p.width * k), round(p.height * k)), Image.LANCZOS)
    m = Image.new("L", (p.width * 4, p.height * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle((3, 3, m.width - 4, m.height - 4), m.height // 2, fill=255)
    p.putalpha(m.resize(p.size, Image.LANCZOS))
    return p


def logo(rows, op, color):
    box = BADGE[op]
    b = rows.crop((box[0] + 12, box[1] + 12, box[2] - 12, box[3] - 16)).convert("L")
    a = b.point(lambda v: 255 if v < 70 else 0 if v > 130 else int((130 - v) * 4.25))
    a = a.crop(a.getbbox())
    if op == "nar":  # drop the speech-bubble tail under "nar"
        a = a.crop((0, 0, int(a.width * 0.86), int(a.height * 0.6)))
        a = a.crop(a.getbbox())
    s = 112 / max(a.size)
    a = a.resize((round(a.width * s), round(a.height * s)), Image.LANCZOS)
    im = Image.new("RGBA", a.size, color)
    im.putalpha(a)
    return im


def font(size, weight):
    f = ImageFont.truetype(P("fonts", "Roboto.ttf"), size)
    f.set_variation_by_axes([weight if a["name"] in (b"Weight", "Weight") else a["default"] for a in f.get_variation_axes()])
    return f


def overlay(items):
    ref = Image.open(P("video", "buttons.png")).convert("RGBA").resize((612, 408), Image.LANCZOS)
    rows = Image.open(P("templates", "rows.png")).convert("RGB")
    ov = Image.new("RGBA", (720, 1280))
    g = ImageDraw.Draw(ov)
    # (source row on buttons.png, number colour, price colour): gold row, then black row
    styles = [(61, (25, 18, 8), (25, 18, 8)), (220, (255, 255, 255), (244, 196, 70))]
    for i, ((num, price), (sy, numc, pricec)) in enumerate(zip(items, styles)):
        y = 800 + i * 178
        c = cut(ref, (53, sy, 176, sy + 123))
        p = cut(ref, (198, sy, 560, sy + 123))
        x = (720 - c.width - 16 - p.width) // 2
        ov.alpha_composite(c, (x, y))
        ov.alpha_composite(p, (x + c.width + 16, y))
        op = "bakcell" if num[:3] in BAKCELL else "nar"
        lg = logo(rows, op, numc if i == 0 else pricec)
        ov.alpha_composite(lg, (x + (c.width - lg.width) // 2, y + (c.height - lg.height) // 2))
        cx = x + c.width + 16 + p.width // 2
        g.text((cx, y + 66), num, font=font(56, 800), fill=numc, anchor="mm")
        g.text((cx, y + 121), price + " AZN", font=font(32, 700), fill=pricec, anchor="mm")
    return ov


def main():
    first, second, out = sys.argv[1:4]
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "overlay.png")
        overlay([first.split("|"), second.split("|")]).save(png)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", P("video", "base.mp4"), "-i", png,
                        "-filter_complex", "[0][1]overlay=0:0,format=yuv420p", "-c:v", "libx264", "-crf", "20",
                        "-c:a", "copy", "-movflags", "+faststart", out], check=True)


if __name__ == "__main__":
    main()
