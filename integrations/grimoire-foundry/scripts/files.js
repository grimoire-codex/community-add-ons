/** Copying files from Grimoire into Foundry's own storage, where players load them from. */

import { GrimoireError } from "./api.js";

const ROOT = "grimoire";

/** What Foundry accepts, by the extension Grimoire has it under. */
const TYPES = {
  apng: "image/apng",
  avif: "image/avif",
  bmp: "image/bmp",
  gif: "image/gif",
  jpeg: "image/jpeg",
  jpg: "image/jpeg",
  png: "image/png",
  svg: "image/svg+xml",
  webp: "image/webp",
  mp4: "video/mp4",
  webm: "video/webm",
  aac: "audio/aac",
  flac: "audio/flac",
  m4a: "audio/mp4",
  mp3: "audio/mpeg",
  ogg: "audio/ogg",
  opus: "audio/opus",
  wav: "audio/wav",
};
// Same contents under a name Foundry takes.
const RENAMED = { m4b: "m4a" };

export function extensionOf(filename) {
  const match = /\.([a-z0-9]+)$/i.exec(filename ?? "");
  const ext = match ? match[1].toLowerCase() : "";
  return RENAMED[ext] ?? ext;
}

export const isSupported = (filename) => extensionOf(filename) in TYPES;

export function titleOf(filename) {
  return (filename ?? "").replace(/\.[a-z0-9]+$/i, "");
}

/**
 * A file name that changes when the library file does, so importing the same
 * item twice finds the copy that is already there.
 */
export function fileStem(item, suffix = "") {
  const slug = titleOf(item.filename)
    .normalize("NFKD")
    .replace(/[^a-z0-9]+/gi, "-")
    .replace(/^-+|-+$/g, "")
    .toLowerCase()
    .slice(0, 60);
  const id = String(item.id).replace(/[^a-z0-9]/gi, "").slice(0, 12).toLowerCase();
  const size = (item.file_size ?? 0).toString(36);
  return [slug || "file", id, size, suffix].filter(Boolean).join("-");
}

function picker() {
  return foundry.applications.apps?.FilePicker?.implementation ?? globalThis.FilePicker;
}

async function ensureFolder(folder) {
  const path = `${ROOT}/${folder}`;
  try {
    return await picker().browse("data", path);
  } catch {
    for (const target of [ROOT, path]) {
      // Fails when the folder exists; a real problem shows up in the browse below.
      await picker().createDirectory("data", target).catch(() => {});
    }
    return picker().browse("data", path);
  }
}

const nameOf = (path) => decodeURIComponent(path.split("/").pop());

/**
 * The Foundry path of a file, uploading it if it isn't there yet.
 *
 * @param {string} folder   Folder under `grimoire/`.
 * @param {string} stem     File name without its extension.
 * @param {() => Promise<Blob>} load  Downloads it from Grimoire.
 * @param {string} [ext]    Known extension; otherwise taken from the download's type.
 * @param {boolean} [replace]  Upload again even when the file exists.
 */
export async function storeFile({ folder, stem, load, ext, replace = false }) {
  const { files } = await ensureFolder(folder);
  const existing = files.find((path) => nameOf(path).startsWith(`${stem}.`));
  if (existing && !replace) return existing;

  const blob = await load();
  const type = blob.type.split(";")[0];
  const extension = ext ?? Object.keys(TYPES).find((key) => TYPES[key] === type);
  if (!(extension in TYPES)) throw new GrimoireError("Unsupported");
  const file = new File([blob], `${stem}.${extension}`, { type: TYPES[extension] });
  const result = await picker().upload("data", `${ROOT}/${folder}`, file, {}, { notify: false });
  if (!result?.path) throw new GrimoireError("Upload");
  return result.path;
}

/** Pixel size of an image or video. */
export function measure(src) {
  const video = ["mp4", "webm"].includes(extensionOf(src));
  return new Promise((resolve, reject) => {
    const media = document.createElement(video ? "video" : "img");
    const done = () =>
      resolve({
        width: media.naturalWidth || media.videoWidth,
        height: media.naturalHeight || media.videoHeight,
      });
    media.addEventListener(video ? "loadedmetadata" : "load", done);
    media.addEventListener("error", () => reject(new GrimoireError("Unreadable")));
    if (video) media.preload = "metadata";
    media.src = src;
  });
}
