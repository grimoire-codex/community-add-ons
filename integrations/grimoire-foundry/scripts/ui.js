/** Small helpers shared by the module's windows. */

import { GrimoireClient, GrimoireError } from "./api.js";

export const MODULE_ID = "grimoire-foundry";

export const t = (key, data) => game.i18n.format(`GRIMOIRE.${key}`, data ?? {});

/**
 * Build an element. `on*` properties are listeners, the rest attributes; text is
 * always inserted as text, so names from the library can't inject markup.
 */
export function h(tag, props = {}, ...children) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
    else if (name === "value") element.value = value;
    else element.setAttribute(name, value === true ? "" : value);
  }
  element.append(...children.flat().filter((child) => child !== null && child !== undefined));
  return element;
}

export const option = (value, label, selected = false) => h("option", { value, selected }, label);

export function field(label, input) {
  return h("label", { class: "grimoire-field" }, h("span", {}, label), input);
}

export function checkbox(label, name, checked = true) {
  return h("label", { class: "grimoire-check" }, h("input", { type: "checkbox", name, checked }), label);
}

export function createClient() {
  return new GrimoireClient(
    game.settings.get(MODULE_ID, "url"),
    game.settings.get(MODULE_ID, "apiKey")
  );
}

export function errorText(error) {
  if (error instanceof GrimoireError) {
    return t(`Error.${error.code}`, { detail: error.detail, origin: window.location.origin });
  }
  console.error("grimoire-foundry |", error);
  return t("Error.Unexpected", { detail: error.message });
}

/** An ApplicationV2 whose whole content is the element `build()` returns. */
export class ElementApplication extends foundry.applications.api.ApplicationV2 {
  async _renderHTML() {
    return this.build();
  }

  _replaceHTML(result, content) {
    content.replaceChildren(result);
  }
}
