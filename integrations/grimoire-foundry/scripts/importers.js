/** Creating Foundry documents from Grimoire items. */

import { GrimoireError } from "./api.js";
import { extensionOf, fileStem, isSupported, measure, storeFile, titleOf } from "./files.js";
import { buildLights, buildWalls, planScene, sceneData } from "./scene.js";

const documentClass = (name) => CONFIG[name].documentClass;

/** Where a map's picture comes from, as `storeFile` arguments. */
export function mapImage(client, map, page = 1) {
  const render = (number, suffix) => ({
    stem: fileStem(map, suffix),
    load: () => client.blob(`/maps/${map.id}/page/${number}`, { params: { width: 3000 } }),
  });
  if (map.is_pdf) return render(page, `p${page}`);
  if (map.media_kind === "vtt") {
    return { stem: fileStem(map), load: () => client.blob(`/maps/${map.id}/vtt/image`) };
  }
  // Grimoire can draw formats a browser can't, such as TIFF.
  if (!isSupported(map.filename)) return render(1, "render");
  return {
    stem: fileStem(map),
    ext: extensionOf(map.filename),
    load: () => client.blob(`/maps/${map.id}/file`),
  };
}

export async function importMap(client, map, { page = 1, geometry = true, authoring }) {
  const src = await storeFile({ folder: "maps", ...mapImage(client, map, page) });
  const plan = planScene({ ...(await measure(src)), authoring });
  const name = titleOf(map.filename) + (map.page_count > 1 ? ` (${page})` : "");
  const data = sceneData({ name, src, plan, generation: game.release.generation });

  const Scene = documentClass("Scene");
  if (geometry && authoring?.data) {
    // Only Foundry knows how much padding it puts around the map.
    const dimensions = new Scene(foundry.utils.deepClone(data)).getDimensions();
    data.walls = buildWalls(authoring.data, plan, dimensions);
    data.lights = buildLights(authoring.data, plan, dimensions);
  }
  const scene = await Scene.create(data);
  if (!scene) throw new GrimoireError("Create");
  try {
    const { thumb } = await scene.createThumbnail();
    await scene.update({ thumb });
  } catch (error) {
    console.warn("grimoire-foundry | No thumbnail for", name, error);
  }
  return scene;
}

/** Store a library file as it is. */
function storeOriginal(client, collection, item) {
  if (!isSupported(item.filename)) throw new GrimoireError("Unsupported");
  return storeFile({
    folder: collection,
    stem: fileStem(item),
    ext: extensionOf(item.filename),
    load: () => client.blob(`/${collection}/${item.id}/file`),
  });
}

export const storeToken = (client, token) => storeOriginal(client, "tokens", token);

/** A campaign character's token. It has no version to compare, so it is always refreshed. */
export function storeCharacterToken(client, character) {
  return storeFile({
    folder: "tokens",
    stem: fileStem({ id: character.id, filename: character.name }, "character"),
    load: () => client.blob(character.path),
    replace: true,
  });
}

function defaultActorType() {
  const types = game.documentTypes.Actor.filter((type) => type !== "base");
  return types.includes("npc") ? "npc" : types[0];
}

/** Put an image on an actor, or on a new one when `actorId` is empty. */
export async function applyToken(src, { actorId, name, portrait = true, token = true }) {
  const data = {};
  if (portrait) data.img = src;
  if (token) data.prototypeToken = { texture: { src } };
  const actor = actorId
    ? await game.actors.get(actorId)?.update(data)
    : await documentClass("Actor").create({ name, type: defaultActorType(), ...data });
  // An update that changes nothing returns undefined, which is not a failure.
  if (!actor && !actorId) throw new GrimoireError("Create");
  return actor ?? game.actors.get(actorId);
}

async function soundData(client, track, repeat = false) {
  const path = await storeOriginal(client, "audio", track);
  return { name: track.title || titleOf(track.filename), path, repeat };
}

/** Add a track to a playlist, or to a new one when `playlistId` is empty. */
export async function importAudio(client, track, { playlistId, playlistName }) {
  const sound = await soundData(client, track);
  const playlist = game.playlists.get(playlistId);
  if (!playlist) {
    const created = await documentClass("Playlist").create({ name: playlistName, sounds: [sound] });
    if (!created) throw new GrimoireError("Create");
    return created;
  }
  if (!playlist.sounds.some((existing) => existing.path === sound.path)) {
    await playlist.createEmbeddedDocuments("PlaylistSound", [sound]);
  }
  return playlist;
}

/**
 * Import a saved playlist or soundboard. Tracks that can't be copied are
 * skipped, and their names returned.
 */
export async function importAudioSet(client, id, onProgress = () => {}) {
  const set = await client.json(`/audio-sets/${id}`);
  const sounds = [];
  const skipped = [];
  for (const [index, entry] of set.entries.entries()) {
    onProgress(index + 1, set.entries.length);
    try {
      const track = await client.json(`/audio/${entry.audio_id}`);
      sounds.push({ ...(await soundData(client, track, entry.loop)), sort: (index + 1) * 1000 });
    } catch (error) {
      console.warn("grimoire-foundry | Skipped", entry.title, error);
      skipped.push(entry.title);
    }
  }
  if (!sounds.length) throw new GrimoireError("EmptySet");
  const playlist = await documentClass("Playlist").create({
    name: set.name,
    // A soundboard's sounds are only ever played one by one.
    mode: CONST.PLAYLIST_MODES[set.kind === "soundboard" ? "DISABLED" : "SEQUENTIAL"],
    sounds,
  });
  if (!playlist) throw new GrimoireError("Create");
  return { playlist, skipped };
}
