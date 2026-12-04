import { device } from "@shared/device";
import { loadValues, type SettingsValues } from "@shared/settings";
import manifest from "./appmeta/manifest.json";
import { BOLD_ADVANCE, HOLD_MAX_MS, LEVEL_GOAL, LEVELS, MIX_LEVEL, MORSE, ORDER, SPEEDS, type Speed } from "./lessons";
import { createScreen, errorText, rect, text, type Element } from "./screen";

// Morsel: a word on the bar, keyed in Morse with the Start button (a tap is a dot, a hold a dash). tools/DESIGN.md has
// the whole design: the states, the timing, the screens and the animation's sections.

const APP = manifest.id;
const screen = createScreen(APP);

// --------------------------------------------------------------------------------------------------------- the look

const X = 20;
const MARK_Y = 10;
const MARK_H = 3;
const DOT_W = 3;
const DASH_W = 9;
const PIP_X = 68;
const PIP_YS = [13, 10, 7, 4, 1];

const C = {
  white: "#FFFFFFFF",
  done: "#4DFF88FF",
  todo: "#7C90B8FF",
  keyed: "#FFB347FF",
  guide: "#5878B0FF",
  wrong: "#FF4040FF",
  pipOn: "#FFD23FFF",
  pipOff: "#3C4660FF",
  bright: "#FFFFFFFF",
  plain: "#AAAAAAFF",
  quiet: "#777777FF",
};
const LED_WORD = "#4DFF88FF";
const LED_LEVEL = "#FFD23FFF";

const T = {
  yum: 640,
  bad: 720,
  badUp: 300,
  cheer: 1440,
  levelup: 2400,
  intro: 400,
  /** A hint is played no faster than this unit: each sound call takes about 33 ms. */
  hintUnit: 140,
};

// --------------------------------------------------------------------------------------------------------- paces

/**
 * Level 10 speeds up: every PACE_WORDS clean words in a row, one step faster; a word that isn't clean, one step back,
 * never below the speed of the settings. The steps past Fast use Fast's animation (the hold and the fuse): the JS clock
 * judges every mark, so the animation is only a guide.
 */
const PACES: Speed[] = [SPEEDS.slow!, SPEEDS.normal!, SPEEDS.fast!, { key: "f", unit: 80, dash: 160, gap: 480 }, { key: "f", unit: 65, dash: 130, gap: 400 }];
const PACE_WORDS = 10;
const T_SPEEDUP = 2000;

// --------------------------------------------------------------------------------------------------------- saved

/** `pace`: the speed step earned on level 10, an index into PACES (0 = the speed of the settings). */
type Save = { v: 1; level: number; max: number; clean: number[]; known: string; streak: number; best: number; words: number; pace: number };

function loadSave(): Save {
  const fresh: Save = { v: 1, level: 1, max: 1, clean: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0], known: "0".repeat(26), streak: 0, best: 0, words: 0, pace: 0 };
  try {
    const raw = localStorage.getItem("morsel");
    if (!raw) return fresh;
    const s = JSON.parse(raw) as Partial<Save>;
    const num = (v: unknown, lo: number, hi: number, d: number) => (typeof v === "number" && v >= lo && v <= hi ? Math.floor(v) : d);
    const max = num(s.max, 1, MIX_LEVEL, 1);
    return {
      v: 1,
      level: num(s.level, 1, MIX_LEVEL, 1),
      max,
      clean: fresh.clean.map((_, i) => num(s.clean?.[i], 0, LEVEL_GOAL, 0)),
      known: typeof s.known === "string" && /^[0-3]{26}$/.test(s.known) ? s.known : fresh.known,
      streak: num(s.streak, 0, 1e6, 0),
      best: num(s.best, 0, 1e6, 0),
      words: num(s.words, 0, 1e9, 0),
      pace: num(s.pace, 0, PACES.length - 1, 0),
    };
  } catch {
    return fresh;
  }
}

// --------------------------------------------------------------------------------------------------------- state

type Mode = "title" | "card" | "play" | "levelup" | "speedup";
type Phase = "ready" | "hold" | "gap" | "bad" | "hint" | "cheer";

