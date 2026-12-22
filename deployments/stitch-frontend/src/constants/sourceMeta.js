export const SOURCES = ["rmi", "wm", "ccr", "bc", "alb", "nor", "gem", "llm"];

export const SOURCE_COLORS = {
  gem: "#45cfcc", // energy teal
  wm: "#7b76ad", // RMI purple
  ccr: "#f2994a", // amber
  alb: "#eb5757", // red
  bc: "#27ae60", // green
  nor: "#c14ea3", // magenta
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
  // US state and Brazil sources, unused until they are added to SOURCES.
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
  bra: "BR",
};

export const UNKNOWN_SOURCE_ABBREVIATION = "?";

/** Neutral border color when no source is specified or recognized. */
export const DEFAULT_FIELD_COLOR = "#d6dde2";
