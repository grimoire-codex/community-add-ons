import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";

import { manifest } from "../manifest.mjs";
import { GrimoireClient, normalizeUrl } from "../src/api.js";
import { LABEL, ensureLink, extendLink, outlasts, publicUrl } from "../src/links.js";
import { centered, mapGrid, mimeOf, tokenGrid } from "../src/placement.js";
import { t } from "../src/strings.js";

const DAY = 24 * 60 * 60 * 1000;
const inDays = (days) => new Date(Date.now() + days * DAY).toISOString();

const authoring = (data = null, grid = {}, pixel_width = 1400) => ({
  pixel_width,
  grid: { width: 20, height: 14, cell_px: 70, source: "computed", ...grid },
  data,
});

/** A client that answers the link routes from memory, and records what was sent. */
function fakeClient(links) {
  const sent = [];
  return {
    url: "https://grimoire.example.com",
    sent,
    async json(path, { method = "GET", body } = {}) {
      if (method === "GET") return links;
      sent.push([method, path, body]);
      return { id: "new", ...body };
    },
  };
}

const link = (extra) => ({
  id: "old",
  state: "active",
  label: LABEL,
  has_password: false,
  variant: null,
  file_url: "http://localhost:9481/api/share/tok/map.png",
  expires_at: null,
  ...extra,
});

test("the manifest's addresses are absolute", () => {
  const { icon, action } = manifest("https://example.com/ext");
  for (const url of [icon, action.icon, action.popover]) {
    assert.ok(url.startsWith("https://example.com/ext/"), url);
  }
});

test("server addresses are cleaned up, and only http(s) is accepted", () => {
  assert.equal(normalizeUrl(" https://g.example.com/ "), "https://g.example.com");
  assert.equal(normalizeUrl("http://host:9481/grimoire/api/"), "http://host:9481/grimoire");
  assert.throws(() => normalizeUrl("g.example.com"), { code: "BadUrl" });
  assert.throws(() => normalizeUrl("javascript:alert(1)"), { code: "BadUrl" });
});

test("a refusal carries Grimoire's own reason", async (context) => {
  const body = { detail: "Share links are turned off on this server" };
  context.mock.method(globalThis, "fetch", async () => Response.json(body, { status: 403 }));
  const client = new GrimoireClient("https://g.example.com", "grim_x");
  await assert.rejects(client.json("/share-links"), { code: "Forbidden", detail: body.detail });
});

test("an item's link is reused, and only ever extended", async () => {
  const reuse = async (existing, days) => {
    const client = fakeClient([existing]);
    const { link: found, created } = await ensureLink(client, "map", "m1", days);
    assert.deepEqual(client.sent, [], "nothing changes until the picture is known to load");
    await extendLink(client, found, days);
    return { created, sent: client.sent };
  };
  assert.deepEqual(await reuse(link(), 7), { created: false, sent: [] });
  assert.deepEqual(await reuse(link({ expires_at: inDays(30) }), 7), { created: false, sent: [] });
  assert.deepEqual(await reuse(link({ expires_at: inDays(2) }), 7), {
    created: false,
    sent: [["PATCH", "/share-links/old", { expires_in_days: 7 }]],
  });
  assert.deepEqual(await reuse(link({ expires_at: inDays(2) }), null), {
    created: false,
    sent: [["PATCH", "/share-links/old", { expires_in_days: null }]],
  });
});

test("links that can't be used, or were made for something else, are left alone", async () => {
  const others = [
    link({ state: "revoked" }),
    link({ label: "For Sam" }),
    link({ has_password: true }),
    link({ variant: "otfbm" }),
    link({ file_url: null }),
  ];
  const client = fakeClient(others);
  assert.equal((await ensureLink(client, "token", "t1", 30)).created, true);
  const body = { resource_type: "token", resource_id: "t1", label: LABEL, expires_in_days: 30 };
  assert.deepEqual(client.sent, [["POST", "/share-links", body]]);
});

test("a link outlasts a day count only if it expires later", () => {
  assert.equal(outlasts(link(), null), true);
  assert.equal(outlasts(link({ expires_at: inDays(400) }), null), false);
  assert.equal(outlasts(link({ expires_at: inDays(6) }), 7), false);
});

test("players load from the address the GM entered, not the server's BASE_URL", () => {
  const url = (server) => publicUrl({ url: server }, link());
  assert.equal(url("https://g.example.com"), "https://g.example.com/api/share/tok/map.png");
  assert.equal(url("https://example.com/grim"), "https://example.com/grim/api/share/tok/map.png");
});

test("a map's grid follows the picture's size and starts at its first corner", () => {
  const data = { pixels_per_grid: 70, grid_offset: { x: 91, y: -14 } };
  const at = (width) => mapGrid({ width, authoring: authoring(data) });
  assert.deepEqual(at(1400), { dpi: 70, offset: { x: 21, y: 56 } });
  assert.deepEqual(at(700), { dpi: 35, offset: { x: 10.5, y: 28 } });
});

test("a grid corrected by hand wins over the one walls were drawn on", () => {
  const map = authoring({ pixels_per_grid: 70 }, { source: "manual", cell_px: 100 });
  assert.equal(mapGrid({ width: 1400, authoring: map }).dpi, 100);
});

test("PDFs take their grid from the number of squares, and unknown grids are guessed", () => {
  const pdf = (source) => authoring(null, { width: 10, source }, null);
  const grid = (source) => mapGrid({ width: 3000, authoring: pdf(source) });
  assert.equal(grid("filename").dpi, 300);
  assert.equal(grid("default").dpi, 140);
  const image = mapGrid({ width: 1400, authoring: authoring(null, { source: "default", cell_px: 140 }) });
  assert.equal(image.dpi, 140);
});

test("a token fills its squares and is held by its middle", () => {
  assert.deepEqual(tokenGrid({ width: 512, height: 256, size: 2 }), {
    dpi: 256,
    offset: { x: 256, y: 128 },
  });
});

test("an image is centred whatever its offset", () => {
  const center = { x: 1000, y: 500 };
  const size = { width: 1400, height: 700 };
  const grid = { dpi: 70, offset: { x: 21, y: 0 } };
  const position = centered({ ...size, grid, sceneDpi: 150, center });
  const scale = 150 / 70;
  // Owlbear puts the offset pixel on the position.
  const left = position.x - grid.offset.x * scale;
  const top = position.y - grid.offset.y * scale;
  assert.ok(Math.abs(left + (size.width * scale) / 2 - center.x) < 1e-6);
  assert.ok(Math.abs(top + (size.height * scale) / 2 - center.y) < 1e-6);
});

test("only pictures Owlbear can show have a type", () => {
  assert.equal(mimeOf("Forest.JPG"), "image/jpeg");
  assert.equal(mimeOf("map.tiff"), undefined);
  assert.equal(mimeOf("map.mp4"), undefined);
});

test("every message the code names exists", () => {
  const folder = new URL("../src/", import.meta.url);
  const source = readdirSync(folder)
    .map((name) => readFileSync(new URL(name, folder), "utf8"))
    .join("\n");
  const keys = [...source.matchAll(/\bt\("([\w.]+)"/g)].map((match) => match[1]);
  const codes = [...source.matchAll(/GrimoireError\("(\w+)"/g)].map((match) => `Error.${match[1]}`);
  assert.ok(keys.length > 20 && codes.length > 5);
  for (const key of [...keys, ...codes]) assert.notEqual(t(key), `[${key}]`);
});
