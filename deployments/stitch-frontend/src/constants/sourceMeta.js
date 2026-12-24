export const SOURCES = [
  "rmi",
  "wm",
  "ccr",
  "bc",
  "alb",
  "nor",
  "tx",
  "la",
  "wy",
  "co",
  "nd",
  "nm",
  "ca",
  "ak",
  "pa",
  "oh",
  "ut",
  "ok",
  "wv",
  "boem",
  "bra",
  "irq",
  "nga",
  "gem",
  "llm",
];

export const SOURCE_COLORS = {
  gem: "#45cfcc", // energy teal
  wm: "#7b76ad", // RMI purple
  ccr: "#f2994a", // amber
  alb: "#eb5757", // red
  bc: "#27ae60", // green
  nor: "#c14ea3", // magenta
  tx: "#9b51e0", // violet
  la: "#2d9cdb", // sky blue
  wy: "#a0522d", // sienna
  co: "#6fcf97", // light green
  nd: "#556b2f", // olive
  nm: "#b8860b", // dark goldenrod
  ca: "#0e7c86", // deep teal
  ak: "#708090", // slate
  pa: "#8e4585", // plum
  oh: "#7b3f00", // chocolate
  ut: "#f78fb3", // pink
  ok: "#a8c256", // lime
  wv: "#3d405b", // charcoal
  boem: "#0047ff", // cobalt
  bra: "#1f3a93", // navy
  irq: "#d2b48c", // tan
  nga: "#145a32", // forest green
  rmi: "#ffcb00", // solar
  llm: "#529cba", // RMI blue
};

export const SOURCE_LABELS = {
  llm: "LLM",
  gem: "GEM",
  wm: "Woodmac",
  ccr: "C&C Reservoirs",
  alb: "Alberta Energy Regulator",
  bc: "BC Energy Regulator",
  nor: "Norwegian Offshore Directorate",
  tx: "Texas Railroad Commission",
  la: "Louisiana SONRIS",
  wy: "Wyoming State Geological Survey",
  co: "Colorado ECMC",
  nd: "North Dakota DMR",
  nm: "New Mexico OCD",
  ca: "California CalGEM",
  ak: "Alaska AOGCC",
  pa: "Pennsylvania DCNR/DEP",
  oh: "Ohio ODNR",
  ut: "Utah DOGM",
  ok: "Oklahoma OGS/OCC",
  wv: "West Virginia WVGES",
  boem: "US Gulf BOEM/BSEE",
  bra: "Brazil ANP",
  irq: "Iraq EITI",
  nga: "Nigeria (Rexer 2025)",
  rmi: "RMI",
};

export const UNKNOWN_SOURCE_LABEL = "Source unavailable";

/** Short names for tight spaces. Pair them with the full label. */
export const SOURCE_ABBREVIATIONS = {
  rmi: "RMI",
  wm: "WM",
  ccr: "CCR",
  bc: "BC",
  alb: "AB",
  nor: "NOR",
  gem: "GEM",
  llm: "LLM",
  tx: "TX",
  la: "LA",
  wy: "WY",
  co: "CO",
  nd: "ND",
  nm: "NM",
  ca: "CA",
  ak: "AK",
  pa: "PA",
  oh: "OH",
  ut: "UT",
  ok: "OK",
  wv: "WV",
  boem: "OCS",
  bra: "BR",
  irq: "IRQ",
  nga: "NGA",
};

export const UNKNOWN_SOURCE_ABBREVIATION = "?";

/** Neutral border color when no source is specified or recognized. */
export const DEFAULT_FIELD_COLOR = "#d6dde2";
