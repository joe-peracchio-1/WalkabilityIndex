import { Map, NavigationControl, addProtocol } from "./vendor/maplibre-gl.mjs";

// EPA's published category cut points for the 1-20 score, and one color per category.
const CUTS = [5.75, 10.5, 15.25];
const COLORS = ["#d7191c", "#fdae61", "#a6d96a", "#1a9641"];
const NAMES = ["Least walkable", "Below average", "Above average", "Most walkable"];
const INPUTS = [
  ["D3B", "Street connectivity", "r_conn"],
  ["D4A", "Transit proximity", "r_transit"],
  ["D2B", "Job-type mix", "r_jobmix"],
  ["D2A", "Jobs-housing mix", "r_hhmix"],
];
const LEVERS = { 0: "none: at or above its peers", 1: "Street connectivity", 2: "Transit proximity", 3: "Job-type mix", 4: "Jobs-housing mix" };

// Counties below this zoom, block groups from it. Zoomed out, block groups are unreadable and
// their tiles drop the dense urban cores first.
const HANDOFF = 7;

const protocol = new pmtiles.Protocol();
addProtocol("pmtiles", protocol.tile);

const map = new Map({
  container: "map",
  style: { version: 8, sources: {}, layers: [] },
  center: [-96, 38.5],
  zoom: 3.7,
  minZoom: 3.5,
  maxZoom: 14,
});
map.addControl(new NavigationControl({ showCompass: false }), "top-right");

const fillColor = (field) => [
  "case", ["==", ["to-number", ["get", "flag"], 0], 1], "#b8bec6",
  ["step", ["get", field], COLORS[0], CUTS[0], COLORS[1], CUTS[1], COLORS[2], CUTS[2], COLORS[3]],
];

map.on("load", () => {
  map.setPadding?.({ left: 340 }); // keep the country clear of the side panel
  map.addSource("county", {
    type: "vector",
    url: "pmtiles://" + new URL("data/counties.pmtiles", location.href).href,
  });
  map.addLayer({ id: "county-fill", type: "fill", source: "county", "source-layer": "county",
    maxzoom: HANDOFF, paint: { "fill-color": fillColor("nwi"), "fill-opacity": 0.85 } });
  map.addLayer({ id: "county-line", type: "line", source: "county", "source-layer": "county",
    maxzoom: HANDOFF, paint: { "line-color": "#ffffff", "line-width": 0.3, "line-opacity": 0.6 } });
  map.addSource("bg", {
    type: "vector",
    url: "pmtiles://" + new URL("data/block_groups.pmtiles", location.href).href,
  });
  map.addLayer({ id: "bg-fill", type: "fill", source: "bg", "source-layer": "bg", minzoom: HANDOFF,
    paint: { "fill-color": fillColor("nwi"), "fill-opacity": 0.85 } });
  map.addLayer({ id: "bg-line", type: "line", source: "bg", "source-layer": "bg", minzoom: 9,
    paint: { "line-color": "#ffffff", "line-width": 0.4, "line-opacity": 0.6 } });
  map.addLayer({ id: "bg-pick", type: "line", source: "bg", "source-layer": "bg",
    filter: ["==", ["get", "id"], ""], paint: { "line-color": "#111", "line-width": 2 } });
});

document.getElementById("legend").innerHTML = NAMES.map(
  (n, i) => `<div style="background:${COLORS[i]}">${n}</div>`).join("");

document.getElementById("measure").addEventListener("change", (e) => {
  for (const id of ["bg-fill", "county-fill"]) map.setPaintProperty(id, "fill-color", fillColor(e.target.value));
});

map.on("click", "county-fill", (e) => {
  const p = e.features[0].properties;
  document.getElementById("detail").innerHTML = `
    <div class="big">${p.nwi.toFixed(1)} <small>/ 20</small></div>
    <div>${p.state} county ${p.county.slice(2)} &middot; ${p.pop.toLocaleString()} people</div>
    <div>Core score (no transit): ${p.core.toFixed(1)} &middot; ${(p.transit * 100).toFixed(0)}% have transit data</div>
    <p class="hint">Population-weighted county average. Zoom in for block groups.</p>`;
});
map.on("mouseenter", "county-fill", () => (map.getCanvas().style.cursor = "pointer"));
map.on("mouseleave", "county-fill", () => (map.getCanvas().style.cursor = ""));

const bar = (name, rank) => `<div class="row"><span class="name">${name}</span>
  <span class="bar"><i style="width:${(rank / 20) * 100}%"></i></span><span class="val">${rank}/20</span></div>`;

map.on("click", "bg-fill", (e) => {
  const p = e.features[0].properties;
  map.setFilter("bg-pick", ["==", ["get", "id"], p.id]);
  document.getElementById("detail").innerHTML = `
    <div class="big">${p.nwi.toFixed(1)} <small>/ 20</small></div>
    <div>Block group ${p.id} &middot; ${p.pop.toLocaleString()} people</div>
    <div>Core score (no transit): ${p.core.toFixed(1)}${p.transit ? "" : " &middot; no transit data"}</div>
    ${p.flag ? '<div class="warn">Zero intersection density in a dense area: likely a street-data gap, so treat the connectivity score with caution.</div>' : ""}
    ${INPUTS.map(([, name, field]) => bar(name, p[field])).join("")}
    <p class="hint">Biggest lever against a perfect score: ${LEVERS[p.lever]}.<br>
    Furthest behind similar nearby places: ${LEVERS[p.peer_lever]}.</p>`;
});
map.on("mouseenter", "bg-fill", () => (map.getCanvas().style.cursor = "pointer"));
map.on("mouseleave", "bg-fill", () => (map.getCanvas().style.cursor = ""));

fetch("data/metros.json").then((r) => r.json()).then((metros) => {
  const sel = document.getElementById("metro");
  const byId = Object.fromEntries(metros.map((m) => [m.id, m]));
  metros.slice(0, 100).forEach((m) =>
    sel.insertAdjacentHTML("beforeend", `<option value="${m.id}">${m.name}</option>`));
  sel.addEventListener("change", () => {
    const m = byId[sel.value];
    document.getElementById("metro-detail").innerHTML = m ? `
      <p class="hint">${m.pop.toLocaleString()} people &middot; average score ${m.nwi.toFixed(1)}
        &middot; ${(m.transit * 100).toFixed(0)}% have transit data</p>
      <div class="row head"><span class="name"></span><span class="bar"></span>
        <span class="val" title="Index points still available against a perfect score">Room</span>
        <span class="val" title="Index points behind similar places in the same metro">Behind</span></div>
      ${INPUTS.map(([k, name]) => `<div class="row"><span class="name">${name}</span>
        <span class="bar"><i style="width:${Math.min(100, (m["gap_" + k] / 6.5) * 100)}%"></i></span>
        <span class="val">${m["gap_" + k].toFixed(1)}</span>
        <span class="val">${m["lag_" + k].toFixed(2)}</span></div>`).join("")}` : "";
  });
});
