#!/usr/bin/env python3
"""Edo-period haiku generator, in English.

Generates haiku-style poetry in the spirit of Edo-period aesthetics:
- 5-7-5 on structure
- Seasonal reference (kigo)
- Cutting word (kireji) equivalent
- mono no aware - the quiet pathos of passing things

TTS:
- Uses Microsoft Edge neural TTS via the `edge_tts` package.
- Voice: en-US-JennyNeural (warm, gentle female).
- Rate: -15% slower for a gentle, deliberate cadence.
- The /audio endpoint serves the synthesized MP3; the browser player
  autoplay handles playback.

Usage:
    python3 edo_poetry.py                   # three verses to stdout
    python3 edo_poetry.py -n 5 --season winter
    python3 edo_poetry.py --tts             # read one verse aloud via edge-tts
    python3 edo_poetry.py --serve           # web server on port 9090
    python3 edo_poetry.py --verify          # assert 5-7-5, exit 0/1
"""

from __future__ import annotations

from __future__ import annotations

import argparse
import asyncio
import os
import random
import subprocess
import sys
from dataclasses import dataclass
from typing import List, Tuple

# ---------------------------------------------------------------------------
# Word banks: season -> {slot: [(line, kigo)]}
# Lines are hand-counted; --verify checks the count at build time.
# ---------------------------------------------------------------------------

_SEASONS: dict[str, dict[str, List[Tuple[str, str]]]] = {
    "spring": {
        "open": [
            ("plum petals falling", "plum petals"),
            ("east wind through the pines", "east wind"),
        ],
        "turn": [
            ("cherry blossoms scatter wide", "cherry blossoms"),
            ("warblers return to the pines", "warblers"),
        ],
        "close": [
            ("spring takes nothing back", "spring"),
            ("rivers take them all", "rivers"),
        ],
    },
    "summer": {
        "open": [
            ("cicada shells cling", "cicada shells"),
            ("glowworms rise and fade", "glowworms"),
        ],
        "turn": [
            ("summer grass bends in the heat", "summer grass"),
            ("night rain cools the temple stones", "night rain"),
        ],
        "close": [
            ("no wind moves the leaves", "the wind"),
            ("the heat will not stay", "the heat"),
        ],
    },
    "autumn": {
        "open": [
            ("first cold morning mist", "morning mist"),
            ("first maple leaf turns", "maple leaf"),
        ],
        "turn": [
            ("the harvest moon climbs the ridge", "harvest moon"),
            ("cicadas fall silent now", "cicadas"),
        ],
        "close": [
            ("nothing here to keep", "nothing"),
            ("the geese go south now", "geese"),
        ],
    },
    "winter": {
        "open": [
            ("snow on the bare branch", "snow"),
            ("a crow on white snow", "white snow"),
        ],
        "turn": [
            ("the well rope frozen to stone", "frozen well rope"),
            ("my breath clouds the dim lamplight", "lamplight"),
        ],
        "close": [
            ("the hearth still glowing", "the hearth"),
            ("spring waits in the seed", "the seed"),
        ],
    },
}

_KIREJI = ["-", "..."]
_NOTES = [
    "what blooms must also scatter",
    "all meetings end in parting",
    "the bowl is beautiful because it will break",
    "frost writes, then erases itself",
    "the blade rusts in the using; so it was made",
]

_GEISHA_INTRO = [
    "A verse for you, if you please.",
    "Listen, just for a moment.",
    "This one is small, but true.",
    "A breath of wind, put into words.",
]
_GEISHA_OUTRO = [
    "Thank you for listening.",
    "I hope it found you well.",
    "Until next we meet.",
]

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Verse:
    lines: tuple[str, str, str]
    season: str
    kigo: str
    kireji: str
    note: str

    def __str__(self) -> str:
        lines = [
            self.lines[0],
            f"{self.lines[1]} {self.kireji}",
            self.lines[2],
        ]
        return "\n".join(lines) + f"\n  ({self.season} | kigo: {self.kigo} | {self.note})"

    def tts_text(self) -> str:
        """Geisha-style spoken rendering: intro -> verse text -> outro."""
        intro = random.choice(_GEISHA_INTRO)
        outro = random.choice(_GEISHA_OUTRO)
        verse_text = "; ".join(self.lines)
        return f"{intro} {verse_text}. {outro}"