const save = loadSave();
let dirty = false;
let settings = { speed: SPEEDS.normal!, guide: "auto", sound: true, unlock: false };

let mode: Mode = "title";
let phase: Phase = "ready";
let word = "";
let lastWord = "";
let idx = 0;
let typed = "";
let clean = true;
/** Letters of this word whose code was shown after a miss or a hint: their guide stays on. */
let helped: boolean[] = [];
/** The current letter had a miss or a hint: keying it right earns nothing. */
let noCredit = false;
/** After a miss: what the back display says until the letter is right. */
let sent = "";
/** BAD: the marks to draw red. `wrongAt` is the index of the wrong one, or -1 when all are wrong. */
let badMarks = { marks: "", wrongAt: -1 };
/** HINT: the index of the mark that is sounding, -1 between marks. */
let hintMark = -1;
let levelUpPending = false;
let speedUpPending = false;
let bag: string[] = [];

/** The animation: its section, and a count that makes every new section a new element id. */
let anim = { section: "idle", loop: true, n: 0, path: "animations/morsel.anim" };

let startDown = false;
let upAt = 0;
/** The release belongs to a press that was ignored (or ended a hold that was too long). */
let ignoreRelease = false;
/** Title and card: Start begins on release, only after a press in the same state. */
let armed = false;
let badUntil = 0;
let tooLong = false;

let gapTimer: ReturnType<typeof setTimeout> | undefined;
let holdTimer: ReturnType<typeof setTimeout> | undefined;
let stepTimer: ReturnType<typeof setTimeout> | undefined;
let hintTimers: ReturnType<typeof setTimeout>[] = [];
let quitting = false;

const code = () => MORSE[word[idx] ?? ""] ?? "";
const knownOf = (letter: string) => Number(save.known[ORDER.indexOf(letter)] ?? "0");
function setKnown(letter: string, k: number) {
  const i = ORDER.indexOf(letter);
  if (i < 0) return;
  save.known = save.known.slice(0, i) + String(Math.max(0, Math.min(3, k))) + save.known.slice(i + 1);
  dirty = true;
}
const guideOn = () => settings.guide === "always" || helped[idx] === true || (settings.guide === "auto" && knownOf(word[idx] ?? "") < 2);
const highest = () => (settings.unlock ? MIX_LEVEL : save.max);
/** The step of the settings' speed among PACES. */
const basePace = () => Math.max(0, PACES.indexOf(settings.speed));
/** Level 10's step: what was earned, but never below the settings. */
const pace = () => Math.max(basePace(), save.pace);
/** The speed keying is judged at now. */
const speed = (): Speed => (save.level >= MIX_LEVEL ? PACES[pace()]! : settings.speed);
const paceName = (i: number) => `SPEED ${i + 1}`;

// --------------------------------------------------------------------------------------------------------- sound

/** Sound calls go one after another: a stop and a play sent at the same moment can fail. */
let audio: Promise<unknown> = Promise.resolve();
function queue(what: string, call: () => Promise<unknown>) {
  audio = audio.then(call).catch((err: unknown) => console.error(`${APP}: ${what}: ${errorText(err)}`));
}
/** The sidetone is playing: it's the only sound that is stopped. A stop with nothing playing fails. */
let toneOn = false;
/** The firmware said the press being keyed is long: it is a dash. */
let heldLong = false;
/** When the sidetone was asked for. */
let toneAskedAt = 0;
/**
 * The shortest sidetone. A play takes about 33 ms to start, so a quick tap stopped at once would sound for a few ms,
 * or not at all: each tone lasts at least this long from when it was asked for (the stop also waits for the play
 * call to answer, so on a BUSY Bar, where that takes 100-330 ms, it is longer).
 */
const MIN_TONE_MS = 90;
const sleep = (ms: number) => new Promise<void>((done) => setTimeout(done, ms));

function play(name: string) {
  if (!settings.sound) return;
  const tone = name === "key";
  toneOn = tone;
  if (tone) toneAskedAt = Date.now();
  queue(`sound ${name}`, async () => {
    await device.AudioPlay({ application_name: APP, path: `sounds/${name}.snd` });
  });
}
function stopSound() {
  if (!toneOn) return;
  toneOn = false;
  queue("stop", async () => {
    // From when it was asked for: on a BUSY Bar the play call alone can take 300 ms, and the tone has been on for most of it.
    const wait = toneAskedAt + MIN_TONE_MS - Date.now();
    if (wait > 0) await sleep(wait);
    await device.AudioStop();
  });
}

