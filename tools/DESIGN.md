# Morsel: interaction, screens and art

Morsel teaches Morse code one small bite at a time. The bar shows a short word; the person keys it with the
**Start** button, a tap for a dot and a hold for a dash. Morsel, a round blue chomper, sits at the left of the
display, and the marks are laid out in front of its mouth. A letter that is right gets eaten.

Everything in this file that is a number, a name or a table comes from `tools/make_art.py`, which checks it
(`../../.tools/venv/bin/python tools/make_art.py --spec` prints the tables at the end again). The same data is in
`tools/lessons.json` for the code to copy or import. `tools/sheets/mock-front.png` and `mock-back.png` show every
screen described here.

## 1. What the design is built around

> **Changed after testing on a real BUSY Bar (firmware 1.5.1).** There every app call (a draw, a sound's play or
> stop) takes 100-330 ms and blocks the app's JS meanwhile, so Start's events wait: a 100 ms tap reached the app
> as a 190-240 ms press, and the growing mark of the `hold_*` sections ran on past a quick tap, so it looked like a
> dash. So the app now:
>
> - judges a mark by the firmware's own events: a `long` (about 300 ms into a press, timed by the firmware) makes
>   it a dash, a release without one a dot. The dash point is therefore about 300 ms at every speed; the speeds
>   still set the letter gap and the hint unit (the `dash` column of section 3 is no longer used);
> - shows nothing that grows: on press the `ready` section plays and the code draws an amber dot in the mark's
>   slot, which it turns into a white dash when `long` comes. The `hold_*` sections are no longer played;
> - counts the sidetone's shortest length from when it was asked for.
>
> The rest of this file is the original design.

- A tap lasts about 100 ms and a JS redraw about 285 ms, so nothing that happens *during* a press can be drawn by
  JS. All motion while keying is in `morsel.anim`: the code only says which section plays.
- **The JS clock is the judge.** A mark is a dot or a dash by `release - press` in `Date.now()` and nothing else.
  The sidetone is the real-time cue, the forming mark on the display is a guide that runs one redraw behind.
- One state change is one `DisplayDraw` (plus the clear of the old animation id). The code always draws the
  *latest* state and never queues more than one frame, so a quick tap may never show its hold frame: the mark it
  made shows instead.
- Only Start's `press` and `release` are used. Its `short`, `long` and `repeat` are ignored.

## 2. Controls

| Input | Title | While a word is up | Level card |
| --- | --- | --- | --- |
| **Start** press / release | release: begin | the key: tap = dot, hold = dash | release: begin |
| **OK** short | begin | hint: show the code of the current letter and play it | begin |
| **OK** long | nothing | skip this word (the streak goes back to 0) | nothing |
| **Wheel** | choose the level, 1 to the highest one reached | nothing | nothing |
| **Back** short | quit | quit | quit |
| **Back** held | the firmware closes the app (it never sees a `long`); the app opens on the title again | | |

On the title and the level card, Start begins on `release`, and only if its `press` came in that same state, so
the press that begins is never taken as a mark. In general a `release` is handled only by the state that handled
its `press`: a `press` in `BAD`, `CHEER` or `LEVELUP` is ignored, and so is the `release` that follows it, even
if the state has changed by then.

## 3. Timing

Three speeds, chosen in the settings. Nothing adapts silently: the dash point is baked into the animation, and a
learner needs a target that stays put. All times are multiples of a 40 ms frame.

| Speed | Key | Unit (dot of a hint) | Dash if held at least | Letter ends after silence of | Hold frame the dash locks on |
| --- | --- | --- | --- | --- | --- |
| Slow | `s` | 200 ms | 400 ms | 1200 ms | 10 |
| Normal (default) | `n` | 140 ms | 280 ms | 880 ms | 7 |
| Fast | `f` | 100 ms | 200 ms | 600 ms | 5 |

- **Dot or dash:** `held >= dash` is a dash, anything shorter is a dot. The dash point is two units, halfway
  between a dot (1 unit) and a dash (3 units).
- **Too long:** a hold of 2000 ms or more is no mark at all. At 2000 ms the code stops the sidetone; on release
  nothing is added. (The hold animation is exactly 2000 ms long and shows the dash turning red and shrinking from
  1760 ms.)
- **Space inside a letter:** any pause shorter than the letter gap. There is no minimum.
- **Letter gap:** the timer starts at each `release` and is cleared by the next `press`. When it fires, the letter
  is taken. The gap is about twice the standard three units, so beginners get Farnsworth-style room, and it is
  long enough that redraw and audio latency do not matter. Before the first mark of a letter there is no timer:
  the person can think as long as they like.
- **No word gap.** The next word is a new screen.

### What is checked, and when

`code` is the Morse code of the current letter, `typed` the marks keyed so far.