# ---------------------------------------------------------------------------
# Poem generation
# ---------------------------------------------------------------------------

def generate(season: str | None = None, rng: random.Random | None = None) -> Verse:
    rng = rng or random
    season = season or rng.choice(list(_SEASONS))
    pools = _SEASONS[season]
    open_line, _ = rng.choice(pools["open"])
    turn_line, kigo = rng.choice(pools["turn"])
    close_line, _ = rng.choice(pools["close"])
    return Verse(
        lines=(open_line, turn_line, close_line),
        season=season,
        kigo=kigo,
        kireji=random.choice(_KIREJI),
        note=random.choice(_NOTES),
    )

def generate_multiple(count: int, season: str | None = None, rng: random.Random | None = None) -> List[Verse]:
    rng = rng or random
    season = season or rng.choice(list(_SEASONS))
    return [generate(season, rng) for _ in range(count)]

# ---------------------------------------------------------------------------
# Syllable verification (build-time gate)
# ---------------------------------------------------------------------------

def _syllables(word: str) -> int:
    word = word.lower().strip(".,;:!?'\"-")
    if not word:
        return 0
    count, prev_vowel = 0, False
    for ch in word:
        vowel = ch in "aeiouy"
        if vowel and not prev_vowel:
            count += 1
        prev_vowel = vowel
    if word.endswith("e") and count > 1 and not word.endswith(("le", "ee", "ye")):
        count -= 1
    if word.endswith("es") and len(word) > 2 and word[-3] not in "aeiousxzcg":
        count -= 1
    return max(count, 1)


def _line_syllables(line: str) -> int:
    return sum(_syllables(w) for w in line.split())

def verify() -> bool:
    ok = True
    for season, slots in _SEASONS.items():
        for slot, entries in slots.items():
            want = 5 if slot in ("open", "close") else 7
            for text, _kigo in entries:
                got = _line_syllables(text)
                if got != want:
                    ok = False
                    print(f"BAD {season}/{slot}: {text!r} -> {got} syllables, want {want}", file=sys.stderr)
    return ok

# ---------------------------------------------------------------------------
# TTS - edge-tts neural voices
# ---------------------------------------------------------------------------

try:
    import edge_tts  # type: ignore
except ImportError:  # pragma: no cover
    edge_tts = None

# geisha-style voice parameters
_GEISHA_VOICE = "en-US-JennyNeural"      # warm, gentle female
_GEISHA_RATE = "-15%"                      # slower, more deliberate
_TMP_MP3 = "/tmp/tesshin_tts.mp3"           # temporary file for MP3 output

async def _synthesize_mp3(text: str) -> None:
    communicate = edge_tts.Communicate(text, voice=_GEISHA_VOICE, rate=_GEISHA_RATE)
    await communicate.save(_TMP_MP3)

