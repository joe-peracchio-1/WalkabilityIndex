// Pure functions: no DOM and no map, so they can be tested on their own (tests/ui).

// EPA's published category cut points for the 1-20 score.
export const CATEGORIES = [
  { name: "Least walkable", short: "Least", range: "1–5.75", color: "#efe3bd", min: -Infinity },
  { name: "Below average", short: "Below avg.", range: "5.75–10.5", color: "#9fcfc0", min: 5.75 },
  { name: "Above average", short: "Above avg.", range: "10.5–15.25", color: "#3f8f9e", min: 10.5 },
  { name: "Most walkable", short: "Most", range: "15.25–20", color: "#173f6b", min: 15.25 },
];
export const FLAG_COLOR = "#b8bec6";

export const INPUTS = [
  { key: "D3B", label: "Street connections", field: "r_conn", action: "better-connected streets" },
  { key: "D4A", label: "Close to transit", field: "r_transit", action: "transit stops closer to home" },
  { key: "D2B", label: "Mix of job types", field: "r_jobmix", action: "a wider mix of jobs nearby" },
  { key: "D2A", label: "Homes near jobs", field: "r_hhmix", action: "a better balance of homes and jobs" },
];

export const TABS = ["map", "why", "methods"];
export const tabFromHash = (hash) => (TABS.includes(hash.slice(1)) ? hash.slice(1) : "map");

export const categoryIndex = (score) => CATEGORIES.findLastIndex((c) => score >= c.min);

export const escapeHtml = (text) =>
  String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const normalize = (text) =>
  text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/\./g, "")
    .replace(/\bsaint\b/g, "st").trim();

// rows: [kind, name, state, lon, lat, id]. "cleveland", "cleveland, tn" and "cleveland, ohio"
// all work. Exact names rank first, then prefixes; the file order (largest first) breaks ties.
export function searchPlaces(rows, states, query, limit = 8) {
  const [name, state = ""] = query.split(",").map(normalize);
  if (name.length < 2) return [];
  const exact = [];
  const prefix = [];
  for (const row of rows) {
    const [, rowName, abbr] = row;
    const candidate = normalize(rowName);
    if (!candidate.startsWith(name)) continue;
    if (state && !abbr.toLowerCase().startsWith(state) && !normalize(states[abbr] ?? "").startsWith(state)) continue;
    (candidate === name || candidate === `${name} county` ? exact : prefix).push(row);
  }
  return [...exact, ...prefix].slice(0, limit);
}

export const placeLabel = ([kind, name, state]) =>
  `${name}, ${state}${kind === "county" ? " (county)" : ""}`;

// Where our layers go in the basemap. Fills sit under its rivers (and the water polygons are
// moved above them, since block groups include water); outlines sit under its labels.
export function insertionPoints(layers) {
  const label = layers.find((l) => l.type === "symbol")?.id;
  const has = (id) => layers.some((l) => l.id === id);
  return {
    fillBefore: has("waterway") ? "waterway" : label,
    lineBefore: label,
    water: has("water") ? "water" : undefined,
    // footprints drawn over the colors speckle them, so they go underneath
    buildings: has("building") ? "building" : undefined,
  };
}

export function outlineNote([kind, name, , , , , bounds]) {
  if (!bounds) return "";
  const what = kind === "county" ? name : `the town of ${name}`;
  return `The dark line is the boundary of ${what} (Census, 2019). Neighborhoods can cross it.`;
}

const bar = (label, share, value) => `<div class="row"><span class="name">${label}</span>
  <span class="bar"><i style="width:${Math.min(100, Math.max(0, share * 100))}%"></i></span>
  <span class="val">${value}</span></div>`;

const scoreLine = (score) => `<div class="score"><span class="big">${score.toFixed(1)}</span>
  <span>out of 20 · ${CATEGORIES[categoryIndex(score)].name.toLowerCase()}</span></div>`;

export function nationalHtml({ pct_below_average }) {
  return `<div class="score"><span class="big">${Math.round(pct_below_average * 100)}%</span>
    <span>of Americans live somewhere that scores below average for walkability</span></div>
    <p class="hint">Search for your town, or click the map, to see what helps or holds back a neighborhood.</p>`;
}

export function blockGroupHtml(p) {
  const behind = INPUTS[p.peer_lever - 1];
  const lever = INPUTS[p.lever - 1];
  const opportunity = behind
    ? `<b>Biggest opportunity:</b> ${behind.action}. This is where it trails similar places nearby the most.`
    : lever
      ? `It keeps up with similar places nearby. The most room to grow is ${lever.action}.`
      : "It has the top rank on every measure.";
  return `<p class="hint">Neighborhood (block group ${escapeHtml(p.id)}) · ${p.pop.toLocaleString("en-US")} people</p>
    ${scoreLine(p.nwi)}
    <p class="hint">Without transit: ${p.core.toFixed(1)}${p.transit ? "" : " · no transit data here"}</p>
    ${p.flag ? '<div class="warn">This dense area reports zero street intersections, which is likely a data gap. Treat its street score with caution.</div>' : ""}
    ${INPUTS.map((i) => bar(i.label, p[i.field] / 20, `${p[i.field]}/20`)).join("")}
    <div class="callout">${opportunity}</div>`;
}

export function countyHtml(p, name) {
  return `<p class="hint">${escapeHtml(name)}, ${escapeHtml(p.state)} · ${p.pop.toLocaleString("en-US")} people</p>
    ${scoreLine(p.nwi)}
    <p class="hint">Without transit: ${p.core.toFixed(1)} · ${Math.round(p.transit * 100)}% have transit data</p>
    <p class="hint">This is an average across the county. Zoom in to see neighborhoods.</p>`;
}

export function metroHtml(m) {
  return `<p class="hint">${m.pop.toLocaleString("en-US")} people · average score ${m.nwi.toFixed(1)}
    · ${Math.round(m.transit * 100)}% have transit data</p>
    <p class="hint">Points each measure could still add, out of 20:</p>
    ${INPUTS.map((i) => bar(i.label, m[`gap_${i.key}`] / 6.5, m[`gap_${i.key}`].toFixed(1))).join("")}`;
}
