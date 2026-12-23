/** Adding Grimoire's pictures to the open scene. */

import OBR, { buildImage } from "@owlbear-rodeo/sdk";

import { GrimoireError } from "./api.js";
import { ensureLink, extendLink, publicUrl } from "./links.js";
import { centered, mapGrid, mimeOf, tokenGrid } from "./placement.js";

/** Pixel size of a picture, loaded the way Owlbear loads it for each player. */
function measure(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    // Owlbear draws on a canvas, which needs the server to allow other sites.
    image.crossOrigin = "anonymous";
    image.onload = () => {
      const { naturalWidth: width, naturalHeight: height } = image;
      if (width && height) resolve({ width, height });
      else reject(new GrimoireError("NoSize"));
    };
    image.onerror = () => reject(new GrimoireError("LinkUnreachable"));
    image.src = url;
  });
}

async function viewCenter() {
  const [width, height] = await Promise.all([OBR.viewport.getWidth(), OBR.viewport.getHeight()]);
  return OBR.viewport.inverseTransformPoint({ x: width / 2, y: height / 2 });
}

/**
 * Add a picture to the scene through a share link.
 *
 * @param {(size: {width: number, height: number}) => {dpi: number, offset: object}} gridOf
 * @param {boolean} corners  Snap to the corners of squares; otherwise to their middles.
 */
async function addPicture(client, { type, id, name, days, visible, layer, gridOf, corners }) {
  if (!(await OBR.scene.isReady())) throw new GrimoireError("NoScene");
  const { link, created } = await ensureLink(client, type, id, days);
  try {
    const mime = mimeOf(link.filename);
    if (!mime) throw new GrimoireError("Unsupported");
    const url = publicUrl(client, link);
    const size = await measure(url);
    const grid = gridOf(size);
    const [sceneDpi, center] = await Promise.all([OBR.scene.grid.getDpi(), viewCenter()]);
    const position = await OBR.scene.grid.snapPosition(
      centered({ ...size, grid, sceneDpi, center }),
      1,
      corners,
      !corners
    );
    const item = buildImage({ ...size, mime, url }, { dpi: grid.dpi, offset: grid.offset })
      .name(name)
      .position(position)
      .layer(layer)
      .visible(visible)
      .build();
    if (!created) await extendLink(client, link, days);
    await OBR.scene.items.addItems([item]);
    return item;
  } catch (error) {
    // Nothing in the scene uses it, so don't leave the file public.
    if (created) await client.request(`/share-links/${link.id}`, { method: "DELETE" }).catch(() => {});
    throw error;
  }
}

export async function addMap(client, map, { name, days, visible, authoring }) {
  const item = await addPicture(client, {
    type: "map",
    id: map.id,
    name,
    days,
    visible,
    layer: "MAP",
    corners: true,
    gridOf: ({ width }) => mapGrid({ width, authoring }),
  });
  // The map is in the scene by now, so failing to look at it is no failure.
  await OBR.scene.items
    .getItemBounds([item.id])
    .then((bounds) => OBR.viewport.animateToBounds(bounds))
    .catch((error) => console.warn("grimoire-owlbear |", error));
}

export async function addToken(client, token, { name, days, visible, size }) {
  await addPicture(client, {
    type: "token",
    id: token.id,
    name,
    days,
    visible,
    layer: "CHARACTER",
    // A creature two squares wide stands on a corner, one or three on a square.
    corners: size % 2 === 0,
    gridOf: ({ width, height }) => tokenGrid({ width, height, size }),
  });
}