function persist() {
  if (!dirty) return;
  dirty = false;
  try {
    localStorage.setItem("morsel", JSON.stringify(save));
  } catch (err) {
    console.error(`${APP}: save: ${errorText(err)}`);
  }
}

// --------------------------------------------------------------------------------------------------------- drawing

/**
 * Morsel's colours follow the speed: morsel.anim is Normal's blue and has every section; morsel_p<i>.anim has the
 * other speeds' colours, with only the sections of a word. The title and the level-up stay blue.
 */
function animPath(section: string): string {
  const p = mode === "title" || section === "idle" || section === "levelup" ? 1 : save.level >= MIX_LEVEL ? pace() : basePace();
  return p === 1 ? "animations/morsel.anim" : `animations/morsel_p${p}.anim`;
}

function setAnim(section: string, loop = false) {
  anim = { section, loop, n: anim.n + 1, path: animPath(section) };
}

/** Where mark i of a code starts: 6 px a slot, a dot one slot, a dash two. */
function markX(c: string, i: number): number {
  let slot = 0;
  for (let k = 0; k < i; k++) slot += c[k] === "-" ? 2 : 1;
  return X + 6 * slot;
}
const markW = (m: string) => (m === "-" ? DASH_W : DOT_W);
const mark = (i: number, x: number, m: string, color: string) => rect(`m${i}`, x, MARK_Y, markW(m), MARK_H, color, { z_index: 1 });

function marks(): Element[] {
  const c = code();
  const out: Element[] = [];
  if (phase === "cheer" || mode !== "play") return out;
  if (phase === "bad") {
    const m = badMarks.marks;
    for (let i = 0; i < m.length; i++) {
      const wrong = badMarks.wrongAt < 0 || i === badMarks.wrongAt;
      out.push(mark(i, markX(m, i), m[i]!, wrong ? C.wrong : C.keyed));
    }
    return out;
  }
  if (phase === "hint") {
    for (let i = 0; i < c.length; i++) out.push(mark(i, markX(c, i), c[i]!, i === hintMark ? C.white : C.guide));
    return out;
  }
  const shown = guideOn() ? c.length : typed.length;
  for (let i = 0; i < shown; i++) out.push(mark(i, markX(c, i), c[i]!, i < typed.length ? C.keyed : C.guide));
  if (phase === "hold" && !tooLong && typed.length < c.length) {
    // The mark being keyed, in place of its guide (same id).
    const i = typed.length;
    const m = heldLong ? "-" : ".";
    const forming = mark(i, markX(typed + m, i), m, heldLong ? C.white : C.keyed);
    if (i < out.length) out[i] = forming;
    else out.push(forming);
  }
  return out;
}

function pips(level: number): Element[] {
  const toNext = save.streak % PACE_WORDS;
  const lit = level < MIX_LEVEL ? save.clean[level - 1] ?? 0 : pace() >= PACES.length - 1 ? LEVEL_GOAL : Math.floor((toNext * LEVEL_GOAL) / PACE_WORDS);
  return PIP_YS.map((y, i) => rect(`p${i}`, PIP_X, y, 3, 2, i < lit ? C.pipOn : C.pipOff, { z_index: 1 }));
}

function letters(): Element[] {
  const out: Element[] = [];
  let x = X;
  for (let i = 0; i < word.length; i++) {
    const ch = word[i]!;
    const color = phase === "cheer" || i < idx ? C.done : i === idx ? C.white : C.todo;
    out.push(text(`l${i}`, ch, "bold", color, x, -2, { z_index: 1 }));
    x += BOLD_ADVANCE[ch] ?? 7;
  }
  return out;
}

const newLetters = (level: number) => (level >= MIX_LEVEL ? "" : LEVELS[level - 1]!.new);

