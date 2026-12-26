#!/usr/bin/env python3
"""Make POV "impossible trick" Shorts/Reels (9:16, one take, sound drop on the reveal).

  python3 make_short.py list                      show the trick ideas in concepts.json
  python3 make_short.py prompt coin_glass         print the prompt (paste into any AI video app)
  python3 make_short.py make coin_glass           AI-generate + finish   (needs GEMINI_API_KEY, paid)
  python3 make_short.py make coin_glass --draft   same, cheap low-resolution test
  python3 make_short.py finish my.mp4 --reveal 6  finish a clip you filmed or made elsewhere (free)

Results go to out/. See README.md.
"""
import argparse, base64, json, mimetypes, os, re, subprocess, sys, tempfile, time, wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
MODEL = "gemini-omni-1.2-flash"
# Approximate USD per second of video, Dec 2026. Check ai.google.dev/gemini-api/docs/pricing.
PRICE = {"360p": 0.023, "720p": 0.07, "1080p": 0.104, "4k": 0.209}
W, H, FPS, SR = 1080, 1920, 30, 44100
FONTS = ["/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
         "C:/Windows/Fonts/arialbd.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def load():
    return json.loads((HERE / "concepts.json").read_text(encoding="utf-8"))


def get_concept(data, name):
    if name not in data["concepts"]:
        sys.exit(f"Unknown trick '{name}'. Choose from: {', '.join(data['concepts'])}")
    return data["concepts"][name]


def build_prompt(data, c, has_ref=False):
    spectator = data["spectator"]
    if has_ref:
        spectator = ("the same person as in the reference image (identical face, hair and clothes; "
                     "do not use the image as the literal first frame)")
    who = f"SPECTATOR: {spectator}.\n" if c.get("spectator", True) else ""
    beats = "\n".join(f"[{a}-{b}s] {text}" for a, b, text in c["beats"])
    return (f"{data['style']}\n{who}SETTING: {c['setting']}\n"
            f"ACTION, exact timing:\n{beats}\n{data['rules']}")


# ---------------------------------------------------------------- AI generation
def generate(prompt, seconds, resolution, ref, dest):
    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("GEMINI_API_KEY is not set. Create a key at aistudio.google.com, or use the free\n"
                 "route: 'prompt' to copy the text into a video app, then 'finish' on the result.")
    try:
        from google import genai
    except ImportError:
        sys.exit("Install the Google SDK first:  pip install -r requirements.txt")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          # One attempt only: an automatic retry could be billed twice.
                          http_options={"api_version": "v1beta", "retry_options": {"attempts": 1}})
    content = [{"type": "text", "text": prompt}]
    if ref:
        mime = mimetypes.guess_type(ref)[0] or "image/jpeg"
        content.insert(0, {"type": "image", "mime_type": mime,
                           "data": base64.b64encode(Path(ref).read_bytes()).decode()})
    t0 = time.time()
    try:
        result = client.interactions.create(
            model=MODEL, input=content, timeout=1200,
            response_format={"type": "video", "aspect_ratio": "9:16", "resolution": resolution,
                             "duration": f"{seconds}s", "delivery": "uri"})
    except Exception as e:                          # the SDK has several unrelated error classes
        sys.exit(f"Google's API refused or dropped the request: {e}\n"
                 "Check your usage at aistudio.google.com before retrying.")
    video = result.output_video
    if not video:
        sys.exit(f"No video returned (status: {result.status}). The prompt may have been "
                 "blocked by the safety filter; reword it and retry.")
    print(f"Generated in {time.time() - t0:.0f}s, interaction {result.id}")
    # The clip is already paid for, so save it untouched before doing anything else.
    if video.data:
        dest.write_bytes(base64.b64decode(video.data))
        return
    for attempt in range(6):                        # downloading again costs nothing
        try:
            dest.write_bytes(client.files.download(file=video.uri))
            return
        except Exception as e:
            error = e
            time.sleep(5 * (attempt + 1))
    sys.exit(f"The video was made but could not be downloaded: {error}\n"
             f"It is still at {video.uri} for a limited time (open with your API key).")


