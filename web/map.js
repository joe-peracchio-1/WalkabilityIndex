// The MapLibre map. Everything else on the page works without it.
import { Map, NavigationControl, addProtocol } from "./vendor/maplibre-gl.mjs";
import { CATEGORIES, FLAG_COLOR } from "./logic.js";

// Counties below this zoom, block groups from it. Zoomed out, block groups are unreadable and
// their tiles drop the dense urban cores first.
const HANDOFF = 7;
const LOWER_48 = [[-125, 24.4], [-66.8, 49.5]];

const fillColor = (field) => [
  "case", ["==", ["to-number", ["get", "flag"], 0], 1], FLAG_COLOR,
  ["step", ["get", field], CATEGORIES[0].color,
    ...CATEGORIES.slice(1).flatMap((c) => [c.min, c.color])],
];

const tiles = (name) => "pmtiles://" + new URL(`data/${name}.pmtiles`, location.href).href;

export function createMap(element, { onBlockGroup, onCounty }) {
  addProtocol("pmtiles", new pmtiles.Protocol().tile);
  const map = new Map({
    container: element,
    style: { version: 8, sources: {}, layers: [] },
    bounds: LOWER_48,
    fitBoundsOptions: { padding: 16 },
    minZoom: 1.5,
    maxZoom: 14,
    attributionControl: {
      compact: true,
      customAttribution:
        '<a href="https://www.epa.gov/smartgrowth/smart-location-mapping">Data: EPA</a>',
    },
  });
  map.addControl(new NavigationControl({ showCompass: false }), "top-right");

  let field = "nwi";
  map.on("load", () => {
    map.addSource("county", { type: "vector", url: tiles("counties") });
    map.addSource("bg", { type: "vector", url: tiles("block_groups") });
    const county = { source: "county", "source-layer": "county", maxzoom: HANDOFF };
    const bg = { source: "bg", "source-layer": "bg" };
    map.addLayer({ id: "county-fill", type: "fill", ...county,
      paint: { "fill-color": fillColor(field), "fill-opacity": 0.9 } });
    map.addLayer({ id: "county-line", type: "line", ...county,
      paint: { "line-color": "#ffffff", "line-width": 0.4, "line-opacity": 0.7 } });
    map.addLayer({ id: "bg-fill", type: "fill", ...bg, minzoom: HANDOFF,
      paint: { "fill-color": fillColor(field), "fill-opacity": 0.9 } });
    map.addLayer({ id: "bg-line", type: "line", ...bg, minzoom: 9,
      paint: { "line-color": "#ffffff", "line-width": 0.4, "line-opacity": 0.7 } });
    map.addLayer({ id: "bg-pick", type: "line", ...bg,
      filter: ["==", ["get", "id"], ""], paint: { "line-color": "#c2410c", "line-width": 3 } });
  });

  const pick = (id) => map.getLayer("bg-pick") &&
    map.setFilter("bg-pick", ["==", ["get", "id"], id]);
  map.on("click", "bg-fill", (e) => {
    pick(e.features[0].properties.id);
    onBlockGroup(e.features[0].properties);
  });
  map.on("click", "county-fill", (e) => onCounty(e.features[0].properties));
  for (const layer of ["bg-fill", "county-fill"]) {
    map.on("mouseenter", layer, () => (map.getCanvas().style.cursor = "pointer"));
    map.on("mouseleave", layer, () => (map.getCanvas().style.cursor = ""));
  }
  // lets the browser tests wait for the tiles to be drawn
  map.on("idle", () => (element.dataset.ready = "true"));

  return {
    setScore(next) {
      field = next;
      for (const id of ["bg-fill", "county-fill"]) {
        if (map.getLayer(id)) map.setPaintProperty(id, "fill-color", fillColor(field));
      }
    },
    goTo(lon, lat, zoom) {
      element.dataset.ready = "false";
      map.flyTo({ center: [lon, lat], zoom });
    },
    reset() {
      pick("");
      map.fitBounds(LOWER_48, { padding: 16 });
    },
    resize: () => map.resize(),
    center: () => map.getCenter(),
  };
}
