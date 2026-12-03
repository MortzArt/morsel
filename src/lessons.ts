// Made by tools/make_lessons.py from tools/lessons.json: edit those, not this file.

/** The Morse code of each letter. */
export const MORSE: Record<string, string> = {
  A: ".-",
  B: "-...",
  C: "-.-.",
  D: "-..",
  E: ".",
  F: "..-.",
  G: "--.",
  H: "....",
  I: "..",
  J: ".---",
  K: "-.-",
  L: ".-..",
  M: "--",
  N: "-.",
  O: "---",
  P: ".--.",
  Q: "--.-",
  R: ".-.",
  S: "...",
  T: "-",
  U: "..-",
  V: "...-",
  W: ".--",
  X: "-..-",
  Y: "-.--",
  Z: "--..",
};

/** The order letters are taught in; also the order of the `known` digits that are saved. */
export const ORDER = "ETANIMSORDUGKWHLPBCFVYJQXZ";

/** Levels 1 to 9: the letters each adds and its words. Level 10 is every word. */
export const LEVELS: { new: string; words: string[] }[] = [
  { new: "ETAN", words: "AT AN ANT TAN TEN NET EAT TEA ATE NEAT TENT TEEN".split(" ") },
  { new: "IM", words: "IT IN ME AM AIM MAN MEN MAT MET TIN TIE INN TIME MINT MEAT TEAM MEET NAME MAIN MINE NINE ITEM MEAN".split(" ") },
  { new: "SO", words: "SO NO ON TO SIT SET SEA SEE SON ONE TOE TOO SOON NOSE NOTE STEM MOST MIST MOON NOON SEAT EAST SOME ATOM OMEN TOES STONE NOTES ONION TOAST".split(" ") },
  { new: "RDU", words: "RED RUN SUN DOT AND END ADD ODD OUR OUT USE DUE DAD MUD NUT RAT ART EAR ARM ROD DEAR READ ROAD RAIN TREE STAR DUST MUST DRUM TRAIN STORM ROUND SOUND UNDER DREAM RADIO MOUSE".split(" ") },
  { new: "GKW", words: "GO WE EGG DOG DIG GUM KID KIT INK OAK WIN WET WAG TWO NOW OWN KING KITE WING WIND WORM WOOD GOOD GAME GOAT SKIN TASK WAIT WEEK WORD SNOW GROW TIGER WATER GREEN DRINK GIANT SWING WAGON".split(" ") },
  { new: "HLP", words: "HI UP HAT HEN HOP HUG HOT PIG PEN PAN PIE PET LEG LIP LOG OWL HELP HOME HAND HOPE LAMP LION LAKE MILK PLAN POND PINK SHIP STOP HELLO APPLE HORSE HOTEL LEMON PANDA PEARL PLANT SLEEP SMILE WHALE".split(" ") },
  { new: "BCF", words: "BE BAT BED BEE BUG BUS CAT CAB CAR COW CUP FAN FIG FOG FUN CUB BALL BEAR BIRD BLUE BOAT BOOK CAKE COLD CRAB FISH FROG FARM FIRE FOOD CLUB LEAF BREAD BEACH CLOUD COMET FRESH FRUIT CABIN".split(" ") },
  { new: "VYJ", words: "MY BY YES YOU JOY JAM JET JOB JOG VAN VET DAY KEY SKY TOY BOY FLY JUMP JOKE JUNE JULY VERY VOTE VINE LOVE FIVE GIVE WAVE YARN YOGA BABY JOLLY JUICE HAPPY VOICE YOUNG FUNNY".split(" ") },
  { new: "QXZ", words: "FOX BOX SIX MIX WAX ZOO ZIP ZAP QUIZ ZERO ZONE ZOOM JAZZ NEXT TAXI EXIT QUIT COZY LAZY MAZE SIZE FIZZ QUIET QUEEN QUICK QUILT ZEBRA PIZZA EXTRA PIXEL SIXTY PRIZE".split(" ") },
];

export const MIX_LEVEL = 10;
/** Clean words that finish a level. */
export const LEVEL_GOAL = 5;
/** A hold this long or longer is no mark. */
export const HOLD_MAX_MS = 2000;

/** Px from one capital to the next in the firmware's bold font. */
export const BOLD_ADVANCE: Record<string, number> = { A: 7, B: 7, C: 7, D: 7, E: 6, F: 6, G: 7, H: 7, I: 5, J: 6, K: 7, L: 6, M: 10, N: 8, O: 7, P: 7, Q: 7, R: 7, S: 7, T: 7, U: 7, V: 8, W: 11, X: 7, Y: 7, Z: 7 };

export type Speed = { key: string; unit: number; dash: number; gap: number };
export const SPEEDS: Record<string, Speed> = {
  slow: { key: "s", unit: 200, dash: 400, gap: 1200 },
  normal: { key: "n", unit: 140, dash: 280, gap: 880 },
  fast: { key: "f", unit: 100, dash: 200, gap: 600 },
};