| Moment | Rule | Result |
| --- | --- | --- |
| `press`, and `typed` is already the whole `code` | one mark too many | **miss** at once, no sidetone |
| `release` | the new mark differs from `code[typed.length]` | **miss** at once |
| `release` | the new mark is right | add it, start the letter gap |
| letter gap fires | `typed == code` | **letter right** |
| letter gap fires | `typed` is shorter than `code` | **miss** (they sent a shorter letter) |

A wrong mark is flagged at once, so the person never keys on after a mistake, and what is on the display is always
a correct start of the code. Because of that there is no undo.

### After a miss

1. `bad.snd`, Morsel plays `bad`, the marks turn red (section 6).
2. The key is dead until 720 ms have passed **and** Start has been up for 300 ms. Presses in that time make no
   sound and no mark; they only push the 300 ms on.
3. The same letter again, `typed` empty, now **with its code shown** as guide marks, for the rest of this word.
4. The word is no longer clean (section 5). The letter's `known` count goes down by one.

The word never starts over, and nobody gets stuck: after one miss the answer is on the display.

## 4. States

| State | Front animation | Ends when |
| --- | --- | --- |
| `TITLE` | `idle` (loop) | Start release or OK short |
| `CARD` (level card) | `ready` (loop) | Start release or OK short |
| `READY` (waiting for a mark) | `ready` (loop); `yum` first when a letter was just eaten | Start press, OK |
| `HOLD` (Start is down) | `hold_<key><slot>` (one-shot, 2 s) | Start release |
| `GAP` (Start is up, marks keyed) | `gap_<key>` (one-shot, as long as the gap) | Start press, or the gap timer |
| `BAD` (a miss) | `bad` (one-shot, 720 ms) | see "After a miss" |
| `HINT` (a code is played) | `sing` (loop) | the code is over, or Start press |
| `CHEER` (word done) | `cheer` (one-shot, 1440 ms) | 1440 ms |
| `LEVELUP` | `levelup` (one-shot, 2400 ms) | 2400 ms |

Flow:

```
TITLE -> [CARD, if the level has no clean word yet] -> READY
READY -press-> HOLD -release-> GAP -press-> HOLD ...
GAP -gap timer, code complete-> READY on the next letter      (yum, 640 ms, does not block the key)
                              -> CHEER after the last letter  -> READY on a new word
                                                              -> LEVELUP -> CARD   (fifth clean word of a level)
HOLD / GAP -miss-> BAD -> READY on the same letter, guide on
READY / GAP -OK short-> HINT -> READY
any play state -OK long-> READY on a new word;  -Back short-> quit (holding Back closes the app too)
```

Details:

- **Letter right, not the last one:** `yum.snd`; the letter turns green, the next one white; the marks are replaced
  by the next letter's guide marks or by nothing; animation `yum`, and a 640 ms timer switches it to `ready` unless
  the state changed meanwhile. The key is live at once: a press during `yum` goes to `HOLD`.
- **Letter right, the last one:** straight to `CHEER`, no `yum`: `word.snd`, every letter green, marks gone, the
  pips updated, LED green. The key is dead for the 1440 ms.
- **`LEVELUP`:** `level.snd`, LED gold, the letters and pips are removed in the same draw (the animation uses the
  whole display). Then the card of the new level.
- **`HINT`** (OK short): if marks were keyed, they are dropped and the gap timer cleared. The guide marks of the
  letter appear and stay for this word. The code is played with `key.snd`: for each mark, start the tone and
  redraw that guide mark white, stop it after 1 unit (dot) or 3 units (dash), redraw the mark in the guide color,
  wait 1 unit. A Start press stops the playing at once and is handled as a normal press. A hint makes the word
  not clean.
- **Introduction:** when a letter the person has never keyed right (`known == 0`) becomes the current one, and
  guides are not set to "never", its code is played the same way 400 ms later, unless Start was pressed first.
  This does not cost the clean word.
- **Skip** (OK long): a new word; the streak is 0.
- **Too long a hold** (2000 ms): sidetone off; on release go to `GAP` if marks are keyed (the gap timer starts
  again), else to `READY`.

## 5. Learning

### Levels

Short codes first. A level adds two to four letters; its words use only letters known by then, and each has at
least one of the new letters. The tables are in section 12.

| Level | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| New | E T A N | I M | S O | R D U | G K W | H L P | B C F | V Y J | Q X Z | none: every word |

### Choosing a word

- Level 1 to 9: with probability 0.3 (and level > 1) a random word of an earlier level, for review; otherwise the
  next word of the level's own list, drawn from a shuffled bag that is shuffled again when it is empty.
- Level 10: a random word of any level.
- Never the word that was just keyed.

### Level 10 speeds up

