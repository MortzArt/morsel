<!-- Made by BUSY Bar Emulator from catalog.json. Edit it freely: once you change it, it is yours and is not made again. -->

# Morsel

Learn Morse code one small bite at a time. Morsel shows a short word and you key it with the Start button: tap for a dot, hold for a dash. Morsel, a hungry chomper, eats every letter you get right.

<img src="screenshots/front-1@8x.png" width="576" alt="Morsel on a BUSY Bar: keying NOSE, the code of N under the word">
<img src="screenshots/front-2@8x.png" width="576" alt="Morsel on a BUSY Bar: the next word, TEA">
<img src="screenshots/front-3@8x.png" width="576" alt="Morsel on a BUSY Bar: the title, level 2">
<img src="screenshots/back-1@4x.png" width="480" alt="Morsel on a BUSY Bar, the back display: the Morse chart, and what you sent">
<img src="screenshots/back-2@4x.png" width="480" alt="Morsel on a BUSY Bar, the back display: the Morse chart of the letters you know">
<img src="screenshots/back-3@4x.png" width="480" alt="Morsel on a BUSY Bar, the back display: level, words and best streak">

## How to use

- **Start**: The key: tap for a dot, hold for a dash; on the title, begins
- **Wheel turn**: On the title, chooses the level
- **Wheel press**: Plays the code of the current letter (hint); held, skips the word
- **Back**: Quits; your progress is kept

While a letter's code is new to you, its dots and dashes are shown under the word in blue, and played once the first time. A pause ends the letter: the fuse under the word shows how long. A wrong mark turns red and the letter starts again with its code shown, and the back display says what you sent. New letters come two to four at a time over 9 levels (E T A N, I M, S O, R D U, G K W, H L P, B C F, V Y J, Q X Z), each with its own words; level 10 mixes them all. Five clean words (no miss, no hint) open the next level. Level 10 never ends, and it speeds up: every 10 clean words in a row the keying gets one step faster (five speeds, down to a 0.13 s dash) and Morsel changes colour, from turquoise and blue to violet, pink and yellow; a word with a miss, a hint or a skip goes one step back, never below the speed you chose. The back display is a Morse chart of the letters you know, with the current one marked. Keying speed (slow, normal, fast), when to show the code, the sounds and unlocking every level are in the settings. Morsel and its motion are drawn by tools/make_art.py (its design is in tools/DESIGN.md) and packed with the BUSY Bar firmware's seq2anim encoder; the sounds are made by tools/make_sounds.py.

## Settings

Change them in the BUSY Bar's local web interface.

- **Keying speed**: How long a pause ends a letter, and how fast hints are played. A dash is a hold of about 0.3 s at every speed: the BUSY Bar's own long press. Default: Normal (0.9 s).
- **Show the code**: Show the dots and dashes of the letter to key. Default: While learning.
- **Sound**: The key's tone, the hints and the effects. Default: on.
- **All levels unlocked**: Let the wheel choose any of the ten levels. Default: off.

## Build and install

```sh
npm ci
npm run build         # dist/dev.mortzart.morsel.tgz
npm run app:install   # on a BUSY Bar connected over USB
```

Or open the folder in BUSY Bar Emulator and press Refresh.

Made for [BUSY Bar](https://busy.app).
