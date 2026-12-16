"""Render a 10 s, 1080x1920 (9:16) animated Facebook Reel from source.webp.

Usage: python3 make_reel.py  ->  reel_10s.mp4
Sections of the poster are cut out and animated in one after another.
"""
import subprocess
from PIL import Image, ImageFilter, ImageDraw, ImageEnhance
import math

W, H, FPS, DUR = 1080, 1920, 30, 10.0
N = int(FPS * DUR)

src = Image.open("source.webp").convert("RGB")
SW, SH = src.size                       # 1122 x 1402
S = W / SW                              # scale poster to full width
PH = int(SH * S)                        # poster height on canvas
Y0 = (H - PH) // 2 - 60                 # poster top (nudged up: Reels UI covers the bottom)

def crop(y1, y2):
    return src.crop((0, y1, SW, y2)).resize((W, int((y2 - y1) * S)), Image.LANCZOS)

# (name, y1, y2, start time, style)
SECTIONS = [
    ("name",     590,  728, 0.9, "left"),
    ("headline", 728,  900, 1.5, "pop"),
    ("sub",      900, 1065, 2.4, "right"),
    ("stats",   1065, 1198, 3.2, "up"),
    ("question",1198, 1282, 4.0, "left"),
    ("cta",     1282, SH,   4.7, "pop"),
]
layers = {n: (crop(a, b), int(a * S)) for n, a, b, _, _ in SECTIONS}
photo = src.crop((0, 0, SW, 600)).resize((W, int(600 * S)), Image.LANCZOS)

# background: blurred, darkened poster filling 9:16
bg = src.resize((int(SW * H / SH * 1.05), int(H * 1.05)), Image.LANCZOS)
bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(40))).enhance(0.45)

# navy plate the lower sections land on
plate = Image.new("RGB", (W, PH - int(590 * S)), (2, 22, 75))

def ease_out(t):   # cubic
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3

def back_out(t):   # overshoot "pop"
    t = max(0.0, min(1.0, t)); c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2

def paste_alpha(canvas, img, x, y, a):
    if a <= 0: return
    if a >= 1: canvas.paste(img, (int(x), int(y))); return
    canvas.paste(img, (int(x), int(y)), Image.new("L", img.size, int(255 * a)))

def frame(i):
    t = i / FPS
    c = bg.copy()

    # 1. photo: fade in + slow Ken Burns zoom for the whole clip
    z = 1.12 - 0.12 * ease_out(t / 3.0) + 0.03 * (t / DUR)
    pw, ph = int(W * z), int(photo.height * z)
    p = photo.resize((pw, ph), Image.BILINEAR).crop(((pw - W) // 2, ph - photo.height, (pw - W) // 2 + W, ph))
    paste_alpha(c, p, 0, Y0, ease_out(t / 0.6))
    paste_alpha(c, plate, 0, Y0 + int(590 * S), ease_out((t - 0.5) / 0.5))

    # 2. sections
    for name, _, _, t0, style in SECTIONS:
        img, oy = layers[name]
        k = (t - t0) / 0.5
        if k <= 0: continue
        x, y, a = 0, Y0 + oy, 1.0
        if style == "left":  x = -W * (1 - ease_out(k))
        elif style == "right": x = W * (1 - ease_out(k))
        elif style == "up":  y += 80 * (1 - ease_out(k)); a = ease_out(k)
        elif style == "pop":
            s = max(0.05, back_out(k))
            if name == "cta" and t > 5.3:      # heartbeat pulse until the end
                s = 1 + 0.045 * max(0, math.sin((t - 5.3) * 2 * math.pi * 1.2))
            img = img.resize((max(1, int(W * s)), max(1, int(img.height * s))), Image.BILINEAR)
            x = (W - img.width) / 2
            y = Y0 + oy + (layers[name][0].height - img.height) / 2
            a = ease_out(k * 2)
        paste_alpha(c, img, x, y, a)

    # 3. light sweep across the name + headline (t = 5.6–6.4 s and 8.2–9.0 s)
    for ts in (5.6, 8.2):
        k = (t - ts) / 0.8
        if 0 < k < 1:
            band = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(band)
            cx = -300 + k * (W + 600)
            top, bot = Y0 + int(590 * S), Y0 + int(900 * S)
            d.polygon([(cx - 60, bot), (cx + 20, top), (cx + 110, top), (cx + 30, bot)], fill=110)
            band = band.filter(ImageFilter.GaussianBlur(18))
            c.paste((255, 255, 255), (0, 0), band)

    # 4. quick flash on the headline pop + fade to black at the very end
    if 1.5 < t < 1.7:
        c = Image.blend(c, Image.new("RGB", c.size, "white"), 0.35 * (1 - (t - 1.5) / 0.2))
    if t > 9.6:
        c = Image.blend(c, Image.new("RGB", c.size, "black"), (t - 9.6) / 0.4 * 0.6)
    return c

ff = subprocess.Popen([
    "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
    "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
    "-f", "lavfi", "-t", str(DUR), "-i", "anullsrc=r=44100:cl=stereo",
    "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
    "-profile:v", "high", "-movflags", "+faststart",
    "-c:a", "aac", "-b:a", "128k", "-shortest", "reel_10s.mp4"], stdin=subprocess.PIPE)
for i in range(N):
    ff.stdin.write(frame(i).tobytes())
    if i in (15, 45, 75, 110, 150, 200, 260): frame(i).save(f"preview_{i:03d}.jpg", quality=80)
ff.stdin.close(); ff.wait()
print("done")