Level 10 has five speed steps ("paces"): Slow, Normal and Fast as above, then dash at 160 ms with a 480 ms gap, then
dash at 130 ms with a 400 ms gap (both with Fast's `hold_f*` and `gap_f` sections: the JS clock judges, the animation
is a guide). Level 10 starts at the speed of the settings. Every 10 clean words in a row it goes one step faster: a
`FASTER` screen for 2 s (`sing`, `SPEED n` in tiny amber; back: `back_cheer`, `FASTER!`, `SPEED n OF 5`, the new dash
time), `level.snd` and the gold LED. A word that isn't clean (a miss, a hint, a skip) goes one step back, never below
the settings. The pips show the way to the next step, one for every 2 clean words; all five at the top speed. The step
is saved as `pace` (0..4). The mascot's colours follow the step: `morsel.anim` is Normal's blue, `morsel_p<i>.anim`
the others.

The sidetone lasts at least 90 ms from when it really started, so a quick tap is always heard (a play takes about
33 ms to start; a stop sent at once would cut it to nothing).

### The guide (the code shown on the display)

Each letter has a count `known`, 0 to 3.

- Keyed right at the first try, without a hint: `known + 1` (at most 3). A miss: `known - 1` (at least 0). The
  retry after a miss, and a letter keyed after its hint, earn nothing. A letter keyed right with the automatic
  guide or after its introduction does earn the `+ 1`.
- The guide marks of the current letter are shown when the setting is "always", or when it is "while learning"
  and `known < 2`, or after a miss or a hint on that letter in this word.

So a new letter is shown with its code the first two times, then from memory; a letter that keeps going wrong gets
its code back.

### Score

- A word is **clean** when it had no miss and no hint (the introduction and the automatic guide do not count).
- **Pips:** the clean words keyed at the level, 0 to 5; a review word from an earlier level counts like any other. The fifth one finishes the level (levels 1 to 9): `LEVELUP`, and
  the next level opens and becomes the current one. A level that is already finished keeps its five pips.
- On level 10 the pips show the streak, at most 5.
- **Streak:** clean words in a row; a word that is not clean, or a skip, sets it to 0. **Best** is the longest.
- **Words:** every word finished, clean or not.

### Saved (`localStorage`, one key, `morsel`)

```json
{"v":1,"level":3,"max":3,"clean":[5,5,2,0,0,0,0,0,0,0],"known":"33321100000000000000000000","streak":4,"best":7,"words":42}
```

`known` is one digit per letter in the teaching order `ETANIMSORDUGKWHLPBCFVYJQXZ`. Write it when a word is done,
when the level changes and when the app goes to the title or quits with something changed. Never per letter:
every write rewrites flash.

### Settings (`src/appmeta/settings.json`, drawn by the firmware)

| Field | Type | Label | Options / default |
| --- | --- | --- | --- |
| `speed` | enum | Keying speed | `slow` "Slow (dash: hold 0.4 s)", `normal` "Normal (0.3 s)", `fast` "Fast (0.2 s)"; default `normal` |
| `guide` | enum | Show the code | `auto` "While learning", `always` "Always", `never` "Never"; default `auto` |
| `sound` | boolean | Sound | default `true`; off silences the sidetone, the hints and the effects |
| `unlock` | boolean | All levels unlocked | default `false`; on lets the wheel choose any of the ten levels |

The level is chosen in the app (the wheel on the title) and saved in `localStorage`; an app cannot write settings.

## 6. Front display, 72x16

Common to every state: the animation element covers the whole display at `x: 0, y: 0` and is **on top**
(`z_index: 2`); everything the code draws has `z_index: 1`. Morsel has x 0..17. Text and marks start at **x 20**.
A new section, or the same one again, needs a new element id.

### A word (`READY`, `HOLD`, `GAP`, `BAD`, `HINT`, `CHEER`)

| Element | Id | Where | Details |
| --- | --- | --- | --- |
| The word | `l0`..`l4`, one text element per letter | font `bold`, `y: -2` (glyphs on rows 0..6), `align: top_left`, `x = 20 + the advances of the letters before it` | advances in section 12; no word reaches past x 63 |
| The marks of the current letter | `m0`..`m3`, rectangles | `y: 10, height: 3` (rows 10..12); a dot is 3 px wide, a dash 9; mark i starts at `x = 20 + 6 * slot`, `slot = dots before it + 2 * dashes before it` | 3 px between marks; the longest letters (J, Q, Y) end at x 58 |
| The fuse | in the animation | row 15, x 20..58, its spark on row 14 | only in `gap_*` |
| The pips | `p0`..`p4`, rectangles | `x: 68, width: 3, height: 2`, `y` = 13, 10, 7, 4, 1 (`p0` is the bottom one) | lit from the bottom |

Letter colors: done `#4DFF88FF`, current `#FFFFFFFF`, still to come `#7C90B8FF`.

Mark colors: keyed `#FFB347FF`; guide (not keyed yet) `#5878B0FF`; wrong `#FF4040FF`; the mark a hint is playing
`#FFFFFFFF`. A guide mark and the keyed mark that replaces it are the same element (`m<i>`), drawn again in
another color, never two rectangles on top of each other. A mark that is not there is left out of the frame.

