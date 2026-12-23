/** What the extension remembers, in this browser only. */

import { GrimoireClient } from "./api.js";
import { LIFETIMES } from "./links.js";

const PREFIX = "grimoire-owlbear.";
// Browsers can refuse storage to embedded pages; it then lasts until the page closes.
const memory = new Map();

export function get(name) {
  if (memory.has(name)) return memory.get(name);
  try {
    return localStorage.getItem(PREFIX + name) ?? "";
  } catch {
    return "";
  }
}

export function set(name, value) {
  memory.set(name, value);
  try {
    localStorage.setItem(PREFIX + name, value);
  } catch {
    // Kept in memory.
  }
}

export const createClient = () => new GrimoireClient(get("url"), get("apiKey"));

/** How long new links last, as last chosen. */
export function lifetime() {
  const days = Number(get("days")) || null;
  return LIFETIMES.includes(days) ? days : null;
}
