export const SOURCES = ["rmi", "ghgrp", "lmop", "waste_atlas", "osm", "llm"];

export const SOURCE_COLORS = {
  rmi: "#c14ea3", // magenta
  ghgrp: "#ffcb00", // solar
  lmop: "#7b76ad", // RMI purple
  waste_atlas: "#f2994a", // amber
  osm: "#45cfcc", // energy teal
  llm: "#529cba", // RMI blue
};

export const SOURCE_LABELS = {
  rmi: "RMI (manual entry)",
  ghgrp: "EPA GHGRP",
  lmop: "EPA LMOP",
  waste_atlas: "Waste Atlas",
  osm: "OpenStreetMap",
  llm: "LLM",
};

export const UNKNOWN_SOURCE_LABEL = "Source unavailable";

/** Neutral border color when no source is specified or recognized. */
export const DEFAULT_FIELD_COLOR = "#d6dde2";