What each state shows in rows 10..12:

| State | Marks |
| --- | --- |
| `READY`, guide off | the keyed marks (none at first) |
| `READY`, guide on | the whole code: keyed marks amber, the rest in the guide color |
| `HOLD` | as before; the animation draws the forming mark at the next mark's place, over its guide mark if there is one |
| `GAP` | as `READY`, with the new mark in amber |
| `BAD`, wrong mark | the marks keyed before it amber, the wrong one red at the width that was keyed; **the guide marks after it are left out** (a red dash where a dot was due would lie over the next one) |
| `BAD`, too short or one too many | every keyed mark red |
| `HINT` | the whole code in the guide color, the mark that sounds white |
| `CHEER` | no marks: the tape of the animation runs there (x 18..65) under the green word |

`HOLD` section name: `hold_` + speed key + slot of the mark being keyed, for example `hold_n2` for the second
mark after a dash at normal speed. Slots are 0..5 for every letter.

### Title

| Element | Id | Where | Details |
| --- | --- | --- | --- |
| `MORSEL` | `t1` | font `bold`, `x: 20, y: -2`, `#FFFFFFFF` | 42 px wide, to x 61 |
| `LEVEL 3` | `t2` | font `tiny`, `x: 20, y: 10`, `#FFB347FF` | the wheel changes it |
| The pips of that level | `p0`..`p4` | as above | |

### Level card

| Element | Id | Where | Details |
| --- | --- | --- | --- |
| `LEVEL 4` | `t1` | font `bold`, `x: 20, y: -2`, `#FFFFFFFF` | `LEVEL 10` is 50 px wide, to x 69 |
| `NEW RDU` | `t2` | font `tiny`, `x: 20, y: 10`, `#FFB347FF` | the new letters without spaces (`NEW ETAN` is the longest, 8 characters); level 10: `ALL 26` |

No pips on the card (the level number may reach them).

### Level up

Only the animation: `levelup` spells LEVEL UP itself. Remove `l*`, `m*`, `p*`, `t*` in the same draw.

### What is drawn at each event while keying

| Event | Elements that change | Requests |
| --- | --- | --- |
| Start press | animation -> `hold_*` | 1 draw (+ clear of the old animation id) |
| Start release, mark right | `m<i>` amber; animation -> `gap_*` | 1 draw (+ clear) |
| Letter right | two letters recolored; `m*` replaced; animation -> `yum` | 1 draw (+ clear), and 1 more when `yum` gives way to `ready` |
| Miss | `m*` red; animation -> `bad`; back `b_st` | 1 draw (+ clear); 1 more when the retry begins |

If the press frame has not been sent when the release comes, it is never sent: the release frame replaces it.

## 7. Back display, 160x80, gray

Everything stays in x 0..136. Text colors: bright `#FFFFFFFF`, plain `#AAAAAAFF`, quiet `#777777FF`.

### A word

| Element | Id | Where | Details |
| --- | --- | --- | --- |
| `LEVEL 4` | `b_lv` | font `small`, `x: 0, y: 0`, bright | |
| `STREAK 3` | `b_st` | font `small`, `x: 136, y: 0`, `align: top_right`, plain | after a miss, until the letter is right: `SENT .-` (the marks keyed), or `SENT E` when they make a letter |
| The chart | `b_chart` | image `images/back_chart_<level>.png`, `x: 0, y: 14`, `align: top_left`, 136x66 | every letter known at this level with its code; the level's new letters are brightest |
| The marker | `b_mk` | rectangle 2x7, bright, `x = 34 * (i % 4)`, `y = 14 + 9 * floor(i / 4)`, `i` = the letter's place in `ETANIMSORDUGKWHLPBCFVYJQXZ` | only while the guide of the current letter is shown; without it the person finds the letter on the chart themselves |

The chart is a table of four columns, 34 px each, and lines of 9 px: a 5x7 letter at x + 3, its marks from x + 10
(a dot 2x3, a dash 5x3, 2 px apart).

### Title

| Element | Id | Where |
| --- | --- | --- |
| Morsel | `b_pic` | image `images/back_title.png` (54x48), `x: 2, y: 16`, `align: top_left` |
| `MORSEL` | `b_t1` | font `bold`, `x: 62, y: 0`, bright |
| `LEVEL 3 OF 10` | `b_t2` | font `small`, `x: 62, y: 14`, bright |
| `WORDS 42` | `b_t3` | font `small`, `x: 62, y: 26`, plain |
| `BEST STREAK 7` | `b_t4` | font `small`, `x: 62, y: 38`, plain |
| `TAP = DOT` | `b_t5` | font `small`, `x: 62, y: 54`, quiet |
| `HOLD = DASH` | `b_t6` | font `small`, `x: 62, y: 66`, quiet |

### Level up

