"""Pick the next two unposted numbers, build the image and caption.

Writes out/<stamp>.jpg and out/<stamp>.txt and prints KEY=VALUE lines for the workflow.
MODE env: day | video | night (default: by Baku hour; video is the 14:00 Reel).
"""
import datetime as dt
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda f: os.path.join(HERE, f)

TITLES = [
    "👑 Bu günün təklifi — Premium nömrələr!",
    "💎 Seçilmiş nömrələr — yalnız bu gün!",
    "🔥 Prestijinizi seçin!",
    "✨ Gözəl nömrə — gözəl başlanğıc!",
    "🏆 VIP nömrələr satışda!",
    "🎄 Yeni il təklifi — Premium nömrələr!",
    "⭐ Yadda qalan nömrə istəyirsiniz?",
    "💫 Nömrəniz sizin imzanızdır!",
    "👑 Elit nömrələr — məhdud sayda!",
    "🔱 Premium seçim, premium görünüş!",
]
CALLS = [
    "Belə nömrələr hər gün qarşına çıxmır! 💎",
    "Gözləməyin — gözəl nömrələr tez satılır! ⏳",
    "Yeni ilə yeni nömrə ilə başlayın! 🎄",
    "Prestij detallarda gizlənir. 👑",
    "Asan yadda qalan nömrə — işiniz üçün ən yaxşı vizit kartı! 💼",
    "Sənədləşmə sürətli və etibarlıdır. ✅",
]
TAGS_MAIN = ["#premiumnömrə", "#gözəlnömrə", "#vipnömrə", "#nömrəsatışı", "#xüsusinömrə",
             "#premiumnomre", "#gozelnomre", "#vipnomre", "#nomresatisi", "#seçilmişnömrə"]
TAGS_REGION = ["#bakı", "#baku", "#sumqayıt", "#gəncə", "#xırdalan", "#mingəçevir", "#lənkəran",
               "#şəki", "#şirvan", "#quba", "#azərbaycan", "#azerbaijan"]
TAGS_ALWAYS = ["#telefontəmiri", "#bakı", "#azərbaycan", "#protechtor"]
TAGS_SEASON = ["#yeniil2027", "#bayramtəklifi", "#yeniil"]
OPS = {"055": "Bakcell", "099": "Bakcell", "070": "Nar", "077": "Nar"}


def read(f):
    with open(P(f), encoding="utf-8") as h:
        return [l.strip() for l in h if l.strip() and not l.startswith("#")]


def main():
    now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=4)
    mode = os.environ.get("MODE") or ("day" if now.hour < 15 else "night")
    # one post per slot: a run before the slot hour belongs to the previous day (late schedule)
    slot = f"{(now - dt.timedelta(hours={'day': 11, 'video': 14}.get(mode, 19))).date()} {mode}"
    with open(P("posted.txt"), encoding="utf-8") as h:
        if f"# slot {slot}" in h.read():
            print("SKIP=1")
            return
    posted = set(read("posted.txt"))
    queue = [l for l in read("numbers.txt") if l.split("|")[0] not in posted]
    if len(queue) < 2:
        print("EMPTY=1")
        return
    pair = queue[:2]
    stamp = now.strftime("%Y%m%d-%H%M") + "-" + mode
    os.makedirs(P("out"), exist_ok=True)
    ext = "mp4" if mode == "video" else "jpg"
    img = P(f"out/{stamp}.{ext}")
    maker = [P("make_video.py")] if mode == "video" else [P("make_post.py"), mode]
    subprocess.run([sys.executable, *maker, pair[0], pair[1], img], check=True, stdout=subprocess.DEVNULL)

    rnd = random.Random(stamp)
    lines = [rnd.choice(TITLES), ""]
    ops = set()
    for item in pair:
        num, price = item.split("|")
        op = OPS.get(num[:3], "")
        ops.add(op.lower())
        lines.append(f"🔹 {num} — {price} AZN ({op})")
    lines += ["", rnd.choice(CALLS), "",
              "📲 WhatsApp: +994 55 311 55 44",
              "✉️ Ətraflı məlumat üçün Direct-ə yazın", ""]
    tags = TAGS_ALWAYS + rnd.sample(TAGS_MAIN, 6) + ["#" + o for o in sorted(ops) if o]
    tags += sorted({"#0" + i.split("|")[0][1:3] for i in pair})
    tags += ["#bakı"] + rnd.sample([t for t in TAGS_REGION if t != "#bakı"], 5) + rnd.sample(TAGS_SEASON, 2)
    lines.append(" ".join(dict.fromkeys(tags)))
    cap = P(f"out/{stamp}.txt")
    with open(cap, "w", encoding="utf-8") as h:
        h.write("\n".join(lines) + "\n")
    print(f"IMG=social/out/{stamp}.{ext}")
    print(f"CAP=social/out/{stamp}.txt")
    print("PAIR=" + ",".join(i.split("|")[0] for i in pair))
    print(f"SLOT={slot}")


if __name__ == "__main__":
    main()
