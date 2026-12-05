/**
 * Turning a Grimoire map into Foundry scene data. Pure functions, no Foundry.
 *
 * Grimoire stores walls, doors and lights in grid squares, measured from a grid
 * origin that may be offset from the image's corner:
 *   image pixels = grid squares * pixels_per_grid + grid_offset
 */

// Foundry warns below 50px a square, and only takes whole numbers.
const MIN_GRID = 50;
const DEFAULT_GRID = 100;

// CONST.WALL_SENSE_TYPES / WALL_MOVEMENT_TYPES, whose names change in v14.
const NONE = 0;
const LIMITED = 10;
const NORMAL = 20;

/** The level every v14 scene starts with, and the one its tokens default to. */
const DEFAULT_LEVEL = "defaultLevel0000";

const mod = (value, size) => ((value % size) + size) % size;

/**
 * The scene's size and grid for an image of `width` x `height`.
 *
 * `authoring` is `GET /maps/{id}/vtt/authoring`. The image is scaled so that a
 * square is a whole number of pixels.
 */
export function planScene({ width, height, authoring }) {
  const { grid, data } = authoring ?? {};
  let cell = 0;
  if (authoring?.pixel_width) {
    // The uploaded image can be a smaller render of the one Grimoire measured.
    const px = data?.pixels_per_grid || grid?.cell_px || 0;
    cell = (px * width) / authoring.pixel_width;
  } else if (grid?.width && grid.source !== "default") {
    // PDFs and videos: the number of squares is known, their size isn't.
    cell = width / grid.width;
  }
  if (!(cell > 0)) cell = DEFAULT_GRID;

  const size = Math.round(cell * Math.max(1, Math.ceil(MIN_GRID / cell)));
  const scale = size / cell;
  const toScene = authoring?.pixel_width ? (width / authoring.pixel_width) * scale : scale;
  const offset = {
    x: (data?.grid_offset?.x ?? 0) * toScene,
    y: (data?.grid_offset?.y ?? 0) * toScene,
  };
  return {
    width: Math.round(width * scale),
    height: Math.round(height * scale),
    size,
    offset,
    // Moves the image so its first grid line falls on one of Foundry's.
    shift: { x: Math.round(mod(offset.x, size)) % size, y: Math.round(mod(offset.y, size)) % size },
  };
}

/** Scene creation data, without walls and lights. Backgrounds moved into levels in v14. */
export function sceneData({ name, src, plan, generation }) {
  const data = { name, width: plan.width, height: plan.height, grid: { size: plan.size } };
  if (generation >= 14) {
    data.levels = [{ _id: DEFAULT_LEVEL, name, background: { src } }];
    data.shiftX = plan.shift.x;
    data.shiftY = plan.shift.y;
  } else {
    data.background = { src, offsetX: plan.shift.x, offsetY: plan.shift.y };
  }
  return data;
}

/** `dimensions` is the scene's `getDimensions()`, which knows where the image starts. */
function placer(plan, dimensions) {
  return (point) => [
    Math.round(point.x * plan.size + plan.offset.x + dimensions.sceneX),
    Math.round(point.y * plan.size + plan.offset.y + dimensions.sceneY),
  ];
}

export function buildWalls(doc, plan, dimensions) {
  const place = placer(plan, dimensions);
  const walls = [];
  const add = (a, b, extra) => {
    const c = [...place(a), ...place(b)];
    if (c[0] !== c[2] || c[1] !== c[3]) walls.push({ c, ...extra });
  };
  const addLines = (lines, extra) => {
    for (const line of lines ?? []) {
      for (let i = 1; i < line.length; i++) add(line[i - 1], line[i], extra);
    }
  };
  const solid = { move: NORMAL, sight: NORMAL, light: NORMAL, sound: NORMAL };
  addLines(doc?.line_of_sight, solid);
  // Furniture and pillars: you see the object, but not past it.
  addLines(doc?.objects_line_of_sight, { move: NORMAL, sight: LIMITED, light: LIMITED, sound: NONE });
  for (const portal of doc?.portals ?? []) {
    // `closed` is what tells a door from a window.
    const extra = portal.closed
      ? { ...solid, door: 1 }
      : { move: NORMAL, sight: NONE, light: NONE, sound: NORMAL };
    add(portal.bounds[0], portal.bounds[1], extra);
  }
  return walls;
}

export function buildLights(doc, plan, dimensions) {
  const place = placer(plan, dimensions);
  // Baked lighting is already painted on the map; a tint would double it.
  const baked = doc?.environment?.baked_lighting;
  return (doc?.lights ?? []).map((light) => {
    const [x, y] = place(light.position);
    const dim = light.range * dimensions.distance;
    return {
      x,
      y,
      walls: light.shadows !== false,
      config: {
        dim,
        bright: dim / 2,
        // Colours are ARGB.
        color: `#${light.color.slice(-6)}`,
        alpha: baked ? 0 : Math.min(1, 0.05 * light.intensity),
      },
    };
  });
}