| Element | Id | Where |
| --- | --- | --- |
| Morsel cheering | `b_pic` | image `images/back_cheer.png` (54x48), `x: 2, y: 16`, `align: top_left` |
| `LEVEL 4` | `b_t1` | font `bold`, `x: 62, y: 12`, bright |
| `NEW LETTERS` | `b_t2` | font `small`, `x: 62, y: 30`, plain |
| `R  D  U` | `b_t3` | font `bold`, `x: 62, y: 42`, bright (level 10: `ALL 26`) |

### Level card

As for a word: `b_lv`, the chart of the new level, and `b_st` reading `NEW R D U` (level 10: `ALL LETTERS`).
No marker.

## 8. Colors

Each has one channel near full, because a dark color is as good as off on the LEDs.

| Use | Color | Where it is drawn |
| --- | --- | --- |
| Morsel's body | `#35B8FFFF` | animation; also the fuse |
| Body shade, lamp off | `#1E78FFFF` | animation |
| Body shine, aerial | `#A8E8FFFF` | animation |
| Eye, flashes, current letter, hint mark | `#FFFFFFFF` | animation and code |
| Tongue, cheek | `#FF4D6AFF` | animation |
| Feet | `#FF9A1EFF` | animation |
| Lamp lit, spark, LEVEL UP | `#FFE27AFF` | animation |
| **A keyed mark**, accent text | `#FFB347FF` | animation and code: the same amber |
| The tail of a mark that is not a dash yet | `#C060FFFF` | animation |
| Right: finished letters, sparkles | `#4DFF88FF` | animation and code |
| Wrong: marks, Morsel's shade when sour | `#FF4040FF` | animation and code |
| Morsel's body when sour | `#FF8A7AFF` | animation |
| Letters still to come | `#7C90B8FF` | code |
| Guide marks | `#5878B0FF` | code |
| Pip lit / unlit | `#FFD23FFF` / `#3C4660FF` | code |
| LED: word done / level up | `#4DFF88FF` / `#FFD23FFF` | `led_notification_color` |

The animation uses exactly the twelve colors above it is listed for; `make_art.py` asserts it.

### Morsel's color is the pace

The app has five speed steps ("paces", defined in `src/main.ts`): 0 slow, 1 normal and 2 fast are the three speeds
of the settings; 3 and 4 are earned on level 10. Morsel is a different color at each, hotter as it gets faster:
ice, water, electric, hot, gold. The hues go from turquoise to yellow the long way round, past violet and pink,
so none is near the red of a wrong letter or the green of a right one.

| Pace | Sections it plays | File | Body (use as accent) | Shade, lamp off | Shine, aerial | Feet | Tongue, cheek |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 slow | `hold_s*`, `gap_s` | `animations/morsel_p0.anim` | `#2EE6DCFF` turquoise | `#10B4D8FF` | `#C4FFF6FF` | `#FF9A1EFF` | `#FF4D6AFF` |
| 1 normal | `hold_n*`, `gap_n` | `animations/morsel.anim` | `#35B8FFFF` blue | `#1E78FFFF` | `#A8E8FFFF` | `#FF9A1EFF` | `#FF4D6AFF` |
| 2 fast | `hold_f*`, `gap_f` | `animations/morsel_p2.anim` | `#A478FFFF` violet | `#6C40FFFF` | `#E0D0FFFF` | `#FF9A1EFF` | `#FF4D6AFF` |
| 3 | `hold_f*`, `gap_f` | `animations/morsel_p3.anim` | `#FF5AE0FF` pink | `#C038F0FF` | `#FFD0F8FF` | `#FF9A1EFF` | `#FFE27AFF` |
| 4 | `hold_f*`, `gap_f` | `animations/morsel_p4.anim` | `#FFD83AFF` yellow | `#FF9A1EFF` | `#FFF8C8FF` | `#FFFFFFFF` | `#FF4D6AFF` |

Only Morsel changes (the px in x 0..17 that were one of the five blue-Morsel colors). The marks, the forming
mark, the fuse (still `#35B8FFFF`), the crumbs, the tape, the sparkles, the lamp's light and the whole red look of
`bad` are the same at every pace, so a miss reads the same whatever the speed. On the pink Morsel the tongue is
yellow, because the usual pink would not show; on the yellow one the feet are white, because its shade is the
orange of the feet.

## 9. The animation: `src/animations/morsel.anim`

72x16, 25 fps, 1296 frames, 28 sections, about 48 KB. Morsel has x 0..17 in every frame. Every one-shot ends on
the first frame of `ready`, so `ready` can follow without a jump; Morsel's body is still in `ready`, `hold_*` and
`gap_*`, so cutting between them on any frame shows only the mouth and the lamp change.

