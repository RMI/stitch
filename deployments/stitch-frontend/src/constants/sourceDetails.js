// What stitch-og-utils knows about the data it prepares, by source. Stitch
// doesn't store any of this, so update it here when a source is re-imported.
//
// - lastUpdated: the newest date in the publisher's files, or in their records
//   where the files have none, when we collected them. Not when a website or map
//   service was rebuilt. Norway has none because its pipeline fetches live data.
// - production: how often the production figures we have collected are reported.
//   Left out for sources with none. The figures are not in Stitch.
export const SOURCE_DETAILS = {
  ak: { lastUpdated: "2026-12-18", production: "monthly" },
  arg: { lastUpdated: "2025-08-01", production: "monthly" },
  aus: {
    lastUpdated: "2026-12-22",
    production: "half-yearly, Queensland only",
  },
  boem: { lastUpdated: "2026-12-23", production: "monthly" },
  bra: { lastUpdated: "2026-11-18", production: "monthly" },
  ca: { lastUpdated: "2026-10-25" },
  co: { lastUpdated: "2026-12-20", production: "monthly" },
  col: { lastUpdated: "2026-06-02", production: "monthly" },
  eia: { lastUpdated: "2008-07-15" },
  eiti: { lastUpdated: "2025-12-30", production: "yearly" },
  fl: { lastUpdated: "2026-12-07", production: "monthly" },
  gbr: { lastUpdated: "2026-12-25", production: "monthly" },
  irq: { lastUpdated: "2026-11-26", production: "yearly" },
  ita: { lastUpdated: "2026-12-07", production: "monthly" },
  kaz: { lastUpdated: "2024-12-06" },
  ks: { lastUpdated: "2026-12-24", production: "yearly" },
  la: { lastUpdated: "2026-12-19", production: "1977–2014 total only" },
  mb: { lastUpdated: "2026-12-07", production: "monthly" },
  mex: { lastUpdated: "2025-02-28", production: "monthly" },
  mi: { lastUpdated: "2026-12-24", production: "monthly" },
  mt: { lastUpdated: "2026-12-15", production: "monthly" },
  natc: { lastUpdated: "2015-10-30" },
  nd: { lastUpdated: "2026-12-20", production: "monthly" },
  nga: { lastUpdated: "2025-01-27", production: "yearly" },
  nm: { lastUpdated: "2026-12-19", production: "monthly" },
  nor: { production: "monthly" },
  ny: { lastUpdated: "2026-12-24", production: "yearly" },
  oh: { lastUpdated: "2026-12-21", production: "yearly" },
  ok: { lastUpdated: "2026-12-23" },
  ont: { lastUpdated: "2026-10-20" },
  pa: { lastUpdated: "2026-12-17", production: "monthly" },
  sk: { lastUpdated: "2026-12-23", production: "monthly" },
  tx: { lastUpdated: "2026-12-20", production: "monthly" },
  usgs: { lastUpdated: "2026-03-25" },
  ut: { lastUpdated: "2026-12-22", production: "monthly" },
  wv: { lastUpdated: "2026-08-05", production: "monthly" },
  wy: { lastUpdated: "2025-03-25" },
};
