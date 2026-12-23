/** Builds the extension into dist/, or with --serve hosts it on this computer. */

import { cp, mkdir, rm, writeFile } from "node:fs/promises";
import * as esbuild from "esbuild";

import { manifest } from "./manifest.mjs";

const HOME = "https://grimoire-codex.github.io/community-add-ons/grimoire-owlbear";
const PORT = 5180;

const serve = process.argv.includes("--serve");
const options = {
  entryPoints: ["src/main.js"],
  bundle: true,
  minify: !serve,
  format: "esm",
  target: "es2022",
  outdir: "dist",
};

await rm("dist", { recursive: true, force: true });
await mkdir("dist");
await cp("public", "dist", { recursive: true });
const home = serve ? `http://localhost:${PORT}` : HOME;
await writeFile("dist/manifest.json", `${JSON.stringify(manifest(home), null, 2)}\n`);

if (serve) {
  const context = await esbuild.context(options);
  await context.watch();
  // Owlbear Rodeo reads the manifest from its own page, which needs CORS.
  await context.serve({ servedir: "dist", port: PORT, cors: { origin: "https://www.owlbear.rodeo" } });
  console.log(`Install ${home}/manifest.json in Owlbear Rodeo`);
} else {
  await esbuild.build(options);
}
