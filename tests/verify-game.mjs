import { readFileSync, existsSync } from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";

const html = readFileSync("index.html", "utf8");
const checks = [];
function check(name, fn) {
  fn();
  checks.push(name);
}

check("all inline JavaScript parses", () => {
  const blocks = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)];
  assert.ok(blocks.length >= 2, "Expected bundled Leaflet and game scripts");
  for (const [, attrs, body] of blocks) {
    if (/\bsrc\s*=/.test(attrs)) continue;
    if (/application\/(?:ld\+)?json/i.test(attrs)) {
      JSON.parse(body);
      continue;
    }
    if (body.trim()) new vm.Script(body, { filename: "index.html inline script" });
  }
});

check("original CARTO basemap is configured", () => {
  assert.match(html, /basemaps\.cartocdn\.com\/rastertiles\//);
  assert.match(html, /dark_all/);
  assert.match(html, /voyager/);
  assert.match(html, /function createCartoLayer/);
  assert.match(html, /tileload/);
  assert.match(html, /tileerror/);
});

check("map startup does not wait for a remote tile probe", () => {
  assert.doesNotMatch(html, /OFF\s*=\s*!\s*\(\s*await\s+probe\s*\(\s*\)\s*\)/);
  assert.match(html, /baseLayer=createCartoLayer\(themeMode\)\.addTo\(map\)/);
});

check("new game preloads the existing map before opening the service window", () => {
  assert.match(html, /function preloadStartMap\\(\\)/);
  assert.match(html, /function openNewGameSetup\\(\\)\\{preloadStartMap\\(\\)/);
  assert.match(html, /id="startSetup" hidden/);
  assert.match(html, /id="starterChoiceGrid"/);
  assert.match(html, /if\\(!map\\)[\\s\\S]*?L\\.map\\("map"/);
});

check("starter flow uses separate service and location windows", () => {
  for (const id of ["startStepService","startStepLocation","startService","startTown","sf","confirmStart","startLocationBack"]) assert.match(html, new RegExp(id));
  assert.match(html, /\\$\\("#startService"\\)\\.addEventListener\\("change"/);
  assert.match(html, /starterWindow\\("location"\\)/);
  assert.match(html, /function buildStartPlaceList\\(/);
  assert.match(html, /function chooseStartLocation\\(/);
  assert.match(html, /function nearestStartingStation\\(/);
  assert.match(html, /Confirm service and location/);
  assert.match(html, /L\\.circleMarker\\(\\[place\\.lat,place\\.lng\\]/);
  assert.doesNotMatch(html, /id="startLocationNext"/);
});

check("starter menu scrolling does not pan the map", () => {
  assert.match(html, /document\\.addEventListener\\("wheel"[\\s\\S]*?e\\.stopPropagation\\(\\)/);
  assert.match(html, /document\\.addEventListener\\("touchmove"[\\s\\S]*?e\\.stopPropagation\\(\\)/);
});

check("MapLibre/OpenFreeMap dependencies are absent", () => {
  assert.doesNotMatch(html, /maplibre|openfreemap/i);
});

check("in-game diagnostics are present", () => {
  assert.match(html, /function runAdminDiagnostics/);
  assert.match(html, /data-admin-diagnostics/);
  assert.match(html, /CARTO tile server/);
  assert.match(html, /Map startup runtime errors/);
});

check("startup failure cleanup is retained", () => {
  assert.match(html, /map=null;begin\.b=0/);
  assert.match(html, /The map could not be started/);
});

for (const path of [
  "data/emergency-services/fire_stations.csv",
  "data/emergency-services/police_stations.csv",
  "data/emergency-services/ambulance_stations.csv",
  "data/emergency-services/hospitals.csv",
  "uk_prison_facilities.json"
]) {
  check("required data file exists: " + path, () => {
    assert.ok(existsSync(path), "Missing " + path);
  });
}

console.log("Emergency Dispatcher verification passed: " + checks.length + " checks.");
for (const name of checks) console.log("PASS " + name);