def speak(text: str) -> None:
    """Synthesize text as an MP3 and play it with ffplay when available."""
    if edge_tts is None:
        print("edge-tts not installed; install it for TTS.", file=sys.stderr)
        return
    try:
        asyncio.run(_synthesize_mp3(text))
        if subprocess.run(["which", "ffplay"], capture_output=True).returncode == 0:
            subprocess.run(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", _TMP_MP3], capture_output=True)
        else:
            print(f"TTS saved to {_TMP_MP3}", file=sys.stderr)
    except Exception as exc:  # pragma: no cover
        print(f"TTS failed: {exc}", file=sys.stderr)

def speak_verse(verse: "Verse") -> None:
    speak(verse.tts_text())

# ---------------------------------------------------------------------------
# Web server (Flask, port 9090)
# ---------------------------------------------------------------------------

try:
    from flask import Flask, render_template_string, request, send_file  # type: ignore
except ImportError:  # pragma: no cover
    Flask = None  # type: ignore

app = Flask(__name__)
app.config["LAST_MP3"] = ""

HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>tesshin - Edo Poetry</title>
<style>
  body { font-family: serif; background: #faf6f0; color: #333; padding: 2rem; max-width: 600px; margin: auto; }
  h1 { font-style: italic; color: #6b4f3d; }
  .verse { background: #fff; border-left: 4px solid #6b4f3d; padding: 1rem; margin: 1rem 0; white-space: pre-wrap; font-family: monospace; }
  .meta { color: #888; font-size: 0.9em; margin-top: 0.5rem; }
  button, select { padding: 0.5rem 1rem; font-size: 1rem; margin: 0.25rem; }
  .tts-btn { background: #6b4f3d; color: #fff; border: none; cursor: pointer; }
  .tts-btn:hover { background: #5a4030; }
</style>
</head>
<body>
<h1>tesshin</h1>
<p>Edo-period haiku, spoken in a gentle, neural voice.</p>
<form method="post" action="/">
  <label>Season:
    <select name="season">
      <option value="any" {% if season == 'any' %}selected{% endif %}>Any</option>
      <option value="spring" {% if season == 'spring' %}selected{% endif %}>Spring</option>
      <option value="summer" {% if season == 'summer' %}selected{% endif %}>Summer</option>
      <option value="autumn" {% if season == 'autumn' %}selected{% endif %}>Autumn</option>
      <option value="winter" {% if season == 'winter' %}selected{% endif %}>Winter</option>
    </select>
  </label>
  <label>Count:
    <select name="count">
      <option value="1" {% if count == 1 %}selected{% endif %}>1</option>
      <option value="3" {% if count == 3 %}selected{% endif %}>3</option>
      <option value="5" {% if count == 5 %}selected{% endif %}>5</option>
    </select>
  </label>
  <button type="submit">Generate</button>
  <button type="submit" name="tts" value="1" class="tts-btn">Read Aloud</button>
</form>
{% for v in verses %}
<div class="verse">{{ v }}</div>
<div class="meta">{{ v.season }} | kigo: {{ v.kigo }}</div>
{% endfor %}
{% if audio_url %}
<audio controls autoplay src="{{ audio_url }}"></audio>
{% endif %}
</body>
</html>
"""

@app.get("/")
def index():
    return render_template_string(
        HTML,
        verses=[],
        season="any",
        count=3,
        audio_url=None,
    )

@app.post("/")
def generate_view():
    season = request.form.get("season", "any")
    count = int(request.form.get("count", 3))
    do_tts = request.form.get("tts") == "1"
    season = None if season == "any" else season
    verses = generate_multiple(count, season)
    audio_url = None
    if do_tts and verses:
        full = ". ".join(v.tts_text() for v in verses)
        asyncio.run(_synthesize_mp3(full))
        app.config["LAST_MP3"] = _TMP_MP3
        audio_url = "/audio"
    return render_template_string(
        HTML,
        verses=verses,
        season=season or "any",
        count=count,
        audio_url=audio_url,
    )

@app.get("/audio")
def audio():
    path = app.config.get("LAST_MP3")
    if path and os.path.exists(path):
        return send_file(path, mimetype="audio/mpeg")
    return "no audio", 404

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Edo-style haiku.")
    parser.add_argument("-n", "--count", type=int, default=3,
                        help="number of verses (default: 3)")
    parser.add_argument("--season", choices=[*_SEASONS, "any"], default="any",
                        help="fix the season (default: any)")
    parser.add_argument("--seed", type=int, help="seed for reproducible output")
    parser.add_argument("--tts", action="store_true",
                        help="read verses aloud via edge-tts")
    parser.add_argument("--serve", action="store_true",
                        help="run web server on port 9090")
    parser.add_argument("--verify", action="store_true",
                        help="check all lines are 5-7-5 and exit")
    args = parser.parse_args(argv)

    if args.verify:
        return 0 if verify() else 1

    if args.serve:
        app.run(host="0.0.0.0", port=9090, debug=False)
        return 0

    rng = random.Random(args.seed)
    season = None if args.season == "any" else args.season
    verses = generate_multiple(args.count, season, rng)
    for v in verses:
        print(v)
        if args.tts:
            speak_verse(v)
    return 0

if __name__ == "__main__":
    sys.exit(main())