function front(): Element[] {
  const a: Element = { id: `a${anim.n}`, type: "animation", path: anim.path, section: anim.section, loop: anim.loop, x: 0, y: 0, z_index: 2 };
  if (mode === "levelup") return [a];
  if (mode === "speedup")
    return [a, text("t1", "FASTER", "bold", C.white, X, -2, { z_index: 1 }), text("t2", paceName(pace()), "tiny", C.keyed, X, 10, { z_index: 1 })];
  if (mode === "title")
    return [a, text("t1", "MORSEL", "bold", C.white, X, -2, { z_index: 1 }), text("t2", `LEVEL ${save.level}`, "tiny", C.keyed, X, 10, { z_index: 1 }), ...pips(save.level)];
  if (mode === "card") {
    const level = save.level;
    return [a, text("t1", `LEVEL ${level}`, "bold", C.white, X, -2, { z_index: 1 }), text("t2", level >= MIX_LEVEL ? "ALL 26" : `NEW ${newLetters(level)}`, "tiny", C.keyed, X, 10, { z_index: 1 })];
  }
  return [a, ...letters(), ...marks(), ...pips(save.level)];
}

function back(): Element[] {
  const on = { display: "back" };
  const t = (id: string, s: string, font: string, color: string, x: number, y: number, extra: object = {}) => text(id, s, font, color, x, y, { ...on, ...extra });
  const pic = (name: string): Element => ({ id: "b_pic", type: "image", path: `images/${name}.png`, x: 2, y: 16, align: "top_left", ...on });
  const chart = (level: number): Element => ({ id: "b_chart", type: "image", path: `images/back_chart_${level}.png`, x: 0, y: 14, align: "top_left", ...on });
  const level = save.level;

  if (mode === "title")
    return [
      pic("back_title"),
      t("b_t1", "MORSEL", "bold", C.bright, 62, 0),
      t("b_t2", `LEVEL ${level} OF ${MIX_LEVEL}`, "small", C.bright, 62, 14),
      t("b_t3", `WORDS ${save.words}`, "small", C.plain, 62, 26),
      t("b_t4", `BEST STREAK ${save.best}`, "small", C.plain, 62, 38),
      t("b_t5", "TAP = DOT", "small", C.quiet, 62, 54),
      t("b_t6", "HOLD = DASH", "small", C.quiet, 62, 66),
    ];
  if (mode === "speedup")
    return [
      pic("back_cheer"),
      t("b_t1", "FASTER!", "bold", C.bright, 62, 12),
      t("b_t2", `${paceName(pace())} OF ${PACES.length}`, "small", C.plain, 62, 30),
      t("b_t3", `PAUSE: ${(speed().gap / 1000).toFixed(2)} S`, "small", C.bright, 62, 44),
    ];
  if (mode === "levelup")
    return [
      pic("back_cheer"),
      t("b_t1", `LEVEL ${level}`, "bold", C.bright, 62, 12),
      t("b_t2", "NEW LETTERS", "small", C.plain, 62, 30),
      t("b_t3", level >= MIX_LEVEL ? "ALL 26" : newLetters(level).split("").join("  "), "bold", C.bright, 62, 42),
    ];
  const out = [t("b_lv", level >= MIX_LEVEL ? `LEVEL ${level}  ${paceName(pace())}` : `LEVEL ${level}`, "small", C.bright, 0, 0), chart(level)];
  if (mode === "card") {
    out.push(t("b_st", level >= MIX_LEVEL ? "ALL LETTERS" : `NEW ${newLetters(level).split("").join(" ")}`, "small", C.plain, 136, 0, { align: "top_right" }));
    return out;
  }
  out.push(t("b_st", sent || `STREAK ${save.streak}`, "small", C.plain, 136, 0, { align: "top_right" }));
  const i = ORDER.indexOf(word[idx] ?? "");
  if (phase !== "cheer" && i >= 0 && (guideOn() || phase === "hint")) out.push(rect("b_mk", 34 * (i % 4), 14 + 9 * Math.floor(i / 4), 2, 7, C.bright, on));
  return out;
}

function render(led?: string) {
  void screen.show([...front(), ...back()], led);
}

// --------------------------------------------------------------------------------------------------------- words

function shuffle<T>(list: T[]): T[] {
  const a = list.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = a[i]!;
    a[i] = a[j]!;
    a[j] = tmp;
  }
  return a;
}

