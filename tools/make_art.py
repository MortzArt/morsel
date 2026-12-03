#!/usr/bin/env python3
"""
Generates every animation and picture of the Morsel app, and the lesson data its code is written from. Nothing is
read from disk and nothing is random: each pixel is computed here, so two runs give identical files.

    src/animations/morsel.anim   the mascot, the dash that forms under the word, the letter fuse, the celebrations
    src/animations/morsel_p0.anim, morsel_p2.anim, morsel_p3.anim, morsel_p4.anim
                                 the same mascot in the colors of the other paces (speed steps), with only the
                                 sections a word needs: ready, the holds and the gap of its speed, yum, bad, sing, cheer
    src/images/back_chart_<n>.png  the Morse chart of level n for the back display, 136x66, gray + alpha (n = 1..10)
    src/images/back_title.png, back_cheer.png
                                 the mascot for the back display, 54x48, gray + alpha
    src/images/icon_source.png   16x16 RGBA, the mascot the app icons are made from
    tools/lessons.json           the Morse table, the levels and their words, the timings, the layout numbers and
                                 the sections of the animation: the same data DESIGN.md prints, for the code to copy
    tools/sheets/*.png           every section enlarged and mock-ups of every screen (not committed)

The animation is 72x16 at 25 fps for the front display. Run it with the workspace's Python (3.14 + Pillow), from
the app folder:

    ../../.tools/venv/bin/python tools/make_art.py            everything
    ../../.tools/venv/bin/python tools/make_art.py --spec     the same, and the tables of DESIGN.md on stdout

The .anim file is packed with the firmware's own encoder (scripts/seq2anim.py). FIRMWARE points at a copy of
busybar-firmware; without it the copy in <workspace>/.tools is used.

The mascot is Morsel, a round blue chomper seen from the side: one white eye, a mouth that opens to the right, an
aerial with a lamp on its head and two orange feet. Morsel eats Morse: the dots and dashes the person keys are laid
out right in front of its mouth, and a letter that is right is swallowed.
Morsel stays in x 0..17 in every frame. What a section draws to the right of that is listed with the section:
  idle      loop      the title screen: the lamp flashes M (dash dash), a blink
  ready     loop      waiting for the key: still, but for a blink
  hold_<speed><slot>  one-shot, 50 frames (2 s), 3 speeds x 6 slots
                      Start is down: the lamp is lit, the mouth opens, and the mark being keyed forms on rows 10..12
                      at x 20 + 6 * slot: an amber dot at once, a violet tail that grows, and a flash to a full amber
                      dash on the frame the hold becomes a dash (frame 10, 7 or 5: 400, 280 or 200 ms). After 1.76 s
                      the dash turns red and shrinks away: a hold of 2 s is thrown out.
  gap_<speed>         one-shot, 30, 22 or 15 frames (1200, 880 or 600 ms)
                      Start is up: a fuse on row 15, x 20..58, burns down from the right towards Morsel; when it is
                      gone the letter is taken. Its spark flickers on row 14.
  yum       one-shot  a right letter: three crumbs fly into the mouth (rows 10..11, x 18..37), two chomps, a hop
  bad       one-shot  a wrong letter: Morsel turns red, shakes and squints
  sing      loop      a code is played to the person: the lamp is lit, the mouth sings
  cheer     one-shot  a word is done: Morsel hops while a ticker tape of dots and dashes (rows 10..12, x 18..65)
                      runs into its mouth. The tape spells YUM. The word stays above it.
  levelup   one-shot  the whole display: LEVEL UP is spelled letter by letter in gold, a shine runs over it, stars
Every one-shot ends on ready's first frame, so the loop that follows starts without a jump. Morsel's body does not
move in ready, hold and gap, so the code can cut between them on any frame.
Morsel's color says how fast the key is: turquoise at pace 0 (slow), blue at 1 (normal, morsel.anim), violet at 2
(fast), pink at 3 and yellow at 4. A pace's file is made from the blue frames by swapping five colors on the figure
(body, shade, shine, feet, tongue); what is not Morsel is the same in every file, and so is the red of a wrong letter.
The animation only uses fully opaque or fully transparent pixels and a small fixed set of colors: frames are stored
as differences, and a color seen before costs one byte.
"""

import hashlib
import json
import os
import struct
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
APP = HERE.parent
FIRMWARE = Path(os.environ.get("FIRMWARE", Path(__file__).resolve().parents[3] / ".tools/busybar-firmware"))
SHEETS = HERE / "sheets"

W, H = 72, 16
FPS = 25
FRAME_MS = 1000 // FPS
CLEAR = (0, 0, 0, 0)
ART_W = 18  # Morsel has x 0..17


def rgb(hex_color):
    """An opaque color from '#RRGGBB'."""
    red, green, blue = bytes.fromhex(hex_color.lstrip("#"))
    return (red, green, blue, 255)


def hex_of(color):
    return "#%02X%02X%02X" % color[:3]


class Bitmap:
    """A small picture kept as the pixels that are lit: {(x, y): color}. Everything else is transparent."""

    def __init__(self, width=W, height=H):
        self.width, self.height = width, height
        self.lit = {}

    def plot(self, x, y, color):
        """Lights one pixel; outside the picture nothing happens."""
        if 0 <= x < self.width and 0 <= y < self.height:
            self.lit[(x, y)] = color

    def box(self, x, y, width, height, color):
        for dy in range(height):
            for dx in range(width):
                self.plot(x + dx, y + dy, color)

    def stamp(self, other, dx=0, dy=0):
        for (x, y), color in other.lit.items():
            self.plot(x + dx, y + dy, color)

    def picture(self):
        """The bitmap as an RGBA image."""
        im = Image.new("RGBA", (self.width, self.height), CLEAR)
        for at, color in self.lit.items():
            im.putpixel(at, color)
        return im

    def colors(self):
        return set(self.lit.values())

    def __eq__(self, other):
        return (self.width, self.height, self.lit) == (other.width, other.height, other.lit)


# ------------------------------------------------------------------------------------------------- the lessons

# International Morse code, the letters.
MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....", "I": "..",
    "J": ".---", "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--", "Z": "--..",
}  # fmt: skip
# The same code as the tree every Morse chart draws: the left child of a node is its code plus a dot, the right child
# plus a dash; the root is position 1 and the children of position n are 2n and 2n + 1.
MORSE_TREE = "  ETIANMSURWDKGOHVF L PJBXCYZQ  "

# The letters in the order they are taught: the short codes first. A level adds the letters after the ones before.
LEVELS = ["ETAN", "IM", "SO", "RDU", "GKW", "HLP", "BCF", "VYJ", "QXZ"]
ORDER = "".join(LEVELS)
MIX_LEVEL = len(LEVELS) + 1  # level 10: every word of every level
LEVEL_GOAL = 5  # clean words that finish a level: the five pips of the front display

# The words of a level: 2 to 5 letters, only letters known by then, and at least one of the level's new letters.
WORDS = [
    "AT AN ANT TAN TEN NET EAT TEA ATE NEAT TENT TEEN",
    "IT IN ME AM AIM MAN MEN MAT MET TIN TIE INN TIME MINT MEAT TEAM MEET NAME MAIN MINE NINE ITEM MEAN",
    "SO NO ON TO SIT SET SEA SEE SON ONE TOE TOO SOON NOSE NOTE STEM MOST MIST MOON NOON SEAT EAST SOME ATOM OMEN TOES STONE NOTES ONION TOAST",
    "RED RUN SUN DOT AND END ADD ODD OUR OUT USE DUE DAD MUD NUT RAT ART EAR ARM ROD DEAR READ ROAD RAIN TREE STAR DUST MUST DRUM TRAIN STORM ROUND SOUND UNDER DREAM RADIO MOUSE",
    "GO WE EGG DOG DIG GUM KID KIT INK OAK WIN WET WAG TWO NOW OWN KING KITE WING WIND WORM WOOD GOOD GAME GOAT SKIN TASK WAIT WEEK WORD SNOW GROW TIGER WATER GREEN DRINK GIANT SWING WAGON",
    "HI UP HAT HEN HOP HUG HOT PIG PEN PAN PIE PET LEG LIP LOG OWL HELP HOME HAND HOPE LAMP LION LAKE MILK PLAN POND PINK SHIP STOP HELLO APPLE HORSE HOTEL LEMON PANDA PEARL PLANT SLEEP SMILE WHALE",
    "BE BAT BED BEE BUG BUS CAT CAB CAR COW CUP FAN FIG FOG FUN CUB BALL BEAR BIRD BLUE BOAT BOOK CAKE COLD CRAB FISH FROG FARM FIRE FOOD CLUB LEAF BREAD BEACH CLOUD COMET FRESH FRUIT CABIN",
    "MY BY YES YOU JOY JAM JET JOB JOG VAN VET DAY KEY SKY TOY BOY FLY JUMP JOKE JUNE JULY VERY VOTE VINE LOVE FIVE GIVE WAVE YARN YOGA BABY JOLLY JUICE HAPPY VOICE YOUNG FUNNY",
    "FOX BOX SIX MIX WAX ZOO ZIP ZAP QUIZ ZERO ZONE ZOOM JAZZ NEXT TAXI EXIT QUIT COZY LAZY MAZE SIZE FIZZ QUIET QUEEN QUICK QUILT ZEBRA PIZZA EXTRA PIXEL SIXTY PRIZE",
]  # fmt: skip
WORDS = [line.split() for line in WORDS]

