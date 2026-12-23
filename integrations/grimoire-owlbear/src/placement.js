/**
 * Where a picture goes in a scene. Pure functions, no Owlbear Rodeo.
 *
 * An Owlbear image carries its own grid: `dpi` is the pixels in one square, and
 * `offset` the pixel that sits on the item's position. The image is scaled so
 * that its squares match the scene's.
 */

const DEFAULT_CELL = 140;

const mod = (value, size) => ((value % size) + size) % size;

/** Types an Owlbear image can have, by file extension. */
const TYPES = {
  gif: "image/gif",
  jpeg: "image/jpeg",
  jpg: "image/jpeg",
  png: "image/png",
  svg: "image/svg+xml",
  webp: "image/webp",
};

/** The image type of a file, or undefined when Owlbear can't show it. */
export function mimeOf(filename) {
  return TYPES[/\.([a-z0-9]+)$/i.exec(filename ?? "")?.[1].toLowerCase()];
}

/** Pixels in one square of the picture Grimoire measured, or 0 when it doesn't know. */
export function knownCell({ grid, data, pixel_width: measured }) {
  if (!measured) return 0;
  // Walls remember the grid they were drawn on, but a grid set by hand is newer
  // or the same.
  if (grid.source !== "manual" && data?.pixels_per_grid) return data.pixels_per_grid;
  return grid.source === "default" ? 0 : grid.cell_px;
}

/**
 * A map's grid, with its first corner as the offset.
 *
 * `authoring` is `GET /maps/{id}/vtt/authoring`. When Grimoire doesn't know the
 * grid (its `source` is "default"), the size is a guess.
 */
export function mapGrid({ width, authoring }) {
  const { grid, data, pixel_width: measured } = authoring;
  let cell = 0;
  let offset = { x: 0, y: 0 };
  if (measured) {
    // The picture players load can be another size than the one Grimoire measured.
    const scale = width / measured;
    cell = (knownCell(authoring) || DEFAULT_CELL) * scale;
    offset = {
      x: (data?.grid_offset?.x ?? 0) * scale,
      y: (data?.grid_offset?.y ?? 0) * scale,
    };
  } else if (grid.source !== "default" && grid.width) {
    // PDFs: the number of squares is known, their size isn't.
    cell = width / grid.width;
  }
  if (!(cell > 0)) cell = DEFAULT_CELL;
  return { dpi: cell, offset: { x: mod(offset.x, cell), y: mod(offset.y, cell) } };
}

/** A token's grid: its longer side fills `size` squares, and it is held by its middle. */
export function tokenGrid({ width, height, size }) {
  return { dpi: Math.max(width, height) / size, offset: { x: width / 2, y: height / 2 } };
}

/** The position that puts the middle of an image at `center`. */
export function centered({ width, height, grid, sceneDpi, center }) {
  const scale = sceneDpi / grid.dpi;
  return {
    x: center.x - (width / 2 - grid.offset.x) * scale,
    y: center.y - (height / 2 - grid.offset.y) * scale,
  };
}
