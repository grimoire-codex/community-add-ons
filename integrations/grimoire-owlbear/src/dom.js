/** Small helpers for building the page. */

import { GrimoireError } from "./api.js";
import { t } from "./strings.js";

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

export const hint = (text) => h("p", { class: "hint" }, text);

export const problem = (text) => h("p", { class: "problem", role: "alert" }, text);

export function field(label, input) {
  return h("label", { class: "field" }, h("span", {}, label), input);
}

export function checkbox(label, props) {
  return h("label", { class: "check" }, h("input", { type: "checkbox", ...props }), label);
}

/** A select of `[value, label]` pairs. */
export function select(props, options, selected) {
  return h(
    "select",
    props,
    options.map(([value, label]) => h("option", { value, selected: value === selected }, label))
  );
}

export function errorText(error) {
  if (error instanceof GrimoireError) {
    return t(`Error.${error.code}`, { detail: error.detail, origin: window.location.origin });
  }
  console.error("grimoire-owlbear |", error);
  return t("Error.Unexpected", { detail: error?.message ?? error?.error?.message ?? String(error) });
}