# How wide the firmware's `bold` font draws each capital, in px to the next letter (from busy-lib's font map: the
# glyph is one px narrower). The code places every letter of the word itself, so it needs these.
BOLD_ADVANCE = {
    "A": 7, "B": 7, "C": 7, "D": 7, "E": 6, "F": 6, "G": 7, "H": 7, "I": 5, "J": 6, "K": 7, "L": 6, "M": 10,
    "N": 8, "O": 7, "P": 7, "Q": 7, "R": 7, "S": 7, "T": 7, "U": 7, "V": 8, "W": 11, "X": 7, "Y": 7, "Z": 7,
}  # fmt: skip

# The three keying speeds. `unit` is the length of a dot the hints are played at; a hold of `dash` ms or more is a
# dash; `gap` ms of silence end the letter (about twice the standard three units: slow, Farnsworth-style spacing).
SPEEDS = {
    "slow": {"key": "s", "unit": 200, "dash": 400, "gap": 1200},
    "normal": {"key": "n", "unit": 140, "dash": 280, "gap": 880},
    "fast": {"key": "f", "unit": 100, "dash": 200, "gap": 600},
}
HOLD_MAX_MS = 2000  # a hold this long is not a mark at all

# The front display while a word is keyed.
TEXT_X = 20  # the word and the marks start here
WORD_MAX_X = 63  # the last column a word may reach
MARK_Y, MARK_H = 10, 3  # the marks of the letter: rows 10..12
DOT_W, DASH_W, MARK_GAP = 3, 9, 3  # a dot, a dash and the space between two marks, in px: 1, 3 and 1 units
SLOTS = 6  # a mark starts at TEXT_X + 6 * slot, slot = dots so far + 2 * dashes so far: 0..5 for every letter
FUSE_Y, FUSE_LEN = 15, 39  # the fuse: row 15, x 20..58
PIP_X, PIP_W, PIP_H = 68, 3, 2  # the five pips of the level, bottom to top
PIP_YS = [13, 10, 7, 4, 1]

# The back display while a word is keyed: a line of text over the chart.
CHART_W, CHART_H = 136, 66
CHART_Y = 14  # where the code puts the chart
CELL_W, CELL_H, CHART_COLUMNS = 34, 9, 4  # letter i of ORDER is in column i % 4, line i // 4
CHART_DOT, CHART_DASH = 2, 5  # the marks of the chart are three px tall and two px apart


