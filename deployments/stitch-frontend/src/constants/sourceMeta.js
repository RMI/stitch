export const SOURCES = [
  "rmi",
  "wm",
  "ccr",
  "bc",
  "alb",
  "sk",
  "mb",
  "ont",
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
  "mt",
  "mi",
  "ks",
  "ny",
  "fl",
  "boem",
  "bra",
  "mex",
  "kaz",
  "irq",
  "nga",
  "col",
  "gbr",
  "aus",
  "ita",
  "arg",
  "eiti",
  "rus",
  "usgs",
  "natc",
  "eia",
  "gem",
  "aapg",
  "cia",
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
  mex: "#800020", // maroon
  sk: "#c5b3f0", // lavender
  kaz: "#111111", // black
  mb: "#ff1493", // hot pink
  usgs: "#00c800", // bright green
  mt: "#ff0000", // bright red
  natc: "#ff00ff", // fuchsia
  eia: "#bbee00", // yellow-green
  mi: "#0088ff", // azure
  ks: "#dd5511", // burnt orange
  ny: "#9900ff", // vivid violet
  fl: "#cc0055", // raspberry
  ont: "#660077", // deep purple
  col: "#448800", // leaf green
  gbr: "#0022aa", // royal blue
  aus: "#ff66ee", // orchid
  ita: "#ff0044", // scarlet
  arg: "#aa88ee", // soft purple
  eiti: "#442200", // dark brown
  rus: "#550033", // dark wine
  aapg: "#996666", // dusty rose
  cia: "#110033", // midnight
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
  mex: "Mexico CNH",
  sk: "Saskatchewan pools",
  kaz: "Kazakhstan e-Qazyna",
  mb: "Manitoba",
  usgs: "USGS Minerals Yearbook",
  mt: "Montana MBOGC",
  natc: "NATCARB atlas",
  eia: "EIA field outlines",
  mi: "Michigan EGLE",
  ks: "Kansas KGS",
  ny: "New York DEC",
  fl: "Florida DEP",
  ont: "Ontario LIO",
  col: "Colombia ANH",
  gbr: "UK NSTA",
  aus: "Australia (WA, Qld, Vic)",
  ita: "Italy UNMIG",
  arg: "Argentina Energy Secretariat",
  eiti: "EITI Gabon, Congo, Chad",
  rus: "Russia state register",
  aapg: "AAPG giant fields",
  cia: "CIA Middle East map",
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
  mex: "MEX",
  sk: "SK",
  kaz: "KAZ",
  mb: "MB",
  usgs: "USG",
  mt: "MT",
  natc: "NAT",
  eia: "EIA",
  mi: "MI",
  ks: "KS",
  ny: "NY",
  fl: "FL",
  ont: "ON",
  col: "COL",
  gbr: "GBR",
  aus: "AUS",
  ita: "ITA",
  arg: "ARG",
  eiti: "EIT",
  rus: "RUS",
  aapg: "AAP",
  cia: "CIA",
};

export const UNKNOWN_SOURCE_ABBREVIATION = "?";

/** Neutral border color when no source is specified or recognized. */
export const DEFAULT_FIELD_COLOR = "#d6dde2";