function pickWord(): string {
  const level = save.level;
  const any = (upTo: number) => {
    const l = LEVELS[Math.floor(Math.random() * upTo)]!;
    return l.words[Math.floor(Math.random() * l.words.length)]!;
  };
  for (let tries = 0; tries < 20; tries++) {
    let w: string;
    if (level >= MIX_LEVEL) w = any(LEVELS.length);
    else if (level > 1 && Math.random() < 0.3) w = any(level - 1);
    else {
      if (bag.length === 0) bag = shuffle(LEVELS[level - 1]!.words);
      w = bag.pop()!;
    }
    if (w !== lastWord) return w;
  }
  return lastWord === "AT" ? "AN" : "AT";
}

function clearTimers() {
  for (const t of [gapTimer, holdTimer, stepTimer]) if (t !== undefined) clearTimeout(t);
  gapTimer = holdTimer = stepTimer = undefined;
  stopHint(false);
}

function newWord() {
  clearTimers();
  lastWord = word;
  word = pickWord();
  console.log(`${APP}: word ${word}`);
  idx = 0;
  typed = "";
  clean = true;
  helped = [];
  noCredit = false;
  sent = "";
  mode = "play";
  phase = "ready";
  setAnim("ready", true);
  render();
  introduce();
}

/** A letter never keyed right gets its code played once, unless Start comes first. */
function introduce() {
  if (settings.guide === "never" || knownOf(word[idx] ?? "") > 0) return;
  stepTimer = setTimeout(() => {
    stepTimer = undefined;
    if (mode === "play" && phase === "ready" && typed === "" && !startDown) playCode();
  }, T.intro);
}

// --------------------------------------------------------------------------------------------------------- keying

function press() {
  startDown = true;
  if (mode === "title" || mode === "card") {
    armed = true;
    return;
  }
  if (mode !== "play" || phase === "cheer" || phase === "bad" || Date.now() < badUntil) {
    ignoreRelease = true;
    return;
  }
  if (phase === "hint") stopHint(true);
  if (stepTimer !== undefined) {
    clearTimeout(stepTimer);
    stepTimer = undefined;
  }
  if (gapTimer !== undefined) {
    clearTimeout(gapTimer);
    gapTimer = undefined;
  }
  const c = code();
  if (typed.length >= c.length) {
    // One mark too many.
    ignoreRelease = true;
    miss(typed, -1);
    return;
  }
  tooLong = false;
  heldLong = false;
  play("key");
  phase = "hold";
  // Nothing that grows: on a BUSY Bar a draw takes 100-330 ms, so a growing mark runs on past a quick tap and looks
  // like a dash. A dot shows now; it becomes a dash when the firmware says the press is long.
  if (anim.section !== "ready") setAnim("ready", true);
  render();
  holdTimer = setTimeout(() => {
    holdTimer = undefined;
    tooLong = true;
    stopSound();
    render(); // the forming dash goes: a hold this long is no mark
  }, HOLD_MAX_MS);
}

function release() {
  startDown = false;
  upAt = Date.now();
  if (ignoreRelease) {
    ignoreRelease = false;
    if (phase === "bad") scheduleRetry();
    return;
  }
  if (mode === "title" || mode === "card") {
    if (armed) begin();
    armed = false;
    return;
  }
  if (mode !== "play" || phase !== "hold") return;
  if (holdTimer !== undefined) clearTimeout(holdTimer);
  holdTimer = undefined;
  if (tooLong) {
    // Too long for a mark: nothing is added.
    toGapOrReady();
    return;
  }
  stopSound();
  // The firmware's verdict, not this clock: while the app is busy with a draw its events wait, so a quick tap comes
  // in late and measures long. The firmware's "long" comes about 300 ms into a press, timed by the firmware.
  const m = heldLong ? "-" : ".";
  const c = code();
  if (m !== c[typed.length]) {
    miss(typed + m, typed.length);
    return;
  }
  typed += m;
  toGapOrReady();
}