def check_lessons():
    """The Morse table against the tree, and every word against its level."""
    assert sorted(MORSE) == [chr(code) for code in range(65, 91)]
    for position, letter in enumerate(MORSE_TREE):
        if letter != " ":
            path = bin(position)[3:]  # the binary digits after the leading 1: 0 is a dot, 1 is a dash
            assert MORSE[letter] == path.replace("0", ".").replace("1", "-"), letter
    assert sum(letter != " " for letter in MORSE_TREE) == 26
    assert sorted(ORDER) == sorted(MORSE) and len(LEVELS) == len(WORDS)
    assert all(1 <= len(code) <= 4 for code in MORSE.values())
    # Codes get no longer as the levels go on? No: but each level's letters are no shorter than level 1's.
    seen, known = set(), ""
    for level, (new, words) in enumerate(zip(LEVELS, WORDS), start=1):
        known += new
        assert len(words) >= 10, f"level {level} has only {len(words)} words"
        for word in words:
            assert 2 <= len(word) <= 5, word
            assert set(word) <= set(known), f"level {level}: {word} has a letter not taught yet"
            assert level == 1 or set(word) & set(new), f"level {level}: {word} has none of {new}"
            assert word not in seen, f"{word} twice"
            assert TEXT_X + word_width(word) - 1 <= WORD_MAX_X, f"{word} is {word_width(word)} px wide"
            seen.add(word)
    # The widest letter still leaves the last slot's dash clear of the pips, and the fuse is as long as the widest letter.
    assert max(marks_width(code) for code in MORSE.values()) == FUSE_LEN
    assert TEXT_X + 6 * (SLOTS - 1) + DASH_W - 1 < PIP_X - 1
    # The slot of a mark: the dots before it, and twice the dashes. No mark of any letter starts further right.
    assert max(slot_of(code[:i]) for code in MORSE.values() for i in range(len(code))) == SLOTS - 1
    assert all(6 * slot_of(code[:i]) == mark_offsets(code)[i][0] for code in MORSE.values() for i in range(len(code)))
    assert CHART_COLUMNS * CELL_W == CHART_W and -(-26 // CHART_COLUMNS) * CELL_H <= CHART_H
    for speed in SPEEDS.values():
        assert speed["dash"] % FRAME_MS == 0 and speed["gap"] % FRAME_MS == 0 and speed["dash"] == 2 * speed["unit"]
    return len(seen)


def slot_of(typed):
    """The slot the next mark forms in, after the marks keyed so far."""
    return typed.count(".") + 2 * typed.count("-")


def word_width(word):
    """The px from the left of the first letter to the right of the last one, in the bold font."""
    return sum(BOLD_ADVANCE[letter] for letter in word) - 1


def mark_offsets(code):
    """Where each mark of a code starts, in px from the first one, and how wide it is."""
    out, at = [], 0
    for mark in code:
        width = DOT_W if mark == "." else DASH_W
        out.append((at, width))
        at += width + MARK_GAP
    return out


def marks_width(code):
    at, width = mark_offsets(code)[-1]
    return at + width


# ----------------------------------------------------------------------------------------------------- Morsel

# Every color has one channel near full: on the LEDs a dark color is as good as off.
SKY, DEEP, PALE = rgb("#35B8FF"), rgb("#1E78FF"), rgb("#A8E8FF")  # the body, its shade, its shine
WHITE = rgb("#FFFFFF")  # the eye, a flash
PINK = rgb("#FF4D6A")  # the tongue, the cheek
ORANGE = rgb("#FF9A1E")  # the feet
GLOW = rgb("#FFE27A")  # the lamp when lit, the spark of the fuse, gold
AMBER = rgb("#FFB347")  # a keyed mark: the same color the code draws the marks in
VIOLET = rgb("#C060FF")  # the tail of a mark that is not a dash yet
GREEN = rgb("#4DFF88")  # right
RED = rgb("#FF4040")  # wrong
ROSE = rgb("#FF8A7A")  # the body when a letter was wrong
PALETTE = {SKY, DEEP, PALE, WHITE, PINK, ORANGE, GLOW, AMBER, VIOLET, GREEN, RED, ROSE}

# Morsel's colors at each pace, the speed step of the app: the faster, the hotter. Ice, water, electric, hot, gold:
# the hues go round from turquoise to yellow the long way, past violet and pink, and never through the red of a
# wrong letter or the green of a right one. Pace 1 is the blue Morsel of morsel.anim. The other paces have their own
# file, morsel_p<pace>.anim, with the same frames and these five colors swapped on Morsel only: the marks, the fuse,
# the crumbs, the tape, the sparkles, the lamp's light and the red of a wrong letter are the same at every pace.
# `key` says which holds and gap the pace plays (paces 3 and 4 are keyed faster than `f` but show its sections).
PACES = [
    {"name": "slow", "key": "s", "body": rgb("#2EE6DC"), "shade": rgb("#10B4D8"), "shine": rgb("#C4FFF6"), "feet": ORANGE, "tongue": PINK},
    {"name": "normal", "key": "n", "body": SKY, "shade": DEEP, "shine": PALE, "feet": ORANGE, "tongue": PINK},
    {"name": "fast", "key": "f", "body": rgb("#A478FF"), "shade": rgb("#6C40FF"), "shine": rgb("#E0D0FF"), "feet": ORANGE, "tongue": PINK},
    {"name": "faster", "key": "f", "body": rgb("#FF5AE0"), "shade": rgb("#C038F0"), "shine": rgb("#FFD0F8"), "feet": ORANGE, "tongue": GLOW},
    {"name": "fastest", "key": "f", "body": rgb("#FFD83A"), "shade": ORANGE, "shine": rgb("#FFF8C8"), "feet": WHITE, "tongue": PINK},
]
BLUE_PACE = 1
PACE_PARTS = ("body", "shade", "shine", "feet", "tongue")
# What a pace's file holds: what the app plays while a word is keyed. The title and LEVEL UP are in morsel.anim only.
PACE_SECTIONS = ("ready", "hold", "gap", "yum", "bad", "sing", "cheer")


def pace_palette(pace):
    """The colors a pace's file may use: Morsel's five, and everything that is not Morsel (the fuse stays blue)."""
    return {PACES[pace][part] for part in PACE_PARTS} | {SKY, WHITE, PINK, GLOW, AMBER, VIOLET, GREEN, RED, ROSE}


def dress(frame, pace):
    """A frame of the blue Morsel in the colors of a pace: only px of the figure (x 0..17) change."""
    look, blue = PACES[pace], PACES[BLUE_PACE]
    swap = {blue[part]: look[part] for part in PACE_PARTS}
    out = Bitmap(frame.width, frame.height)
    for (x, y), color in frame.lit.items():
        out.lit[(x, y)] = swap.get(color, color) if x < ART_W else color
    return out


def pace_sections(named, pace):
    """The sections of a pace's file, from the blue ones: the same names, frames and order."""
    key = PACES[pace]["key"]
    wanted = tuple(f"{kind}_{key}" if kind in ("hold", "gap") else kind for kind in PACE_SECTIONS)
    return [(name, [dress(frame, pace) for frame in part], loop, region) for name, part, loop, region in named if name.rstrip("0123456789") in wanted]

# The body: first and last column of each row.
BODY = {4: (5, 10), 5: (3, 12), 6: (2, 13), 7: (1, 14), 8: (1, 14), 9: (1, 14), 10: (1, 14), 11: (1, 14), 12: (2, 13), 13: (3, 12), 14: (5, 10)}
LAMP = ((3, 0), (4, 0), (3, 1), (4, 1))
RAYS = {1: ((1, 0), (6, 0), (2, 2)), 2: ((1, 1), (6, 1), (4, 3))}
FEET = ((4, 15), (5, 15), (9, 15), (10, 15))


def morsel(eyes="open", mouth="shut", lamp=0, dx=0, dy=0, sour=False, width=W, height=H):
    """Morsel. eyes: open, shut, happy, sour. mouth: shut, ajar, wide, wavy. lamp: 0 off, 1 or 2 lit, with its rays
    in one of two places. dx, dy move the whole figure; sour paints it red."""
    body, shade, shine = (ROSE, RED, WHITE) if sour else (SKY, DEEP, PALE)
    lit = {}
    for y, (first, last) in BODY.items():
        for x in range(first, last + 1):
            low = y >= 13 or (x == first and y >= 9) or (y == 12 and x <= first + 1)
            lit[(x, y)] = shade if low else body
    for at in ((4, 5), (5, 5), (3, 6)):
        lit[at] = shine

    def hole(*cells):
        for at in cells:
            lit.pop(at, None)

    if eyes == "open":  # a white eye that looks at the marks
        for x in (8, 9, 10):
            for y in (5, 6, 7):
                lit[(x, y)] = WHITE
        hole((10, 6), (10, 7))
    elif eyes == "shut":
        hole((8, 7), (9, 7), (10, 7))
    elif eyes == "happy":
        hole((8, 7), (9, 6), (10, 7))
    elif eyes == "sour":
        hole((8, 5), (9, 6), (10, 7), (10, 5), (8, 7))

    if mouth == "shut":
        hole(*((x, 10) for x in range(9, 15)))
    elif mouth == "ajar":
        hole(*((x, 10) for x in range(9, 15)), (13, 11), (14, 11))
        for x in range(9, 13):
            lit[(x, 11)] = PINK
    elif mouth == "wide":
        hole(*((x, 8) for x in range(11, 15)), *((x, 9) for x in range(9, 15)), *((x, 10) for x in range(8, 15)), (13, 11), (14, 11))
        for x in range(8, 13):
            lit[(x, 11)] = PINK
    elif mouth == "wavy":
        hole((9, 10), (10, 11), (11, 10), (12, 11), (13, 10), (14, 11))
    lit[(5, 10)] = lit[(6, 10)] = PINK  # the cheek

    lit[(6, 3)] = lit[(5, 2)] = shine  # the aerial
    for at in LAMP:
        lit[at] = GLOW if lamp else shade
    for at in RAYS.get(lamp, ()):
        lit[at] = AMBER
    for at in FEET:
        lit[at] = ORANGE

    canvas = Bitmap(width, height)
    for (x, y), color in lit.items():
        if 0 <= x + dx < ART_W:
            canvas.plot(x + dx, y + dy, color)
    return canvas


def calm():
    """Morsel waiting: ready's first frame, where every one-shot ends."""
    return morsel()


def twinkle(canvas, x, y, size, tones):
    """A sparkle: nothing, a dot, or a small plus with a bright middle."""
    arm, middle = tones
    if size == 1:
        canvas.plot(x, y, arm)
    elif size == 2:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            canvas.plot(x + dx, y + dy, arm)
        canvas.plot(x, y, middle)


HOP = (0, -1, -3, -4, -4, -3, -1, 0)  # one hop, eight frames

# ------------------------------------------------------------------------------------------------ the sections

IDLE_FRAMES, READY_FRAMES, SING_FRAMES = 100, 75, 24
HOLD_FRAMES = HOLD_MAX_MS // FRAME_MS
HOLD_WARN = 44  # from this frame of a hold the dash is red: it is about to be thrown out
YUM_FRAMES, BAD_FRAMES, CHEER_FRAMES, LEVELUP_FRAMES = 16, 18, 36, 60


def idle_frame(k):
    """The title: the lamp flashes M, dash dash, and the mouth says it; a blink later on."""
    k %= IDLE_FRAMES
    flash = 20 <= k < 35 or 40 <= k < 55
    eyes = "shut" if 78 <= k < 81 else "open"
    return morsel(eyes, "ajar" if flash else "shut", 1 + (k // 4) % 2 if flash else 0)


def ready_frame(k):
    k %= READY_FRAMES
    return morsel("shut" if 50 <= k < 53 else "open")


def sing_frame(k):
    k %= SING_FRAMES
    return morsel("happy", "ajar" if k % 12 < 7 else "shut", 1 + (k // 4) % 2)


def slot_x(slot):
    return TEXT_X + 6 * slot


def hold_frame(speed, slot, k):
    """Frame k of a hold at a speed, the mark forming in a slot."""
    lock = SPEEDS[speed]["dash"] // FRAME_MS  # on this frame the hold is a dash
    x = slot_x(slot)
    if k == HOLD_FRAMES - 1:
        return calm()
    if k >= HOLD_WARN:  # too long: the dash goes red and shrinks away
        canvas = morsel("shut" if k >= HOLD_WARN + 2 else "open")
        canvas.box(x, MARK_Y, max(0, min(DASH_W, (HOLD_FRAMES - 2 - k) * 3)), MARK_H, RED)
        return canvas
    lamp = 1 + (k // 3) % 2
    if k < lock:
        canvas = morsel("open", "ajar", lamp)
        width = DOT_W + (DASH_W - DOT_W) * k // lock
        canvas.box(x, MARK_Y, width, MARK_H, VIOLET)
        canvas.box(x, MARK_Y, DOT_W, MARK_H, AMBER)
    else:
        canvas = morsel("open", "wide", lamp)
        canvas.box(x, MARK_Y, DASH_W, MARK_H, WHITE if k == lock else GLOW if k == lock + 1 else AMBER)
    return canvas


def gap_frame(speed, k):
    """Frame k of the silence after a mark: the fuse is burnt down on the last frame."""
    count = SPEEDS[speed]["gap"] // FRAME_MS
    left = round(FUSE_LEN * (count - 1 - k) / (count - 1))
    canvas = calm()
    if left > 0:
        canvas.box(TEXT_X, FUSE_Y, left, 1, SKY)
        canvas.plot(TEXT_X + left - 1, FUSE_Y, GLOW)
        if k % 2 == 0:
            canvas.plot(TEXT_X + left - 1, FUSE_Y - 1, AMBER)
    return canvas


def yum_frame(k):
    """A right letter: crumbs into the mouth, two chomps, a hop with a sparkle."""
    if k >= YUM_FRAMES - 2:
        return calm()
    if k < 5:
        canvas = morsel("open", "wide")
        for i in range(3):
            x = 20 + 8 * i - k * (2 + 2 * i) - k * k // 2
            if x >= 13:
                canvas.box(x, MARK_Y, 2, 2, AMBER)
        return canvas
    if k < 9:
        return morsel("open", "shut" if k % 2 else "ajar")
    canvas = morsel("happy", "shut", dy=-1 if k < 12 else 0)
    twinkle(canvas, 15, 2, 2 if k < 12 else 1 if k < 13 else 0, (GREEN, WHITE))
    return canvas


def bad_frame(k):
    """A wrong letter: red, a shake, a squint, and calm again."""
    shake = (1, -1, 1, -1, 1, -1, 1, 0, -1, 0, 1, 0)
    if k < len(shake):
        return morsel("sour", "wavy", dx=shake[k], sour=True)
    if k < 15:
        return morsel("shut", "wavy")
    if k < 16:
        return morsel("shut", "shut")
    return calm()


TAPE_WORD = "YUM"
TAPE_COLORS = (AMBER, GREEN, GLOW, PINK, VIOLET)
TAPE_SPEED = 5  # px a frame
TAPE_END = 65  # the tape comes out from under the pips: its last column


def tape():
    """The ticker tape of a finished word: (x, width, color) of each mark, three px between marks, nine between letters."""
    marks, at = [], 0
    for letter in TAPE_WORD:
        for offset, width in mark_offsets(MORSE[letter]):
            marks.append((at + offset, width, TAPE_COLORS[len(marks) % len(TAPE_COLORS)]))
        at += marks_width(MORSE[letter]) + 3 * MARK_GAP
    return marks, at - 3 * MARK_GAP


def cheer_frame(k):
    """A word is done: Morsel hops and the tape runs into its mouth."""
    if k >= CHEER_FRAMES - 2:
        return calm()
    marks, length = tape()
    left = TAPE_END + 1 - TAPE_SPEED * (k + 1)  # where the tape's first px is
    running = left + length > ART_W
    if k < 24:
        dy = HOP[k % 8]
        canvas = morsel("happy", "wide" if dy < 0 else "ajar", dy=dy)
    else:
        canvas = morsel("happy", ("ajar" if k % 2 else "shut") if running else "shut")
    for at, width, color in marks:
        for x in range(left + at, left + at + width):
            if ART_W <= x <= TAPE_END:
                canvas.box(x, MARK_Y, 1, MARK_H, color)
    return canvas


# 5x7 letters: no font file is read. Used for LEVEL UP, for the chart of the back display and for the sheets.
FONT = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    "/": ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    "_": (".....", ".....", ".....", ".....", ".....", ".....", "#####"),
    " ": (".....",) * 7,
}


def glyph_cells(letter):
    """The lit cells (x, y) of a 5x7 letter."""
    return [(x, y) for y, row in enumerate(FONT[letter]) for x, mark in enumerate(row) if mark == "#"]


def write(canvas, text, x, y, color, advance=6):
    """Text in the 5x7 letters; returns the x after it."""
    for letter in text:
        for dx, dy in glyph_cells(letter):
            canvas.plot(x + dx, y + dy, color)
        x += advance
    return x


BANNER = "LEVEL UP"
BANNER_X, BANNER_Y = 21, 4
STARS = ((24, 1, GREEN), (40, 14, PINK), (48, 1, AMBER), (58, 14, GREEN), (66, 1, PINK), (30, 14, AMBER))


def levelup_frame(k):
    """A level is done: LEVEL UP letter by letter, a shine over it, stars, and the letters leave as they came."""
    if k >= LEVELUP_FRAMES - 2:
        return calm()
    if k < 48:
        dy = HOP[k % 8]
        canvas = morsel("happy", "wide" if dy < 0 else "ajar", lamp=1 + (k // 4) % 2, dy=dy)
    else:
        canvas = morsel("happy", "shut")
    shine = 18 + (k - 24) * 4  # the column the shine has reached on row 0; it leans to the left further down
    for i, letter in enumerate(BANNER):
        born, gone = 4 + 2 * i, 46 + i
        if not born <= k < gone:
            continue
        for dx, dy in glyph_cells(letter):
            x, y = BANNER_X + 6 * i + dx, BANNER_Y + dy
            lit = k < born + 2 or (24 <= k < 42 and 0 <= shine - x - y < 4)
            canvas.plot(x, y, WHITE if lit else GLOW)
    for i, (x, y, color) in enumerate(STARS):
        if 6 <= k < 50:
            twinkle(canvas, x, y, (0, 1, 2, 2, 1, 0)[(k + 2 * i) // 2 % 6], (color, WHITE))
    return canvas


def sections():
    """Every section of the animation: (name, frames, loop, region), region(x, y) -> may this px be lit."""

    def figure(x, y):
        return x < ART_W

    def anywhere(x, y):
        return True

    out = [
        ("idle", [idle_frame(k) for k in range(IDLE_FRAMES)], True, figure),
        ("ready", [ready_frame(k) for k in range(READY_FRAMES)], True, figure),
    ]
    for speed, numbers in SPEEDS.items():
        for slot in range(SLOTS):
            left = slot_x(slot)

            def mark(x, y, left=left):
                return x < ART_W or (left <= x < left + DASH_W and MARK_Y <= y < MARK_Y + MARK_H)

            out.append((f"hold_{numbers['key']}{slot}", [hold_frame(speed, slot, k) for k in range(HOLD_FRAMES)], False, mark))

    def fuse(x, y):
        return x < ART_W or (TEXT_X <= x < TEXT_X + FUSE_LEN and FUSE_Y - 1 <= y <= FUSE_Y)

    for speed, numbers in SPEEDS.items():
        out.append((f"gap_{numbers['key']}", [gap_frame(speed, k) for k in range(numbers["gap"] // FRAME_MS)], False, fuse))
    out += [
        ("yum", [yum_frame(k) for k in range(YUM_FRAMES)], False, lambda x, y: x < ART_W or (x < 38 and MARK_Y <= y < MARK_Y + 2)),
        ("bad", [bad_frame(k) for k in range(BAD_FRAMES)], False, figure),
        ("sing", [sing_frame(k) for k in range(SING_FRAMES)], True, figure),
        ("cheer", [cheer_frame(k) for k in range(CHEER_FRAMES)], False, lambda x, y: x < ART_W or (x <= TAPE_END and MARK_Y <= y < MARK_Y + MARK_H)),
        ("levelup", [levelup_frame(k) for k in range(LEVELUP_FRAMES)], False, anywhere),
    ]
    return out


# ------------------------------------------------------------------------------------------- the back display

GRAY_STEPS = 15  # the back display shows 16 grays
GRAY_OF = {SKY: 187, DEEP: 119, PALE: 255, WHITE: 255, PINK: 102, ORANGE: 153, GLOW: 255, AMBER: 221, GREEN: 221}
NEW_GRAY, KNOWN_GRAY = 255, 153
BACK_ZOOM = 3
BACK_W, BACK_H = ART_W * BACK_ZOOM, H * BACK_ZOOM


def gray_image(width, height):
    return Image.new("LA", (width, height), (0, 0))


def chart(level):
    """The chart of a level: every letter known by then with its code, the level's new letters brightest. In the
    mix level every letter is as bright as the others."""
    im = gray_image(CHART_W, CHART_H)
    known = "".join(LEVELS[:level])
    new = "" if level == MIX_LEVEL else LEVELS[level - 1]
    for i, letter in enumerate(known):
        x, y = (i % CHART_COLUMNS) * CELL_W, (i // CHART_COLUMNS) * CELL_H
        gray = NEW_GRAY if letter in new or level == MIX_LEVEL else KNOWN_GRAY
        for dx, dy in glyph_cells(letter):
            im.putpixel((x + 3 + dx, y + dy), (gray, 255))
        at = x + 10
        for mark in MORSE[letter]:
            width = CHART_DOT if mark == "." else CHART_DASH
            for dx in range(width):
                for dy in (2, 3, 4):
                    im.putpixel((at + dx, y + dy), (gray, 255))
            at += width + 2
        assert at - 2 <= x + CELL_W - 1, letter
    return im


def chart_cell(letter):
    """Where a letter's cell is on the back display: the code draws its marker there."""
    i = ORDER.index(letter)
    return (i % CHART_COLUMNS) * CELL_W, CHART_Y + (i // CHART_COLUMNS) * CELL_H


def back_figure(figure, extras=()):
    """Morsel for the back display: each px three px wide, in grays."""
    im = gray_image(BACK_W, BACK_H)
    for (x, y), color in figure.lit.items():
        gray = round(GRAY_OF[color] / 255 * GRAY_STEPS) * 255 // GRAY_STEPS
        for dx in range(BACK_ZOOM):
            for dy in range(BACK_ZOOM):
                im.putpixel((x * BACK_ZOOM + dx, y * BACK_ZOOM + dy), (gray, 255))
    return im


def back_title():
    return back_figure(morsel("open", "ajar", 1, width=ART_W))


def back_cheer():
    figure = morsel("happy", "wide", 2, dy=-2, width=ART_W)
    twinkle(figure, 15, 2, 2, (GREEN, WHITE))
    twinkle(figure, 16, 13, 1, (GREEN, WHITE))
    twinkle(figure, 0, 9, 1, (GREEN, WHITE))
    return back_figure(figure)


def icon():
    """Morsel with its mouth open and its lamp lit, in 16x16."""
    canvas = Bitmap(16, 16)
    canvas.stamp(morsel("open", "ajar", 1, width=ART_W))
    return canvas


# ----------------------------------------------------------------------------------------------------- output


def firmware_encoder():
    """The firmware's .anim encoder, imported from its scripts folder."""
    scripts = FIRMWARE / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        from seq2anim import BSBAnimConverter
    except ImportError as problem:
        raise SystemExit(f"Cannot import seq2anim from {scripts}: {problem}. Point FIRMWARE at a busybar-firmware checkout.")
    return BSBAnimConverter()


def encode_anim(frames, named, target):
    """Writes bitmaps and their (name, first, last) sections as one .anim file; returns its size in bytes."""
    encoder = firmware_encoder()
    meta = {"fps": FPS, "color_mode": "argb8888", "sections": [{"name": n, "start": a, "end": b} for n, a, b in named]}
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="morsel-frames-") as scratch:
        folder = Path(scratch)
        (folder / "meta.json").write_text(json.dumps(meta))
        for index, frame in enumerate(frames):
            frame.picture().save(folder / f"frame_{index}.png")
        encoder.convert_dir(folder, target)
    return target.stat().st_size


GUTTER = 4  # px between the tiles of a sheet
SHEET_GROUND = (40, 40, 60)
LABEL = (150, 156, 180)


def tile(bitmap, zoom=1, window=None, leds=False):
    """A bitmap as it looks on the unlit display, optionally cut to a window (left, top, right, bottom) and enlarged.
    With `leds` every pixel is a dot with a dark gap around it, as on the matrix."""
    lit = bitmap.picture()
    seen = Image.new("RGB", lit.size, (0, 0, 0))
    seen.paste(lit, mask=lit)
    if window:
        seen = seen.crop(window)
    if zoom == 1:
        return seen
    big = seen.resize((seen.width * zoom, seen.height * zoom), Image.NEAREST)
    if leds:
        for y in range(big.height):
            for x in range(big.width):
                if x % zoom == zoom - 1 or y % zoom == zoom - 1:
                    big.putpixel((x, y), (0, 0, 0))
    return big


def caption(board, text, x, y, color=LABEL):
    """A line of 5x7 text on a sheet."""
    for letter in text.upper():
        for dx, dy in glyph_cells(letter if letter in FONT else " "):
            if 0 <= x + dx < board.width and 0 <= y + dy < board.height:
                board.putpixel((x + dx, y + dy), color)
        x += 6


def contact_sheet(frames, target, zoom, window, columns):
    """An animation as one picture: its frames in reading order, `columns` to a line, each with its number."""
    tiles = [tile(frame, zoom, window) for frame in frames]
    step_x, step_y = tiles[0].width + GUTTER, tiles[0].height + GUTTER + 8
    board = Image.new("RGB", (columns * step_x, -(-len(tiles) // columns) * step_y), SHEET_GROUND)
    for index, picture in enumerate(tiles):
        line, column = divmod(index, columns)
        caption(board, str(index), column * step_x, line * step_y)
        board.paste(picture, (column * step_x, line * step_y + 8))
    target.parent.mkdir(parents=True, exist_ok=True)
    board.save(target)


# The colors the code draws in (DESIGN.md lists them); the mock-ups use the same.
UI = {
    "letter_done": rgb("#4DFF88"),
    "letter_now": rgb("#FFFFFF"),
    "letter_next": rgb("#7C90B8"),
    "mark": AMBER,
    "guide": rgb("#5878B0"),
    "wrong": RED,
    "pip_on": rgb("#FFD23F"),
    "pip_off": rgb("#3C4660"),
    "title": rgb("#FFFFFF"),
    "accent": AMBER,
}

# 3x5 letters that stand in for the firmware's `tiny` font on the mock-ups (the real one is 3x4).
TINY = {
    "A": ".#. #.# ### #.# #.#", "B": "##. #.# ##. #.# ##.", "C": ".## #.. #.. #.. .##", "D": "##. #.# #.# #.# ##.",
    "E": "### #.. ##. #.. ###", "F": "### #.. ##. #.. #..", "G": ".## #.. #.# #.# .##", "H": "#.# #.# ### #.# #.#",
    "I": "### .#. .#. .#. ###", "J": "..# ..# ..# #.# .#.", "K": "#.# #.# ##. #.# #.#", "L": "#.. #.. #.. #.. ###",
    "M": "#.# ### ### #.# #.#", "N": "##. #.# #.# #.# #.#", "O": ".#. #.# #.# #.# .#.", "P": "##. #.# ##. #.. #..",
    "Q": ".#. #.# #.# ### .##", "R": "##. #.# ##. #.# #.#", "S": ".## #.. .#. ..# ##.", "T": "### .#. .#. .#. .#.",
    "U": "#.# #.# #.# #.# ###", "V": "#.# #.# #.# #.# .#.", "W": "#.# #.# ### ### #.#", "X": "#.# #.# .#. #.# #.#",
    "Y": "#.# #.# .#. .#. .#.", "Z": "### ..# .#. #.. ###", "0": "### #.# #.# #.# ###", "1": ".#. ##. .#. .#. ###",
    "2": "##. ..# .#. #.. ###", "3": "##. ..# .#. ..# ##.", "4": "#.# #.# ### ..# ..#", "5": "### #.. ##. ..# ##.",
    "6": ".## #.. ### #.# ###", "7": "### ..# .#. .#. .#.", "8": "### #.# ### #.# ###", "9": "### #.# ### ..# ##.",
    "+": "... .#. ### .#. ...", "-": "... ... ### ... ...", ".": "... ... ... ... .#.", ":": "... .#. ... .#. ...",
    "/": "..# ..# .#. #.. #..", "=": "... ### ... ### ...", " ": "... ... ... ... ...", "!": ".#. .#. .#. ... .#.",
}  # fmt: skip


def tiny(canvas, text, x, y, color):
    for letter in text:
        for dy, row in enumerate(TINY[letter].split()):
            for dx, mark in enumerate(row):
                if mark == "#":
                    canvas.plot(x + dx, y + dy, color)
        x += 4
    return x


def bold(canvas, text, x, y, colors):
    """Text as the firmware's bold font spaces it: the 5x7 letters made a px fatter, each at its real advance.
    `colors` is one color or one per letter. y is the element's y: the glyphs start two rows below it."""
    for i, letter in enumerate(text):
        color = colors[i] if isinstance(colors, (list, tuple)) and not isinstance(colors[0], int) else colors
        if letter != " ":
            inset = (BOLD_ADVANCE.get(letter, 7) - 7) // 2
            for dx, dy in glyph_cells(letter):
                canvas.plot(x + inset + dx, y + 2 + dy, color)
                canvas.plot(x + inset + dx + 1, y + 2 + dy, color)
        x += BOLD_ADVANCE.get(letter, 7 if letter != " " else 5)
    return x


def play_screen(frame, word, at, typed="", guide=False, wrong=False, pips=2, done_all=False):
    """The front display with a word: letter `at` is the one being keyed, `typed` its marks so far."""
    canvas = Bitmap()
    colors = [UI["letter_done"] if done_all or i < at else UI["letter_now"] if i == at else UI["letter_next"] for i in range(len(word))]
    bold(canvas, word, TEXT_X, -2, colors)
    if not done_all:
        code = MORSE[word[at]]
        shown = typed if not guide else typed + code[len(typed) :] if code.startswith(typed) else typed
        for i, (offset, width) in enumerate(mark_offsets(shown)):
            color = UI["guide"] if i >= len(typed) else UI["wrong"] if wrong and i == len(typed) - 1 else UI["mark"]
            canvas.box(TEXT_X + offset, MARK_Y, width, MARK_H, color)
    for i, y in enumerate(PIP_YS):
        canvas.box(PIP_X, y, PIP_W, PIP_H, UI["pip_on"] if i < pips else UI["pip_off"])
    canvas.stamp(frame)  # the animation is on top
    return canvas


def text_screen(frame, big, small, pips=None, small_color=None):
    canvas = Bitmap()
    bold(canvas, big, TEXT_X, -2, UI["title"])
    tiny(canvas, small, TEXT_X, 10, small_color or UI["accent"])
    if pips is not None:
        for i, y in enumerate(PIP_YS):
            canvas.box(PIP_X, y, PIP_W, PIP_H, UI["pip_on"] if i < pips else UI["pip_off"])
    canvas.stamp(frame)
    return canvas


def mock_front(part, target):
    """Every state of the front display, as LEDs, with the worst cases: the widest word, the longest code."""
    slow = SPEEDS["slow"]["dash"] // FRAME_MS
    shots = [
        ("title: idle + MORSEL + level", text_screen(part["idle"][24], "MORSEL", "LEVEL 3", pips=2)),
        ("new word, first letter guided", play_screen(part["ready"][0], "TEA", 0, "", guide=True, pips=0)),
        ("holding: a dot so far (hold_s0 frame 4)", play_screen(part["hold_s0"][4], "TEA", 0, "", guide=True, pips=0)),
        ("holding: it is a dash (hold_s0 frame 12)", play_screen(part["hold_s0"][slow + 2], "TEA", 0, "", guide=True, pips=0)),
        ("released: the fuse burns (gap_s frame 8)", play_screen(part["gap_s"][8], "TEA", 0, "-", guide=True, pips=0)),
        ("letter right (yum frame 2)", play_screen(part["yum"][2], "TEA", 1, "", guide=True, pips=0)),
        ("no guide, second mark forming (hold_n2 frame 4)", play_screen(part["hold_n2"][4], "TEA", 2, "-", pips=0)),
        ("widest word, longest code, 4th mark (hold_s5 frame 12)", play_screen(part["hold_s5"][slow + 2], "WAGON", 0, ".--", pips=3)),
        ("longest letter keyed: J, fuse (gap_n frame 3)", play_screen(part["gap_n"][3], "JOLLY", 0, ".---", pips=3)),
        ("wrong mark (bad frame 3)", play_screen(part["bad"][3], "MOUSE", 2, ".-", guide=False, wrong=True, pips=1)),
        ("wrong mark with the guide on: R, a dash for its dot", play_screen(part["bad"][3], "RADIO", 0, "-", guide=True, wrong=True, pips=1)),
        ("retry with the guide", play_screen(part["ready"][0], "MOUSE", 2, "", guide=True, pips=1)),
        ("hint: the code is played (sing frame 2)", play_screen(part["sing"][2], "MOUSE", 2, "", guide=True, pips=1)),
        ("held too long (hold_n1 frame 45)", play_screen(part["hold_n1"][45], "QUIZ", 0, ".", pips=4)),
        ("word done (cheer frame 9)", play_screen(part["cheer"][9], "TOAST", 0, done_all=True, pips=3)),
        ("level up (levelup frame 30)", part["levelup"][30]),
        ("level card", text_screen(part["ready"][0], "LEVEL 10", "ALL 26")),
        ("level card", text_screen(part["ready"][0], "LEVEL 1", "NEW ETAN")),
    ]
    zoom, columns = 8, 2
    step_x, step_y = W * zoom + 16, H * zoom + 22
    board = Image.new("RGB", (columns * step_x, -(-len(shots) // columns) * step_y), SHEET_GROUND)
    for i, (label, canvas) in enumerate(shots):
        line, column = divmod(i, columns)
        caption(board, label, column * step_x + 2, line * step_y + 3)
        board.paste(tile(canvas, zoom, leds=True), (column * step_x, line * step_y + 14))
    board.save(target)
    small = Image.new("RGB", (W + 2, len(shots) * (H + 2)), SHEET_GROUND)
    for i, (_, canvas) in enumerate(shots):
        small.paste(tile(canvas), (1, i * (H + 2) + 1))
    small.resize((small.width * 2, small.height * 2), Image.NEAREST).save(target.with_name("mock-front-2x.png"))


def mock_back(charts, figures, target, scale=4):
    """The back display: the title, a word being keyed at level 4 and at level 10, a level done."""
    screens = []

    def screen():
        return Image.new("L", (160, 80), 0)

    def put(base, im, x, y):
        base.paste(im.getchannel("L"), (x, y), im.getchannel("A"))

    def text(base, words, x, y, gray=255, advance=6, right=False):
        if right:
            x -= len(words) * advance - 1
        for letter in words:
            for dx, dy in glyph_cells(letter):
                base.putpixel((x + dx, y + dy), gray)
            x += advance

    title = screen()
    put(title, figures["title"], 2, 16)
    for line, (words, gray) in enumerate((("MORSEL", 255), ("LEVEL 3 OF 10", 255), ("WORDS 42", 170), ("BEST STREAK 7", 170), ("TAP = DOT", 119), ("HOLD = DASH", 119))):
        text(title, words, 62, 2 + 13 * line - (0 if line < 4 else 2), gray)
    screens.append(("title", title))

    for level, letter, streak in ((4, "R", 3), (MIX_LEVEL, "Q", 12)):
        play = screen()
        text(play, f"LEVEL {level}", 0, 2)
        text(play, f"STREAK {streak}", 136, 2, 170, right=True)
        put(play, charts[level], 0, CHART_Y)
        x, y = chart_cell(letter)
        for dy in range(7):
            play.putpixel((x, y + dy), 255)
            play.putpixel((x + 1, y + dy), 255)
        screens.append((f"keying at level {level}, marker at {letter}", play))

    up = screen()
    put(up, figures["cheer"], 2, 16)
    for line, (words, gray) in enumerate((("LEVEL 4", 255), ("NEW LETTERS", 170), ("R  D  U", 255))):
        text(up, words, 62, 14 + 14 * line, gray)
    screens.append(("level done", up))

    step = 160 * scale + 12
    board = Image.new("RGB", (2 * step, 2 * (80 * scale + 24)), SHEET_GROUND)
    for i, (label, im) in enumerate(screens):
        line, column = divmod(i, 2)
        caption(board, label, column * step + 2, line * (80 * scale + 24) + 3)
        big = im.resize((160 * scale, 80 * scale), Image.NEAREST).convert("RGB")
        for y in range(big.height):  # the firmware's status icons cover the right of the display
            for x in range(137 * scale, big.width):
                if (x + y) % 4 == 0:
                    big.putpixel((x, y), (70, 40, 40))
        board.paste(big, (column * step, line * (80 * scale + 24) + 14))
    board.save(target)


def paces_sheet(dressed, target):
    """Morsel at every pace: a line each, eight moments of the figure as LEDs, and two whole displays."""
    zoom, small = 7, 3
    step = 20 * zoom + GUTTER
    line_h = H * zoom + 22
    board = Image.new("RGB", (8 * step + W * small + 8, len(PACES) * line_h), SHEET_GROUND)
    strip = Image.new("RGB", (8 * 20 + 2 * (W + 2), len(PACES) * (H + 2)), SHEET_GROUND)
    for pace, look in enumerate(PACES):
        part, key = dressed[pace], look["key"]
        lock = SPEEDS[look["name"] if look["name"] in SPEEDS else "fast"]["dash"] // FRAME_MS
        hold = part[f"hold_{key}0"]
        shown = [part["ready"][0], hold[1], hold[lock + 2], part[f"gap_{key}"][4], part["yum"][10], part["bad"][3], part["sing"][2], part["cheer"][3]]
        colors = " ".join(hex_of(look[name]) for name in PACE_PARTS)
        y = pace * line_h
        caption(board, f"pace {pace} {look['name']}: body shade shine feet tongue {colors}", 2, y + 3)
        for i, frame in enumerate(shown):
            board.paste(tile(frame, zoom, (0, 0, 20, H), leds=True), (i * step, y + 14))
            strip.paste(tile(frame, 1, (0, 0, 20, H)), (i * 20, pace * (H + 2) + 1))
        screens = [play_screen(hold[lock + 2], "TOAST", 0, "", guide=True, pips=2), play_screen(part["cheer"][9], "TOAST", 0, done_all=True, pips=3)]
        for i, screen in enumerate(screens):
            board.paste(tile(screen, small), (8 * step + 4, y + 14 + i * (H * small + 6)))
            strip.paste(tile(screen), (8 * 20 + i * (W + 2) + 1, pace * (H + 2) + 1))
    board.save(target)
    strip.resize((strip.width * 2, strip.height * 2), Image.NEAREST).save(target.with_name("paces-2x.png"))


def write_anim(named, stem="morsel", palette=PALETTE, pace=BLUE_PACE):
    """Checks the frames of an animation and packs them into src/animations/<stem>.anim."""
    first = named[0][1][0]
    ready = dict((name, part) for name, part, _, _ in named)["ready"][0]
    assert ready == dress(calm(), pace) and first.width == W and first.height == H
    for name, part, loop, region in named:
        for i, frame in enumerate(part):
            assert frame.colors() <= palette, f"{stem} {name} frame {i}: a color outside the palette: {[hex_of(c) for c in frame.colors() - palette]}"
            assert all(region(x, y) for x, y in frame.lit), f"{name} frame {i} draws outside its region"
        if loop:
            # Loops close: going from the last frame to the first changes no more than any other step does.
            steps = [len(set(a.lit.items()) ^ set(b.lit.items())) for a, b in zip(part, part[1:] + part[:1])]
            assert steps[-1] <= max(steps[:-1]), f"{name} does not close"
        else:
            assert part[-1] == ready, f"{name} must end on ready's first frame"

    frames, index = [], []
    for name, part, _, _ in named:
        index.append((name, len(frames), len(frames) + len(part) - 1))
        frames += part
    anim = APP / f"src/animations/{stem}.anim"
    size = encode_anim(frames, index, anim)

    # Read the file back: its header and its sections.
    data = anim.read_bytes()
    head = "<8s BBBB HHBB II II"
    sig, _flags, width, height, mode, _mm, _mp, fps, _pad, _sections_len, _frames_len, section_count, frame_count = struct.unpack_from(head, data)
    assert (sig, width, height, mode, fps, frame_count) == (b"bicycle1", W, H, 2, FPS, len(frames))
    found, at = [], struct.calcsize(head)
    for _ in range(section_count):
        start, end, _offs = struct.unpack_from("<III", data, at)
        stop = data.index(b"\0", at + 12)
        found.append((data[at + 12 : stop].decode(), start, end))
        at = stop + 1
    assert found == [("default", 0, len(frames) - 1)] + index, found

    colors = set().union(*(frame.colors() for frame in frames))
    print(f"src/animations/{stem}.anim: {W}x{H}, {FPS} fps, {len(frames)} frames, {len(index)} sections, {len(colors)} colors, {size} bytes")
    print("  colors: " + " ".join(sorted(hex_of(color) for color in colors)))
    return anim, index


def section_rows(named, index):
    """A line per section for the console, DESIGN.md and lessons.json. The holds and the gaps are one line each."""
    rows = []
    for (name, part, loop, _), (_, first, last) in zip(named, index):
        rows.append({"name": name, "first": first, "last": last, "frames": len(part), "ms": len(part) * FRAME_MS, "loop": loop})
    return rows


def spec_tables(rows, total):
    """The tables DESIGN.md prints, as Markdown."""
    out = ["### Morse table", "", "| Letter | Code | Letter | Code | Letter | Code | Letter | Code |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    letters = sorted(MORSE)
    for i in range(0, 28, 4):
        cells = []
        for letter in letters[i : i + 4]:
            cells += [letter, f"`{MORSE[letter]}`"]
        out.append("| " + " | ".join(cells + [""] * (8 - len(cells))) + " |")
    out += ["", "### Levels and words", "", f"{total} words.", "", "| Level | New letters | Codes | Words |", "| --- | --- | --- | --- |"]
    for level, (new, words) in enumerate(zip(LEVELS, WORDS), start=1):
        codes = ", ".join(f"{letter} `{MORSE[letter]}`" for letter in new)
        out.append(f"| {level} | {' '.join(new)} | {codes} | {' '.join(words)} ({len(words)}) |")
    out.append(f"| {MIX_LEVEL} | none | | every word above |")
    out += ["", "### Sections of `morsel.anim`", "", "| Section | Frames (first..last) | Count | Length | Kind |", "| --- | --- | --- | --- | --- |"]
    for row in rows:
        kind = "loop" if row["loop"] else "one-shot"
        out.append(f"| `{row['name']}` | {row['first']}..{row['last']} | {row['frames']} | {row['ms']} ms | {kind} |")
    out += ["", "### Bold advances", "", "`" + " ".join(f"{letter}{BOLD_ADVANCE[letter]}" for letter in sorted(BOLD_ADVANCE)) + "`"]
    return "\n".join(out)


def main():
    SHEETS.mkdir(parents=True, exist_ok=True)
    total = check_lessons()
    print(f"lessons: {len(LEVELS)} levels and a mix, {total} words, 26 codes checked against the Morse tree")
    written = []

    named = sections()
    part = {name: frames for name, frames, _, _ in named}
    still = set(calm().lit)
    for speed, numbers in SPEEDS.items():
        key, lock = numbers["key"], numbers["dash"] // FRAME_MS
        for slot in range(SLOTS):
            frames = part[f"hold_{key}{slot}"]
            x = slot_x(slot)
            # A dot at once; a full amber dash from two frames after the hold became one; nothing dash-wide before.
            assert all(frames[0].lit.get((x + dx, MARK_Y)) == AMBER for dx in range(DOT_W))
            assert all(frames[k].lit.get((x + DASH_W - 1, MARK_Y)) is None for k in range(lock)), "a dash too early"
            assert all(frames[lock].lit.get((x + dx, MARK_Y)) == WHITE for dx in range(DASH_W))
            assert all(frames[k].lit.get((x + DASH_W - 1, MARK_Y + MARK_H - 1)) == AMBER for k in range(lock + 2, HOLD_WARN))
            # The figure is the same whatever the slot.
            assert all({at: c for at, c in a.lit.items() if at[0] < ART_W} == {at: c for at, c in b.lit.items() if at[0] < ART_W} for a, b in zip(frames, part[f"hold_{key}0"]))
        gap = part[f"gap_{key}"]
        assert len(gap) * FRAME_MS == numbers["gap"]
        assert sum((x, FUSE_Y) in gap[0].lit for x in range(ART_W, W)) == FUSE_LEN
        assert all({at for at in frame.lit if at[0] < ART_W} == still for frame in gap), "Morsel moves in a gap"
    # Morsel's outline is the same in ready as in the calm frame, but for the eye: a cut to or from it shows nothing.
    assert all(len(set(frame.lit) ^ still) <= 6 for frame in part["ready"])

    anim, index = write_anim(named)
    written.append(anim)
    rows = section_rows(named, index)
    for row in rows:
        if not row["name"].startswith(("hold_", "gap_")) or row["name"] in ("hold_s0", "gap_s"):
            print(f"  {row['name']:<8} frames {row['first']:>4}..{row['last']:<4} {row['frames']:>3} frames  {row['ms']:>4} ms  {'loop' if row['loop'] else 'one-shot'}")
    print(f"  hold_<s|n|f><0..{SLOTS - 1}>: {len(SPEEDS) * SLOTS} sections of {HOLD_FRAMES} frames; gap_<s|n|f>: {', '.join(str(n['gap'] // FRAME_MS) for n in SPEEDS.values())} frames")

    # The other paces: the same frames in other colors, and only the sections a word needs.
    blue, dressed, pace_rows = PACES[BLUE_PACE], {BLUE_PACE: part}, {}
    assert all(dress(frame, BLUE_PACE) == frame for frames in part.values() for frame in frames)
    for pace, look in enumerate(PACES):
        if pace == BLUE_PACE:
            continue
        mine = {look[name] for name in PACE_PARTS}
        # A pace's colors are its own: not the blue ones, not those of right and wrong, not another pace's body.
        assert not {look["body"], look["shade"], look["shine"]} & {SKY, DEEP, PALE, GREEN, RED, ROSE, AMBER, VIOLET}
        assert all(look["body"] != other["body"] for other in PACES if other is not look)
        assert all(max(color[:3]) >= 0xD8 for color in mine), "a color too dark for the LEDs"
        chosen = pace_sections(named, pace)
        key = look["key"]
        names = [name for name, _, _, _ in chosen]
        assert {name.rstrip("0123456789").removesuffix(f"_{key}") for name in names} == set(PACE_SECTIONS) and len(names) == len(PACE_SECTIONS) - 1 + SLOTS
        assert all(f"hold_{key}{slot}" in names for slot in range(SLOTS)) and f"gap_{key}" in names
        for name, frames, _, _ in chosen:
            for frame, was in zip(frames, part[name], strict=True):
                # Nothing moved, nothing right of Morsel changed, and no blue is left on Morsel.
                assert set(frame.lit) == set(was.lit)
                assert all(frame.lit[at] == was.lit[at] for at in was.lit if at[0] >= ART_W)
                assert not any(color in (SKY, DEEP, PALE) for at, color in frame.lit.items() if at[0] < ART_W)
                # On Morsel each of the five blue colors became the pace's, and every other px is as it was.
                swapped = {blue[name]: look[name] for name in PACE_PARTS}
                assert all(frame.lit[at] == swapped.get(color, color) for at, color in was.lit.items() if at[0] < ART_W)
        anim, index = write_anim(chosen, f"morsel_p{pace}", pace_palette(pace), pace)
        written.append(anim)
        pace_rows[pace] = section_rows(chosen, index)
        dressed[pace] = {name: frames for name, frames, _, _ in chosen}
    print("  paces: " + "; ".join(f"{pace} {look['name']} body {hex_of(look['body'])} shade {hex_of(look['shade'])} shine {hex_of(look['shine'])} feet {hex_of(look['feet'])} tongue {hex_of(look['tongue'])}" for pace, look in enumerate(PACES)))

    wide, narrow = (0, 0, W, H), (0, 0, 20, H)
    for name, frames, _, _ in named:
        if name.startswith("hold_") and name not in ("hold_s0", "hold_n3", "hold_f5"):
            continue
        full = name.startswith(("hold_", "gap_")) or name in ("yum", "cheer", "levelup")
        contact_sheet(frames, SHEETS / f"anim-{name}.png", 3 if full else 6, wide if full else narrow, 5 if full else 12)

    images = APP / "src/images"
    images.mkdir(parents=True, exist_ok=True)
    charts = {level: chart(level) for level in range(1, MIX_LEVEL + 1)}
    figures = {"title": back_title(), "cheer": back_cheer()}
    pictures = {f"back_chart_{level}.png": im for level, im in charts.items()}
    pictures |= {f"back_{name}.png": im for name, im in figures.items()}
    for name, im in pictures.items():
        assert im.mode == "LA" and im.size in ((CHART_W, CHART_H), (BACK_W, BACK_H))
        data = im.tobytes()
        assert all(data[i] % 17 == 0 and data[i + 1] in (0, 255) for i in range(0, len(data), 2)), f"{name}: not one of the 16 grays"
        im.save(images / name, optimize=True)
    picture = icon()
    assert picture.colors() <= PALETTE
    picture.picture().save(images / "icon_source.png", optimize=True)
    for name in [*pictures, "icon_source.png"]:
        with Image.open(images / name) as im:
            print(f"src/images/{name}: {im.size[0]}x{im.size[1]} {im.mode}, {(images / name).stat().st_size} bytes")
        written.append(images / name)

    lessons = {
        "morse": {letter: MORSE[letter] for letter in sorted(MORSE)},
        "order": ORDER,
        "level_goal": LEVEL_GOAL,
        "levels": [{"level": level, "new": new, "words": words} for level, (new, words) in enumerate(zip(LEVELS, WORDS), start=1)],
        "mix_level": MIX_LEVEL,
        "bold_advance": BOLD_ADVANCE,
        "speeds": SPEEDS,
        "hold_max_ms": HOLD_MAX_MS,
        "front": {"text_x": TEXT_X, "mark_y": MARK_Y, "mark_h": MARK_H, "dot_w": DOT_W, "dash_w": DASH_W, "mark_gap": MARK_GAP, "slots": SLOTS, "pip_x": PIP_X, "pip_w": PIP_W, "pip_h": PIP_H, "pip_ys": PIP_YS},
        "back": {"chart_y": CHART_Y, "cell_w": CELL_W, "cell_h": CELL_H, "columns": CHART_COLUMNS},
        "sections": rows,
        "paces": [
            {"pace": pace, "name": look["name"], "key": look["key"], "file": "animations/morsel.anim" if pace == BLUE_PACE else f"animations/morsel_p{pace}.anim"}
            | {name: hex_of(look[name]) + "FF" for name in PACE_PARTS}
            | {"sections": rows if pace == BLUE_PACE else pace_rows[pace]}
            for pace, look in enumerate(PACES)
        ],
    }
    target = HERE / "lessons.json"
    target.write_text(json.dumps(lessons, indent=1) + "\n")
    print(f"tools/lessons.json: {target.stat().st_size} bytes")
    written.append(target)

    mock_front(part, SHEETS / "mock-front.png")
    mock_back(charts, figures, SHEETS / "mock-back.png")
    paces_sheet(dressed, SHEETS / "paces.png")
    tile(picture, 16, leds=True).save(SHEETS / "icon.png")

    digest = hashlib.sha256()
    for path in written:
        digest.update(path.read_bytes())
    print(f"sheets in tools/sheets/; sha256 of the art {digest.hexdigest()[:16]}")
    if "--spec" in sys.argv:
        print()
        print(spec_tables(rows, total))


if __name__ == "__main__":
    main()