| Section | Frames | Kind | Draws outside x 0..17 | What happens |
| --- | --- | --- | --- | --- |
| `idle` | 100 (4 s) | loop | nothing | the lamp flashes M (dash, dash) and the mouth says it; a blink |
| `ready` | 75 (3 s) | loop | nothing | still; a blink |
| `hold_s0`..`hold_s5`, `hold_n0`..`hold_n5`, `hold_f0`..`hold_f5` | 50 (2 s) each | one-shot | rows 10..12, x `20 + 6 * slot` .. `+ 8` | lamp lit, mouth ajar; an amber dot at once and a violet tail that grows; on the lock frame (10, 7 or 5) the mark flashes white, the mouth opens wide, and from two frames later it is a full amber dash; from frame 44 it is red and shrinks; the last frame is `ready`'s first |
| `gap_s`, `gap_n`, `gap_f` | 30, 22, 15 (1200, 880, 600 ms) | one-shot | row 15 and the spark on row 14, x 20..58 | the fuse burns from the right towards Morsel and is gone on the last frame |
| `yum` | 16 (640 ms) | one-shot | rows 10..11, x 18..37 | three crumbs fly into the open mouth (frames 0..4), two chomps, a hop with a green sparkle |
| `bad` | 18 (720 ms) | one-shot | nothing | red, a shake and a squint for 12 frames, then blue with the eye shut, then calm |
| `sing` | 24 (960 ms) | loop | nothing | lamp lit, a happy eye, the mouth opens and shuts |
| `cheer` | 36 (1440 ms) | one-shot | rows 10..12, x 18..65 | three hops; a tape of colored dots and dashes runs from x 65 into the mouth (it spells YUM) |
| `levelup` | 60 (2400 ms) | one-shot | everything | hops; `LEVEL UP` appears letter by letter on rows 4..10, x 21..67, a shine runs over it, six stars twinkle on rows 0..2 and 13..15; the letters leave from the left |

The frame numbers of every section are in section 12.

### The files of the other paces

`morsel_p0.anim`, `morsel_p2.anim`, `morsel_p3.anim` and `morsel_p4.anim` hold the same frames as `morsel.anim` in
the colors of their pace (section 8), under the same section names and with the same timing, but only the sections
a word needs, in this order: `ready`, `hold_<key>0`..`hold_<key>5`, `gap_<key>`, `yum`, `bad`, `sing`, `cheer`,
where `<key>` is `s` for pace 0 and `f` for paces 2, 3 and 4. Each is 12 sections and about 20 KB (499 frames for
pace 0, 484 for the others). Their frame numbers are in `tools/lessons.json` under `paces`.

`idle` (the title) and `levelup` are in `morsel.anim` only, where Morsel is blue. A level can be finished at pace 0
or 2 (levels 1 to 9 use the speed of the settings), so there Morsel is blue for the 2.4 s of LEVEL UP and on the
title. To change that, add the names to `PACE_SECTIONS` in `make_art.py` (`levelup` adds about 7 KB to a file).

How the forming mark and the display agree: the hold frame is drawn one redraw late, and so is the release frame
that replaces it, so the animation is on the display for about as long as the button was down. What it shows
when it is replaced is what the hold was. A person who waits for the white flash before letting go has always
made a dash.

## 10. Pictures

| File | Size | What |
| --- | --- | --- |
| `src/animations/morsel_p0.anim`, `_p2`, `_p3`, `_p4` | 72x16, about 20 KB each | Morsel in the colors of the other paces (section 9) |
| `src/images/back_chart_1.png` .. `back_chart_10.png` | 136x66, gray + alpha | the chart of each level; in 10 every letter is equally bright |
| `src/images/back_title.png` | 54x48, gray + alpha | Morsel, mouth ajar, lamp lit |
| `src/images/back_cheer.png` | 54x48, gray + alpha | Morsel in a hop, mouth wide, sparkles |
| `src/images/icon_source.png` | 16x16 RGBA | Morsel, for `busy-emulator icon --from src/images/icon_source.png` |

All grays are one of the display's 16 levels; alpha is 0 or 255.

## 11. Sounds

`key.snd` (the sidetone, 650 Hz) exists. These are wanted, all short and soft, none louder than the sidetone:

| File | When | Character |
| --- | --- | --- |
| `yum.snd` | a letter is right | a quick two-note nibble going up, about 880 then 1320 Hz, 60 ms each, round (sine with a fast decay): a small "mm-hm", about 130 ms in all |
| `bad.snd` | a miss | a low soft "bwomp": about 200 Hz sliding down to 140 Hz over 220 ms, no buzz, no harsh edge: a mistake, not an alarm |
| `word.snd` | a word is done | three rising notes, C5 E5 G5, 90 ms each, the last one ringing out with a little sparkle on top, about 500 ms |
| `level.snd` | a level is done | a small fanfare: C5 E5 G5 C6, then G5 C6 held, about 1.3 s, brighter than `word.snd` (a touch of square or a fifth above) |
| `tick.snd` | the wheel on the title | a dry 20 ms tick |