function toGapOrReady() {
  if (typed === "") {
    phase = "ready";
    setAnim("ready", true);
    render();
    return;
  }
  phase = "gap";
  setAnim(`gap_${speed().key}`);
  render();
  gapTimer = setTimeout(() => {
    gapTimer = undefined;
    if (typed === code()) letterRight();
    else miss(typed, -1);
  }, speed().gap);
}

function letterRight() {
  const letter = word[idx]!;
  if (!noCredit) setKnown(letter, knownOf(letter) + 1);
  noCredit = false;
  sent = "";
  typed = "";
  idx += 1;
  if (idx >= word.length) {
    wordDone();
    return;
  }
  play("yum");
  phase = "ready";
  setAnim("yum");
  render();
  const n = anim.n;
  stepTimer = setTimeout(() => {
    stepTimer = undefined;
    if (anim.n === n && phase === "ready") {
      setAnim("ready", true);
      render();
    }
    introduce();
  }, T.yum);
}

/** `keyed` the marks as they were keyed; `wrongAt` the wrong one, or -1 when they're all wrong (too short, too many). */
function miss(keyed: string, wrongAt: number) {
  clearTimers();
  stopSound();
  play("bad");
  const letter = word[idx]!;
  setKnown(letter, knownOf(letter) - 1);
  clean = false;
  noCredit = true;
  helped[idx] = true;
  const as = Object.keys(MORSE).find((k) => MORSE[k] === keyed);
  sent = `SENT ${as ?? keyed}`;
  // After a wrong mark, the guide marks after it are left out: a red dash where a dot was due would lie over the next.
  badMarks = { marks: wrongAt >= 0 ? keyed.slice(0, wrongAt + 1) : keyed, wrongAt };
  typed = "";
  phase = "bad";
  badUntil = Date.now() + T.bad;
  setAnim("bad");
  render();
  stepTimer = setTimeout(() => {
    stepTimer = undefined;
    scheduleRetry();
  }, T.bad);
}

/** The retry begins when the miss has had its 720 ms and Start has been up for 300 ms. */
function scheduleRetry() {
  if (phase !== "bad" || mode !== "play") return;
  if (stepTimer !== undefined) return;
  const now = Date.now();
  if (startDown) return; // the release calls again
  const wait = Math.max(badUntil - now, upAt + T.badUp - now);
  if (wait > 0) {
    stepTimer = setTimeout(() => {
      stepTimer = undefined;
      scheduleRetry();
    }, wait);
    return;
  }
  phase = "ready";
  setAnim("ready", true);
  render();
}

function wordDone() {
  clearTimers();
  save.words += 1;
  if (clean) {
    save.streak += 1;
    save.best = Math.max(save.best, save.streak);
    const level = save.level;
    if (level < MIX_LEVEL && save.clean[level - 1]! < LEVEL_GOAL) {
      save.clean[level - 1]! += 1;
      levelUpPending = save.clean[level - 1] === LEVEL_GOAL;
    }
  } else save.streak = 0;
  if (save.level >= MIX_LEVEL) {
    if (clean && save.streak % PACE_WORDS === 0 && pace() < PACES.length - 1) {
      save.pace = pace() + 1;
      speedUpPending = true;
    } else if (!clean && save.pace > basePace()) save.pace = pace() - 1;
  }
  dirty = true;
  persist();
  play("word");
  phase = "cheer";
  setAnim("cheer");
  render(LED_WORD);
  stepTimer = setTimeout(() => {
    stepTimer = undefined;
    if (levelUpPending) levelUp();
    else if (speedUpPending) speedUp();
    else newWord();
  }, T.cheer);
}

function levelUp() {
  levelUpPending = false;
  save.level = Math.min(MIX_LEVEL, save.level + 1);
  save.max = Math.max(save.max, save.level);
  bag = [];
  dirty = true;
  persist();
  play("level");
  mode = "levelup";
  setAnim("levelup");
  render(LED_LEVEL);
  stepTimer = setTimeout(() => {
    stepTimer = undefined;
    toCard();
  }, T.levelup);
}

function speedUp() {
  speedUpPending = false;
  console.log(`${APP}: ${paceName(pace())}`);
  play("level");
  mode = "speedup";
  setAnim("sing", true);
  render(LED_LEVEL);
  stepTimer = setTimeout(() => {
    stepTimer = undefined;
    newWord();
  }, T_SPEEDUP);
}

