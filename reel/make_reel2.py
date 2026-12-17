"""10 s, 1080x1920 animated Reel from source2.webp (Sachsen-Anhalt poster).

Usage: python3 make_reel2.py  ->  reel2_10s.mp4 (silent; add_music.py adds sound)
"""
import math, subprocess
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

W, H, FPS, DUR = 1080, 1920, 30, 10.0
N = int(FPS * DUR)
src = Image.open("source2.webp").convert("RGB")
SW, SH = src.size                                   # 941 x 1672
S = H / SH                                          # full-bleed 9:16 (poster is 941x1672 = 9:16)
PW, PH = int(SW * S), int(SH * S)
X0, Y0 = (W - PW) // 2, 0

def crop(x1, y1, x2, y2):
    return src.crop((x1, y1, x2, y2)).resize((int((x2 - x1) * S), int((y2 - y1) * S)), Image.LANCZOS)

# Poster pieces: (name, box in source px, start time, style)
PIECES = [
    ("stripes", (0, 0, 66, 1354),        0.0, "wipe"),
    ("stripes2",(0, 1546, 66, SH),       0.3, "wipe"),
    ("title",   (66, 0, 590, 150),        0.2, "left"),
    ("badge",   (590, 0, SW, 150),        0.5, "drop"),
    ("photo",   (66, 150, SW, 690),       0.8, "pop"),
    ("name",    (66, 690, SW, 758),       1.6, "left"),
    ("role",    (66, 758, SW, 822),       1.9, "right"),
    ("box1",    (66, 826, SW, 1006),      2.6, "right"),
    ("box2",    (66, 1008, SW, 1184),     3.3, "right"),
    ("box3",    (66, 1186, SW, 1354),     4.0, "right"),
    ("ask",     (0, 1354, SW, 1546),      4.8, "slam"),
    ("button",  (66, 1546, SW, SH),       5.5, "up"),
]
LAYERS = {n: (crop(*b), X0 + int(b[0] * S), Y0 + int(b[1] * S)) for n, b, _, _ in PIECES}

bg = src.resize((W, int(SH * W / SW)), Image.LANCZOS).crop((0, 0, W, H))
bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(45))).enhance(0.35)
black = Image.new("RGB", (PW, PH), (0, 0, 0))

def ease(t): t = max(0., min(1., t)); return 1 - (1 - t) ** 3
def back(t):
    t = max(0., min(1., t)); c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2

def put(c, img, x, y, a=1.0):
    if a <= 0: return
    m = None if a >= 1 else Image.new("L", img.size, int(255 * a))
    c.paste(img, (int(x), int(y)), m)

def scaled(img, s):
    return img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.BILINEAR)

def frame(i):
    t = i / FPS
    c = bg.copy()
    put(c, black, X0, Y0, ease(t / 0.3))
    shake = 0
    if 4.8 < t < 5.15:                                     # camera shake on the slam
        shake = 14 * math.sin((t - 4.8) * 90) * (1 - (t - 4.8) / 0.35)
    for name, _, t0, style in PIECES:
        img, x, y = LAYERS[name]
        k = (t - t0) / 0.45
        if k <= 0: continue
        a = 1.0
        if style == "wipe":
            h = int(img.height * ease(k / 1.2))
            if h < 1: continue
            img = img.crop((0, 0, img.width, h))
        elif style == "left":  x -= W * (1 - ease(k))
        elif style == "right": x += W * (1 - ease(k))
        elif style == "drop":
            y -= 200 * (1 - back(k))
            if t > 1.2 and int((t - 1.2) * 2.5) % 2 == 1:   # blinking "live" badge
                img = ImageEnhance.Brightness(img).enhance(1.35)
        elif style == "up":
            y += 120 * (1 - ease(k)); a = ease(k)
            if t > 6.0:                                     # pulse
                s = 1 + 0.05 * max(0, math.sin((t - 6.0) * 2 * math.pi * 1.2))
                w0, h0 = img.size; img = scaled(img, s)
                x -= (img.width - w0) / 2; y -= (img.height - h0) / 2
        elif style in ("pop", "slam"):
            s = (0.55 + 0.45 * back(k)) if style == "pop" else (1 + 0.7 * (1 - ease(k)))
            if style == "pop" and t > 1.3:                  # slow push-in on the portrait
                s = 1 + 0.04 * min(1, (t - 1.3) / 8.7)
            w0, h0 = img.size; img = scaled(img, s)
            x -= (img.width - w0) / 2; y -= (img.height - h0) / 2
            a = ease(k * 2)
        put(c, img, x + shake, y, a)

    for ts, (yt, yb) in ((6.5, (826, 1354)), (8.4, (0, 822))):    # light sweeps
        k = (t - ts) / 0.9
        if 0 < k < 1:
            band = Image.new("L", (W, H), 0)
            cx = -300 + k * (W + 600)
            top, bot = Y0 + yt * S, Y0 + yb * S
            ImageDraw.Draw(band).polygon([(cx - 90, bot), (cx + 30, top), (cx + 120, top), (cx + 0, bot)], fill=90)
            c.paste((255, 255, 255), (0, 0), band.filter(ImageFilter.GaussianBlur(20)))
    for tf, d, s in ((0.8, 0.2, 0.3), (4.8, 0.25, 0.45)):            # white flashes
        if tf < t < tf + d:
            c = Image.blend(c, Image.new("RGB", c.size, "white"), s * (1 - (t - tf) / d))
    if t > 9.6:
        c = Image.blend(c, Image.new("RGB", c.size, "black"), (t - 9.6) / 0.4 * 0.6)
    return c

ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
    "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
    "-vf", "setsar=1", "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart", "reel2_10s.mp4"],
    stdin=subprocess.PIPE)
for i in range(N):
    f = frame(i); ff.stdin.write(f.tobytes())
    if i in (12, 30, 60, 90, 120, 146, 160, 200): f.save(f"/tmp/claude-0/s/211598279626/scratchpad/p2_{i:03d}.jpg", quality=80)
ff.stdin.close(); ff.wait(); print("video done")