The hints and the introductions are played with `key.snd` itself, so a played code sounds exactly like a keyed
one. `yum.snd` may be cut off by the sidetone when the person keys on at once: that is fine.

## 12. Tables

### Morse table

| Letter | Code | Letter | Code | Letter | Code | Letter | Code |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | `.-` | B | `-...` | C | `-.-.` | D | `-..` |
| E | `.` | F | `..-.` | G | `--.` | H | `....` |
| I | `..` | J | `.---` | K | `-.-` | L | `.-..` |
| M | `--` | N | `-.` | O | `---` | P | `.--.` |
| Q | `--.-` | R | `.-.` | S | `...` | T | `-` |
| U | `..-` | V | `...-` | W | `.--` | X | `-..-` |
| Y | `-.--` | Z | `--..` |  |  |  |  |

### Levels and words

289 words.

| Level | New letters | Codes | Words |
| --- | --- | --- | --- |
| 1 | E T A N | E `.`, T `-`, A `.-`, N `-.` | AT AN ANT TAN TEN NET EAT TEA ATE NEAT TENT TEEN (12) |
| 2 | I M | I `..`, M `--` | IT IN ME AM AIM MAN MEN MAT MET TIN TIE INN TIME MINT MEAT TEAM MEET NAME MAIN MINE NINE ITEM MEAN (23) |
| 3 | S O | S `...`, O `---` | SO NO ON TO SIT SET SEA SEE SON ONE TOE TOO SOON NOSE NOTE STEM MOST MIST MOON NOON SEAT EAST SOME ATOM OMEN TOES STONE NOTES ONION TOAST (30) |
| 4 | R D U | R `.-.`, D `-..`, U `..-` | RED RUN SUN DOT AND END ADD ODD OUR OUT USE DUE DAD MUD NUT RAT ART EAR ARM ROD DEAR READ ROAD RAIN TREE STAR DUST MUST DRUM TRAIN STORM ROUND SOUND UNDER DREAM RADIO MOUSE (37) |
| 5 | G K W | G `--.`, K `-.-`, W `.--` | GO WE EGG DOG DIG GUM KID KIT INK OAK WIN WET WAG TWO NOW OWN KING KITE WING WIND WORM WOOD GOOD GAME GOAT SKIN TASK WAIT WEEK WORD SNOW GROW TIGER WATER GREEN DRINK GIANT SWING WAGON (39) |
| 6 | H L P | H `....`, L `.-..`, P `.--.` | HI UP HAT HEN HOP HUG HOT PIG PEN PAN PIE PET LEG LIP LOG OWL HELP HOME HAND HOPE LAMP LION LAKE MILK PLAN POND PINK SHIP STOP HELLO APPLE HORSE HOTEL LEMON PANDA PEARL PLANT SLEEP SMILE WHALE (40) |
| 7 | B C F | B `-...`, C `-.-.`, F `..-.` | BE BAT BED BEE BUG BUS CAT CAB CAR COW CUP FAN FIG FOG FUN CUB BALL BEAR BIRD BLUE BOAT BOOK CAKE COLD CRAB FISH FROG FARM FIRE FOOD CLUB LEAF BREAD BEACH CLOUD COMET FRESH FRUIT CABIN (39) |
| 8 | V Y J | V `...-`, Y `-.--`, J `.---` | MY BY YES YOU JOY JAM JET JOB JOG VAN VET DAY KEY SKY TOY BOY FLY JUMP JOKE JUNE JULY VERY VOTE VINE LOVE FIVE GIVE WAVE YARN YOGA BABY JOLLY JUICE HAPPY VOICE YOUNG FUNNY (37) |
| 9 | Q X Z | Q `--.-`, X `-..-`, Z `--..` | FOX BOX SIX MIX WAX ZOO ZIP ZAP QUIZ ZERO ZONE ZOOM JAZZ NEXT TAXI EXIT QUIT COZY LAZY MAZE SIZE FIZZ QUIET QUEEN QUICK QUILT ZEBRA PIZZA EXTRA PIXEL SIXTY PRIZE (32) |
| 10 | none | | every word above |

`make_art.py` checks every word: 2 to 5 letters, only letters taught by its level, at least one new letter, no
word twice, and no wider than x 20..63 in the bold font.

### Sections of `morsel.anim`