function toCard() {
  mode = "card";
  setAnim("ready", true);
  render();
}

// --------------------------------------------------------------------------------------------------------- hints

/** Plays the current letter's code with the sidetone, lighting each mark as it sounds. */
function playCode() {
  if (gapTimer !== undefined) clearTimeout(gapTimer);
  gapTimer = undefined;
  typed = "";
  phase = "hint";
  hintMark = -1;
  setAnim("sing", true);
  render();
  const unit = Math.max(T.hintUnit, speed().unit);
  const c = code();
  let at = 200;
  for (let i = 0; i < c.length; i++) {
    const len = c[i] === "-" ? 3 * unit : unit;
    hintTimers.push(
      setTimeout(() => {
        hintMark = i;
        play("key");
        render();
      }, at),
    );
    hintTimers.push(
      setTimeout(() => {
        stopSound();
        hintMark = -1;
        render();
      }, at + len),
    );
    at += len + unit;
  }
  hintTimers.push(
    setTimeout(() => {
      hintTimers = [];
      phase = "ready";
      setAnim("ready", true);
      render();
    }, at + 200),
  );
}

function stopHint(sound: boolean) {
  if (hintTimers.length === 0) return;
  for (const t of hintTimers) clearTimeout(t);
  hintTimers = [];
  hintMark = -1;
  if (sound) stopSound();
}

function hint() {
  if (mode !== "play" || (phase !== "ready" && phase !== "gap")) return;
  clean = false;
  noCredit = true;
  helped[idx] = true;
  if (stepTimer !== undefined) clearTimeout(stepTimer);
  stepTimer = undefined;
  playCode();
}

// --------------------------------------------------------------------------------------------------------- flow

function begin() {
  if (mode === "title" && save.level < MIX_LEVEL && save.clean[save.level - 1] === 0) {
    toCard();
    return;
  }
  newWord();
}

function quit(unbind: () => void) {
  if (quitting) return;
  quitting = true;
  clearTimers();
  stopSound();
  persist();
  unbind();
  // Nothing else is pending now, so the app ends and the bar takes the screen back.
  void device.DisplayClear({ application_name: APP }).catch(() => undefined);
}

function applySettings(v: SettingsValues | null) {
  const speed = SPEEDS[String(v?.speed ?? "normal")] ?? SPEEDS.normal!;
  settings = {
    speed: speed as Speed,
    guide: ["auto", "always", "never"].includes(String(v?.guide)) ? String(v?.guide) : "auto",
    sound: v?.sound !== false,
    unlock: v?.unlock === true,
  };
  if (save.level > highest()) save.level = highest();
}

function main() {
  setAnim("idle", true);
  render();
  void loadValues()
    .then((v) => {
      applySettings(v);
      if (mode === "title") render();
    })
    .catch((err: unknown) => console.error(`${APP}: settings: ${errorText(err)}`));

  const unbind = listen("input", (event) => {
    if (quitting) return;
    const { key, action } = event as { key: string; action: string; delta?: number };
    if (key === "start") {
      if (action === "press") press();
      else if (action === "release") release();
      else if (action === "long" && mode === "play" && phase === "hold" && !tooLong) {
        heldLong = true;
        render();
      }
      return;
    }
    // Holding Back is the firmware's own: it closes the app before a "long" arrives. The app opens on the title.
    if (key === "back") {
      if (action === "short") quit(unbind);
      return;
    }
    if (key === "ok") {
      if (action === "short") {
        if (mode === "title" || mode === "card") begin();
        else hint();
      } else if (action === "long" && mode === "play" && phase !== "cheer") {
        save.streak = 0;
        if (save.level >= MIX_LEVEL && save.pace > basePace()) save.pace = pace() - 1;
        dirty = true;
        newWord();
      }
      return;
    }
    if (key === "encoder" && mode === "title") {
      const delta = (event as { delta?: number }).delta ?? 0;
      const next = Math.max(1, Math.min(highest(), save.level + (delta > 0 ? 1 : -1)));
      if (next !== save.level) {
        save.level = next;
        bag = [];
        dirty = true;
        play("tick");
        render();
      }
    }
  });
}

main();
