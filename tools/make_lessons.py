#!/usr/bin/env python3
"""Writes src/lessons.ts from tools/lessons.json (which tools/make_art.py writes): only what the app needs, compact.

    python3 tools/make_lessons.py    (from the app folder)
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
d = json.loads((ROOT / "tools" / "lessons.json").read_text())
morse = "".join(f'  {k}: "{v}",\n' for k, v in sorted(d["morse"].items()))
levels = "".join(f'  {{ new: "{l["new"]}", words: "{" ".join(l["words"])}".split(" ") }},\n' for l in d["levels"])
adv = ", ".join(f"{k}: {v}" for k, v in sorted(d["bold_advance"].items()))
speeds = "".join(f'  {k}: {{ key: "{v["key"]}", unit: {v["unit"]}, dash: {v["dash"]}, gap: {v["gap"]} }},\n' for k, v in d["speeds"].items())
out = f"""// Made by tools/make_lessons.py from tools/lessons.json: edit those, not this file.

/** The Morse code of each letter. */
export const MORSE: Record<string, string> = {{
{morse}}};

/** The order letters are taught in; also the order of the `known` digits that are saved. */
export const ORDER = "{d["order"]}";

/** Levels 1 to 9: the letters each adds and its words. Level {d["mix_level"]} is every word. */
export const LEVELS: {{ new: string; words: string[] }}[] = [
{levels}];

export const MIX_LEVEL = {d["mix_level"]};
/** Clean words that finish a level. */
export const LEVEL_GOAL = {d["level_goal"]};
/** A hold this long or longer is no mark. */
export const HOLD_MAX_MS = {d["hold_max_ms"]};

/** Px from one capital to the next in the firmware's bold font. */
export const BOLD_ADVANCE: Record<string, number> = {{ {adv} }};

export type Speed = {{ key: string; unit: number; dash: number; gap: number }};
export const SPEEDS: Record<string, Speed> = {{
{speeds}}};
"""
(ROOT / "src" / "lessons.ts").write_text(out)
print("src/lessons.ts:", len(out), "bytes")
