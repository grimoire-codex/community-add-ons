import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { normalizeUrl } from "../scripts/api.js";
import { extensionOf, fileStem, isSupported } from "../scripts/files.js";
import { buildLights, buildWalls, planScene, sceneData } from "../scripts/scene.js";

const P = (x, y) => ({ x, y });
const authoring = (data, grid = {}) => ({
  pixel_width: 1400,
  grid: { width: 20, height: 14, cell_px: 70, source: "computed", ...grid },
  data,
});

test("the manifest's download matches its version and folder", () => {
  const manifest = JSON.parse(readFileSync(new URL("../module.json", import.meta.url)));
  const tag = `${manifest.id}-v${manifest.version}`;
  assert.ok(manifest.download.endsWith(`/releases/download/${tag}/${manifest.id}.zip`));
  assert.ok(manifest.manifest.endsWith(`/integrations/${manifest.id}/module.json`));
});

test("server addresses are cleaned up, and only http(s) is accepted", () => {
  assert.equal(normalizeUrl(" https://g.example.com/ "), "https://g.example.com");
  assert.equal(normalizeUrl("http://host:9481/grimoire/api/"), "http://host:9481/grimoire");
  assert.throws(() => normalizeUrl("g.example.com"), { code: "BadUrl" });
  assert.throws(() => normalizeUrl("javascript:alert(1)"), { code: "BadUrl" });
});

test("a stored file's name changes when the library file does", () => {
  const item = { id: "a8a486e9-2b99-4b55", filename: "Forêt & Camp.png", file_size: 100 };
  assert.equal(fileStem(item), "fore-t-camp-a8a486e92b99-2s");
  assert.notEqual(fileStem(item), fileStem({ ...item, file_size: 101 }));
  assert.notEqual(fileStem(item, "p1"), fileStem(item, "p2"));
});

test("audiobooks get a name Foundry accepts", () => {
  assert.equal(extensionOf("Tale.M4B"), "m4a");
  assert.equal(isSupported("map.tiff"), false);
});

test("walls line up with the grid when the image's grid is offset", () => {
  const doc = { pixels_per_grid: 70, grid_offset: P(21, 84), line_of_sight: [[P(0, 0), P(10, 0)]] };
  const plan = planScene({ width: 1400, height: 980, authoring: authoring(doc) });
  assert.deepEqual(plan.shift, { x: 21, y: 14 });
  // Foundry's own formula: the padding, less the shift.
  const dimensions = { sceneX: 350 - plan.shift.x, sceneY: 280 - plan.shift.y, distance: 5 };
  const [wall] = buildWalls(doc, plan, dimensions);
  assert.deepEqual(wall.c, [350, 350, 1050, 350]);
  assert.ok(wall.c.every((value) => value % plan.size === 0));
});

test("a smaller render of the map keeps its geometry in place", () => {
  const doc = { pixels_per_grid: 70, grid_offset: P(14, 0) };
  const plan = planScene({ width: 700, height: 490, authoring: authoring(doc) });
  // 35px squares are too small for Foundry, so the scene is drawn at double size.
  assert.deepEqual([plan.size, plan.width, plan.height, plan.shift.x], [70, 1400, 980, 14]);
});

test("fractional squares are scaled to whole pixels", () => {
  const plan = planScene({ width: 1400, height: 980, authoring: authoring(null, { cell_px: 70.4 }) });
  assert.equal(plan.size, 70);
  assert.equal(plan.width, Math.round((1400 * 70) / 70.4));
});

test("PDFs take their grid from the number of squares, and unknown grids a default", () => {
  const grid = { width: 10, height: 7, cell_px: 140 };
  const pdf = (source) => ({ pixel_width: null, grid: { ...grid, source }, data: null });
  assert.equal(planScene({ width: 3000, height: 2100, authoring: pdf("filename") }).size, 300);
  assert.equal(planScene({ width: 3000, height: 2100, authoring: pdf("default") }).size, 100);
});

test("doors open, windows are see-through, and furniture hides only what is behind it", () => {
  const doc = {
    objects_line_of_sight: [[P(0, 0), P(1, 0), P(1, 0)]],
    portals: [
      { bounds: [P(1, 1), P(2, 1)], closed: true },
      { bounds: [P(3, 1), P(4, 1)], closed: false },
    ],
  };
  const plan = planScene({ width: 1400, height: 980, authoring: authoring(doc) });
  const walls = buildWalls(doc, plan, { sceneX: 0, sceneY: 0 });
  assert.equal(walls.length, 3, "a wall with no length is dropped");
  assert.deepEqual(walls.map((wall) => wall.sight), [10, 20, 0]);
  assert.deepEqual(walls.map((wall) => wall.door), [undefined, 1, undefined]);
});

test("lights use the scene's distance, and lose their tint on baked maps", () => {
  const light = { position: P(1, 1), range: 4, intensity: 1, color: "80eccd8b", shadows: false };
  const plan = planScene({ width: 1400, height: 980, authoring: authoring(null) });
  const build = (environment) =>
    buildLights({ lights: [light], environment }, plan, { sceneX: 0, sceneY: 0, distance: 5 })[0];
  const { x, walls, config } = build({});
  assert.deepEqual([x, walls, config.dim, config.color], [70, false, 20, "#eccd8b"]);
  assert.equal(build({ baked_lighting: true }).config.alpha, 0);
});

test("the background is a level from v14 on", () => {
  const plan = planScene({ width: 1400, height: 980, authoring: authoring(null) });
  const build = (generation) => sceneData({ name: "Map", src: "map.webp", plan, generation });
  assert.equal(build(13).background.src, "map.webp");
  assert.equal(build(14).levels[0].background.src, "map.webp");
  assert.equal(build(14).background, undefined);
});