| Section | Frames (first..last) | Count | Length | Kind |
| --- | --- | --- | --- | --- |
| `idle` | 0..99 | 100 | 4000 ms | loop |
| `ready` | 100..174 | 75 | 3000 ms | loop |
| `hold_s0` | 175..224 | 50 | 2000 ms | one-shot |
| `hold_s1` | 225..274 | 50 | 2000 ms | one-shot |
| `hold_s2` | 275..324 | 50 | 2000 ms | one-shot |
| `hold_s3` | 325..374 | 50 | 2000 ms | one-shot |
| `hold_s4` | 375..424 | 50 | 2000 ms | one-shot |
| `hold_s5` | 425..474 | 50 | 2000 ms | one-shot |
| `hold_n0` | 475..524 | 50 | 2000 ms | one-shot |
| `hold_n1` | 525..574 | 50 | 2000 ms | one-shot |
| `hold_n2` | 575..624 | 50 | 2000 ms | one-shot |
| `hold_n3` | 625..674 | 50 | 2000 ms | one-shot |
| `hold_n4` | 675..724 | 50 | 2000 ms | one-shot |
| `hold_n5` | 725..774 | 50 | 2000 ms | one-shot |
| `hold_f0` | 775..824 | 50 | 2000 ms | one-shot |
| `hold_f1` | 825..874 | 50 | 2000 ms | one-shot |
| `hold_f2` | 875..924 | 50 | 2000 ms | one-shot |
| `hold_f3` | 925..974 | 50 | 2000 ms | one-shot |
| `hold_f4` | 975..1024 | 50 | 2000 ms | one-shot |
| `hold_f5` | 1025..1074 | 50 | 2000 ms | one-shot |
| `gap_s` | 1075..1104 | 30 | 1200 ms | one-shot |
| `gap_n` | 1105..1126 | 22 | 880 ms | one-shot |
| `gap_f` | 1127..1141 | 15 | 600 ms | one-shot |
| `yum` | 1142..1157 | 16 | 640 ms | one-shot |
| `bad` | 1158..1175 | 18 | 720 ms | one-shot |
| `sing` | 1176..1199 | 24 | 960 ms | loop |
| `cheer` | 1200..1235 | 36 | 1440 ms | one-shot |
| `levelup` | 1236..1295 | 60 | 2400 ms | one-shot |

### Bold advances

The px from one capital to the next in the firmware's `bold` font (from busy-lib's font map; the glyph is one px
narrower):

`A7 B7 C7 D7 E6 F6 G7 H7 I5 J6 K7 L6 M10 N8 O7 P7 Q7 R7 S7 T7 U7 V8 W11 X7 Y7 Z7`

## 13. Not proven without the bar

These could not be checked without running the app. Each has a way out.

1. **How late the forming mark is.** It starts one redraw after the press. At the measured 285 ms a redraw (more
   with the clear of the old animation id) that is as long as a whole dash at normal speed and longer than one at
   fast speed: there the forming mark is mostly a replay that plays after the button is up, and a tap shows no
   hold frame at all. Only at slow speed, or with a redraw near 100 ms, does it run while the button is down.
   Nothing depends on it: the JS clock judges, the sidetone is the live cue, and the keyed mark appears with the
   release frame. Way out if the replay looks wrong: draw the hold frame only at slow speed, or not at all.
2. **Clearing the old animation id.** If the helper clears the old id before it draws the new one, Morsel may
   flicker at every press and release. Way out: draw the new id first and clear the old one after.
3. **The animation on top of rectangles.** The forming mark, the crumbs and the tape are drawn over guide marks
   with `z_index` 2 over 1 (the emulator's focus-timer example does the same with an animation over a
   rectangle). If the firmware orders them otherwise, leave guide mark i out of the frame while `HOLD` is drawn.
4. **What a one-shot shows when it ends.** The design does not rely on it: every one-shot is exactly as long as
   the state it belongs to (a hold is cut off at 2 s, a gap at the gap) and ends on `ready`'s first frame, and the
   code switches to `ready` on a timer after `yum`, `bad`, `cheer`.
5. **The size of the file.** 48 KB, 28 sections, 1296 frames: about twice the largest animation of the other
   apps. If it loads slowly, `HOLD_MAX_MS` or `SLOTS` in `make_art.py` are the knobs (the holds are about 27 KB of it).
6. **Dim colors on real LEDs.** The guide marks `#5878B0FF`, the letters to come `#7C90B8FF` and the unlit pips
   `#3C4660FF` are meant to be clearly dimmer than amber and white, not invisible. If they vanish on the bar,
   raise them.
7. **The bold advances.** Taken from busy-lib's font map, not from a screenshot. Check one wide word (`WAGON`
   must end at x 58) and one with an I (`RADIO`).
8. **The chart on the real back display.** Dots are 2x3 px and letters 5x7; sharp in the mock-up, unknown on the
   panel. The firmware's status icons were taken to start at x 137.
9. **The `tiny` font.** The font map gives 4 px a character (K N O U Z 5, M V W Y 6) and glyphs on rows 11..14 at
   `y: 10`; the brief says about 5 px. Every tiny text here is 8 characters or fewer, so it fits from x 20 either
   way (`NEW ETAN` is 40 px at 5 px a character).
10. **A code played with timers.** At fast speed a dot is 100 ms, and each audio call takes about 33 ms, so the
   rhythm of a hint is rough there. Way out: play hints no faster than the normal unit (140 ms).
