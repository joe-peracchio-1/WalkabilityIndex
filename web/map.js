// The MapLibre map. Everything else on the page works without it.
import { Map, NavigationControl, addProtocol } from "./vendor/maplibre-gl.mjs";
import { CATEGORIES, FLAG_COLOR, insertionPoints } from "./logic.js";

// Counties below this zoom, block groups from it. Zoomed out, block groups are unreadable and
// their tiles drop the dense urban cores first.
const HANDOFF = 7;
const LOWER_48 = [[-125, 24.4], [-66.8, 49.5]];

const fillColor = (field) => [
  "case", ["==", ["to-number", ["get", "flag"], 0], 1], FLAG_COLOR,
  ["step", ["get", field], CATEGORIES[0].color,
    ...CATEGORIES.slice(1).flatMap((c) => [c.min, c.color])],
];

// Streets, water and place names. Free and keyless; without it the colored map still works.
const BASEMAP = "https://tiles.openfreemap.org/styles/positron";
const BLANK = { version: 8, sources: {}, layers: [] };

async function basemapStyle() {
  try {
    const response = await fetch(BASEMAP, { signal: AbortSignal.timeout(5000) });
    if (response.ok) return await response.json();
  } catch (error) {
    console.warn("No basemap:", error);
  }
  return BLANK;
}

const tiles = (name) => "pmtiles://" + new URL(`data/${name}.pmtiles`, location.href).href;

export async function createMap(element, { onBlockGroup, onCounty }) {
  const style = await basemapStyle();
  addProtocol("pmtiles", new pmtiles.Protocol().tile);
  const map = new Map({
    container: element,
    style,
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
  let selected = null;
  // "style.load" rather than "load": our layers should not wait for the basemap's tiles
  map.once("style.load", () => {
    const { fillBefore, lineBefore, water, buildings } = insertionPoints(map.getStyle().layers);
    map.addSource("county", { type: "vector", url: tiles("counties") });
    map.addSource("bg", { type: "vector", url: tiles("block_groups") });
    map.addSource("place", { type: "vector", url: tiles("places") });
    const county = { source: "county", "source-layer": "county" };
    const bg = { source: "bg", "source-layer": "bg" };
    const fill = (layer) => map.addLayer(layer, fillBefore);
    const line = (layer) => map.addLayer(layer, lineBefore);
    fill({ id: "county-fill", type: "fill", ...county, maxzoom: HANDOFF,
      paint: { "fill-color": fillColor(field), "fill-opacity": 0.85 } });
    fill({ id: "county-line", type: "line", ...county, maxzoom: HANDOFF,
      paint: { "line-color": "#ffffff", "line-width": 0.4, "line-opacity": 0.7 } });
    fill({ id: "bg-fill", type: "fill", ...bg, minzoom: HANDOFF,
      paint: { "fill-color": fillColor(field), "fill-opacity": 0.78 } });
    fill({ id: "bg-line", type: "line", ...bg, minzoom: 9,
      paint: { "line-color": "#ffffff", "line-width": 0.6 } });
    if (water) map.moveLayer(water, fillBefore);
    if (buildings) map.moveLayer(buildings, "county-fill");
    line({ id: "bg-pick", type: "line", ...bg,
      filter: ["==", ["get", "id"], ""], paint: { "line-color": "#c2410c", "line-width": 3 } });
    // a white casing under a dark line stays visible on every fill color
    for (const [name, source, key] of [["place", "place", "id"], ["county-pick", "county", "county"]]) {
      const shape = { type: "line", source, "source-layer": source, filter: ["==", ["get", key], ""] };
      line({ id: `${name}-casing`, ...shape, paint: { "line-color": "#ffffff", "line-width": 6 } });
      line({ id: `${name}-outline`, ...shape, paint: { "line-color": "#14232e", "line-width": 2.5 } });
    }
    outline(selected);
  });

  function outline(row) {
    selected = row;
    if (!map.getLayer("place-outline")) return;
    const [kind, , , , , id] = row ?? [];
    for (const part of ["casing", "outline"]) {
      map.setFilter(`place-${part}`, ["==", ["get", "id"], kind === "place" ? id : ""]);
      map.setFilter(`county-pick-${part}`, ["==", ["get", "county"], kind === "county" ? id : ""]);
    }
  }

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
  // lets the browser tests wait for the tiles to be drawn and see what was outlined
  map.on("idle", () => {
    const drawn = ["place-outline", "county-pick-outline"].filter((id) => map.getLayer(id));
    element.dataset.outlined = map.queryRenderedFeatures({ layers: drawn }).length > 0;
    element.dataset.ready = "true";
  });

  return {
    setScore(next) {
      field = next;
      for (const id of ["bg-fill", "county-fill"]) {
        if (map.getLayer(id)) map.setPaintProperty(id, "fill-color", fillColor(field));
      }
    },
    // a search result: fit its boundary on screen and outline it
    show(row) {
      const [kind, , , lon, lat, , bounds] = row;
      element.dataset.ready = "false";
      outline(row);
      if (bounds) {
        const [w, s, e, n] = bounds;
        map.fitBounds([[w, s], [e, n]], { padding: 48, maxZoom: 13 });
      } else {
        map.flyTo({ center: [lon, lat], zoom: kind === "county" ? 9 : 11.5 });
      }
    },
    reset() {
      pick("");
      outline(null);
      map.fitBounds(LOWER_48, { padding: 16 });
    },
    resize: () => map.resize(),
  };
}
