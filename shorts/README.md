# Shorts / Reels generator

Makes 9:16 POV magic-trick videos: one unbroken take, tension music, silence, then a drop on the
impossible moment and a reaction.

## Setup (once)

Install Python 3.10+ and [ffmpeg](https://ffmpeg.org/download.html), then:

```bash
pip install -r requirements.txt
```

For AI generation, create a key in [Google AI Studio](https://aistudio.google.com/) with billing on,
and set it as the `GEMINI_API_KEY` environment variable. Never put the key in a file here.

## Use

```bash
python3 make_short.py list
```

```bash
python3 make_short.py make coin_glass --draft
```

```bash
python3 make_short.py make coin_glass --hook "Watch the coin"
```

```bash
python3 make_short.py finish my_phone_clip.mp4 --reveal 6.2
```

- `make` prints the cost and asks before spending. A 10 s clip is roughly $0.23 in draft and $1.04
  in 1080p (Dec 2026; check Google's pricing page).
- `finish` is free and offline. Use it on phone footage, or on clips from another AI app made with
  the text from `prompt`.
- `--reveal` is the second when the magic happens. AI timing drifts, so check it and re-run `finish`.
- `--ref character.jpg` keeps the same person across videos. Use a fictional character, or someone
  who has agreed to it.
- `--music track.mp3` uses your own licensed track. The built-in music is synthesised by the script.

## Add a trick

Copy a block in `concepts.json` and edit it. `beats` are `[start second, end second, action]`;
`reveal` is when the drop lands. Set `"spectator": false` for hands-only videos. Keep one impossible
moment per video.