# ---------------------------------------------------------------- original soundtrack
def soundtrack(path, dur, reveal, seed):
    """Synthesised music: tense loop -> near-silence -> drop exactly on the reveal."""
    import numpy as np
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    mix = np.zeros(n)

    def add(sig, t, gain):
        i = int(round(t * SR))
        if i < 0:
            sig, i = sig[-i:], 0
        sig = sig[:max(0, n - i)]
        mix[i:i + len(sig)] += gain * sig

    def tone(f, length, decay, harmonics=(1, .5, .25)):
        t = np.arange(int(length * SR)) / SR
        s = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(harmonics))
        return s * np.minimum(t / .004, 1) * np.exp(-t / decay)

    def noise(length, decay):
        t = np.arange(int(length * SR)) / SR
        return np.diff(rng.standard_normal(len(t) + 1)) * np.exp(-t / decay)

    t = np.arange(int(.4 * SR)) / SR
    kick = np.sin(2 * np.pi * (48 * t - 5 * np.exp(-t / .035))) * np.exp(-t / .13)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    root = 45 + int(rng.integers(0, 6))
    beat = 60 / int(rng.integers(118, 133))
    motif = rng.permutation([0, 3, 7, 10, 12, 15, 7, 3])
    hush = max(0, reveal - 3.2 * beat)              # music drops out before the reveal

    # Tense part, counted backwards from the hush so the grid lands on the reveal.
    k, pos = 1, hush - beat / 2
    while pos > -beat / 2:
        add(tone(hz(root + 24 + motif[-k % 8]), .5, .16), pos, .16)
        add(noise(.05, .012), pos, .035)
        if k % 2 == 0:
            add(tone(hz(root), .6, .22), pos, .22)
        k, pos = k + 1, pos - beat / 2
    # Heartbeats and a riser through the hush.
    for b in (3, 2, 1):
        add(kick, reveal - b * beat, .35)
    rl = min(reveal, 3 * beat)
    r = np.linspace(0, 1, max(1, int(rl * SR)))
    add(np.sin(2 * np.pi * np.cumsum(180 * 5 ** r) / SR) * r ** 3 * .10
        + np.diff(rng.standard_normal(len(r) + 1)) * r ** 3 * .07, reveal - rl, 1)
    # Drop.
    add(noise(1.6, .45), reveal, .16)
    prog, k, pos = [0, 0, 3, -2], 0, reveal
    while pos < dur:
        note = root - 12 + prog[(k // 4) % 4]
        if k % 2 == 0:
            add(kick, pos, .75)
        if k % 4 == 2:
            add(noise(.2, .06), pos, .16)
        add(noise(.05, .015), pos, .06)
        if k % 4 != 1:
            add(np.tanh(2.5 * tone(hz(note), beat * .5, .3)), pos, .30)
        add(tone(hz(root + 24 + motif[k % 8]), .4, .12), pos, .11)
        k, pos = k + 1, pos + beat / 2
    fade = min(n, int(.05 * SR))
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix = np.tanh(mix * 1.2)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((mix * 30000).astype("<i2").tobytes())


# ---------------------------------------------------------------- finishing
def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"Cannot read {path}: {r.stderr.strip()}")
    info = json.loads(r.stdout)
    kinds = [s["codec_type"] for s in info["streams"]]
    if "video" not in kinds:
        sys.exit(f"{path} has no video in it.")
    return float(info["format"]["duration"]), "audio" in kinds


def wrap(text, width=20):
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > width:
            lines.append("")
        lines[-1] = (lines[-1] + " " + word).strip()
    return lines


def finish(src, dest, reveal=None, hook="", music=None, clip_volume=0.6, seed=1):
    dur, has_audio = probe(src)
    if reveal is None:
        reveal = dur * 0.68                         # where the sample video's drop lands
        print(f"No --reveal given; putting the music drop at {reveal:.1f}s")
    if not 0 < reveal < dur:
        sys.exit(f"--reveal must be between 0 and the clip length ({dur:.1f}s).")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        track = Path(music).resolve() if music else tmp / "music.wav"
        if not music:
            soundtrack(track, dur, reveal, seed)
        v = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}"
        if hook:
            font = next((f for f in FONTS if Path(f).exists()), None)
            if not font:
                sys.exit("No bold font found; add a font path to FONTS in make_short.py.")
            (tmp / "font").write_bytes(Path(font).read_bytes())
            # Text files + relative names avoid every quoting problem in ffmpeg filters.
            for i, line in enumerate(wrap(hook)):
                (tmp / f"h{i}.txt").write_text(line, encoding="utf-8")
                v += (f",drawtext=fontfile=font:textfile=h{i}.txt:expansion=none:fontsize=76"
                      f":fontcolor=white:borderw=7:bordercolor=black:x=(w-text_w)/2:y={250 + i * 92}"
                      f":enable='lt(t,2.2)'")
        a = f"[1:a]aresample={SR},apad,atrim=0:{dur}[m];"
        if has_audio and clip_volume > 0:
            a += (f"[0:a]aresample={SR},volume={clip_volume},apad,atrim=0:{dur}[c];"
                  "[m][c]amix=inputs=2:duration=first:normalize=0[x];")
        else:
            a += "[m]anull[x];"
        inputs = ["-i", str(Path(src).resolve()), "-i", str(track)]
        # One fixed gain to about -14 LUFS. ffmpeg's loudnorm would level out the hush before the drop.
        m = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *inputs, "-filter_complex",
                            a + "[x]ebur128=framelog=quiet[a]", "-map", "[a]", "-f", "null", "-"],
                           cwd=tmp, capture_output=True, text=True)
        loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", m.stderr)
        if m.returncode or not loud:
            sys.exit("ffmpeg could not process the audio:\n" + m.stderr)
        gain = min(30.0, -14 - float(loud[-1]))
        a += f"[x]volume={gain:.2f}dB,alimiter=limit=0.84:level=false,aresample={SR}[a]"
        r = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", *inputs,
             "-filter_complex", f"{v},format=yuv420p[v];{a}", "-map", "[v]", "-map", "[a]",
             "-t", f"{dur}", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
             "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart",
             str(dest.resolve())], cwd=tmp, capture_output=True, text=True)
        if r.returncode:
            sys.exit("ffmpeg failed:\n" + r.stderr)
    print(f"Finished: {dest}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sp = sub.add_parser("prompt"); sp.add_argument("concept")
    m = sub.add_parser("make"); m.add_argument("concept")
    m.add_argument("--draft", action="store_true", help="360p, cheapest, to test an idea")
    m.add_argument("--resolution", choices=PRICE, default="1080p")
    m.add_argument("--ref", help="image of your recurring character, to keep the same face")
    m.add_argument("--yes", action="store_true", help="do not ask before spending")
    f = sub.add_parser("finish"); f.add_argument("clip"); f.add_argument("-o", "--output")
    for s in (m, f):
        s.add_argument("--reveal", type=float, help="second at which the magic happens (music drop)")
        s.add_argument("--hook", default="", help="text on screen for the first 2 seconds")
        s.add_argument("--music", help="your own licensed track instead of the generated one")
        s.add_argument("--clip-volume", type=float, default=0.6, help="volume of the clip's own sound")
        s.add_argument("--seed", type=int, default=int(time.time()) % 100000, help="music variation")
    a = p.parse_args()
    data = load()

    if a.cmd == "list":
        for name, c in data["concepts"].items():
            print(f"{name:15} {c['duration']:>2}s  {c['title']}")
    elif a.cmd == "prompt":
        print(build_prompt(data, get_concept(data, a.concept)))
    elif a.cmd == "finish":
        src = Path(a.clip)
        if not src.exists():
            sys.exit(f"File not found: {src}")
        dest = Path(a.output) if a.output else OUT / f"{src.stem}_short.mp4"
        if dest.resolve() == src.resolve():
            sys.exit("Output would overwrite the input clip.")
        finish(src, dest, a.reveal, a.hook, a.music, a.clip_volume, a.seed)
    else:
        c = get_concept(data, a.concept)
        for f_ in (a.ref, a.music):
            if f_ and not Path(f_).exists():
                sys.exit(f"File not found: {f_}")
        res = "360p" if a.draft else a.resolution
        print(f"{c['title']}: {c['duration']}s at {res}, about ${c['duration'] * PRICE[res]:.2f}")
        if not a.yes and input("Generate? [y/N] ").strip().lower() != "y":
            sys.exit("Cancelled, nothing spent.")
        OUT.mkdir(exist_ok=True)
        base = OUT / f"{a.concept}_{time.strftime('%Y%m%d_%H%M%S')}"
        raw = Path(f"{base}_raw.mp4")
        generate(build_prompt(data, c, bool(a.ref)), c["duration"], res, a.ref, raw)
        finish(raw, Path(f"{base}.mp4"), c["reveal"] if a.reveal is None else a.reveal, a.hook, a.music, a.clip_volume, a.seed)
        print(f"Raw clip kept: {raw}\nIf the drop is off the reveal, re-run for free:\n"
              f"  python3 make_short.py finish \"{raw}\" --reveal <second>\n"
              "When uploading, answer Yes to the platform's AI-content question.")


if __name__ == "__main__":
    main()
