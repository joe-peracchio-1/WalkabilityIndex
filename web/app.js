// Page controls: tabs, search, score toggle, detail panel and metro profile.
import {
  CATEGORIES, blockGroupHtml, countyHtml, escapeHtml, metroHtml, nationalHtml, outlineNote,
  placeLabel, searchPlaces, tabFromHash,
} from "./logic.js";

const $ = (id) => document.getElementById(id);
const load = async (name) => {
  const response = await fetch(`data/${name}.json`);
  if (!response.ok) throw new Error(`${name}.json: ${response.status}`);
  return response.json();
};

let map = null;
let places = { rows: [], states: {} };

function showTab() {
  const tab = tabFromHash(location.hash);
  for (const view of document.querySelectorAll("[data-view]")) view.hidden = view.dataset.view !== tab;
  for (const link of document.querySelectorAll("[data-tab]")) {
    if (link.dataset.tab === tab) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (tab === "map") map?.resize();
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", showTab);

function showDetail(html) {
  $("national").hidden = true;
  $("selected").hidden = false;
  $("detail").innerHTML = html;
}

$("back").addEventListener("click", () => {
  $("national").hidden = false;
  $("selected").hidden = true;
  $("search").value = "";
  $("search-note").textContent = "";
  map?.reset();
});

$("legend").innerHTML = CATEGORIES.map((c) => `<li>
  <i style="background:${c.color}"></i><b>${c.short}</b><span>${c.range}</span></li>`).join("");

for (const button of document.querySelectorAll("[data-score]")) {
  button.addEventListener("click", () => {
    for (const other of document.querySelectorAll("[data-score]")) {
      other.setAttribute("aria-pressed", String(other === button));
    }
    $("score-note").textContent = button.dataset.note;
    map?.setScore(button.dataset.score);
  });
}

// Search: a list of buttons under the box; Enter picks the first one.
function renderResults() {
  $("search-note").textContent = "";
  const matches = searchPlaces(places.rows, places.states, $("search").value);
  const empty = !matches.length && $("search").value.trim().length >= 2 && places.rows.length;
  $("results").innerHTML = empty
    ? '<li class="hint">No town or county by that name.</li>'
    : matches.map((row) => `<li><button type="button">${escapeHtml(placeLabel(row))}</button></li>`).join("");
  $("results").querySelectorAll("button").forEach((button, i) =>
    button.addEventListener("click", () => choose(matches[i])));
}

function choose(row) {
  $("search").value = placeLabel(row);
  $("results").innerHTML = "";
  $("search-note").textContent = outlineNote(row);
  map?.show(row);
}

$("search").addEventListener("input", renderResults);
$("search-form").addEventListener("submit", (e) => {
  e.preventDefault();
  $("results").querySelector("button")?.click();
});

const countyName = (id) => places.rows.find((r) => r[0] === "county" && r[5] === id)?.[1] ?? "County";

showTab();

load("national").then((n) => ($("national").innerHTML = nationalHtml(n))).catch(console.error);
load("places").then((data) => {
  places = data;
  renderResults();
}).catch((error) => {
  console.error(error);
  $("search").placeholder = "Search is unavailable";
  $("search").disabled = true;
});
load("metros").then((metros) => {
  const select = $("metro");
  for (const m of metros.slice(0, 100)) select.add(new Option(m.name, m.id));
  select.addEventListener("change", () => {
    const metro = metros.find((m) => m.id === select.value);
    $("metro-detail").innerHTML = metro ? metroHtml(metro) : "";
  });
}).catch(console.error);

import("./map.js").then(async ({ createMap }) => {
  map = await createMap($("map"), {
    onBlockGroup: (p) => showDetail(blockGroupHtml(p)),
    onCounty: (p) => showDetail(countyHtml(p, countyName(p.county))),
  });
}).catch((error) => {
  console.error(error);
  $("map").textContent = "The map could not load in this browser.";
});
