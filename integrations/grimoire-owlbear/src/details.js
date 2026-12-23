/** The page for one map or token, with its form for adding it to the scene. */

import { checkbox, errorText, field, h, hint, problem, select } from "./dom.js";
import { LIFETIMES } from "./links.js";
import { knownCell, mimeOf } from "./placement.js";
import { addMap, addToken } from "./scene.js";
import * as settings from "./settings.js";
import { t } from "./strings.js";

const SIZES = [1, 2, 3, 4];

/** Why an item can't be added, if it can't. */
function obstacle(record) {
  if (record.is_missing) return t("Missing");
  if (record.is_archive) return t("Archive");
  // Grimoire shares a PDF or Universal VTT map as a picture of it.
  const converted = record.is_pdf || record.media_kind === "vtt";
  return converted || mimeOf(record.filename) ? null : t("Error.Unsupported");
}

/** A picker for an item's other versions (gridless, night, Universal VTT...). */
function versionField(record, choose) {
  const main = {
    id: record.variant_main_id,
    kind: record.variant_main_kind,
    label: record.variant_main_label,
    filename: record.variant_main_filename,
  };
  const versions = [main, ...record.variants];
  if (versions.length < 2) return null;
  const label = ({ kind, label, filename }) =>
    [kind?.replaceAll("-", " "), label].filter(Boolean).join(" · ") || filename;
  return field(
    t("Version"),
    select(
      { onchange: (event) => choose(event.target.value) },
      versions.map((version) => [version.id, label(version)]),
      record.id
    )
  );
}

function lifetimeField() {
  const label = (days) => {
    if (days === null) return t("Lifetime.Never");
    return days === 1 ? t("Lifetime.Day") : t("Lifetime.Days", { days });
  };
  return field(
    t("Lifetime.Label"),
    select(
      { name: "days", onchange: (event) => settings.set("days", event.target.value) },
      LIFETIMES.map((days) => [String(days ?? ""), label(days)]),
      String(settings.lifetime() ?? "")
    )
  );
}

function gridHint(authoring) {
  const { grid } = authoring;
  const px = knownCell(authoring);
  if (px) return hint(t("Grid", { px: Math.round(px * 100) / 100 }));
  if (grid.source !== "default" && grid.width) return hint(t("GridSquares", grid));
  return hint(t("NoGrid"));
}

/** The form's fields for this kind of item, and what adding it does. */
async function mapParts(client, map, signal) {
  const authoring = await client.json(`/maps/${map.id}/vtt/authoring`, { signal });
  return {
    fields: [
      map.page_count > 1 ? hint(t("FirstPage", { count: map.page_count })) : null,
      gridHint(authoring),
    ],
    add: (options) => addMap(client, map, { ...options, authoring }),
  };
}

function tokenParts(client, token) {
  const sizes = SIZES.map((size) => [String(size), t(`Squares.${size}`)]);
  return {
    fields: [field(t("Size"), select({ name: "size" }, sizes))],
    add: (options, form) => addToken(client, token, { ...options, size: Number(form.get("size")) }),
  };
}

function addForm(item, { fields, add }) {
  const button = h("button", { type: "submit", class: "primary" }, t("Add"));
  const result = h("div", { "aria-live": "polite" });
  const submit = async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    button.disabled = true;
    button.textContent = t("Adding");
    result.replaceChildren();
    try {
      const options = {
        name: item.name,
        days: settings.lifetime(),
        visible: !form.has("hidden"),
      };
      await add(options, form);
      result.replaceChildren(hint(t("Added", { name: item.name })));
    } catch (error) {
      result.replaceChildren(problem(errorText(error)));
    }
    button.disabled = false;
    button.textContent = t("Add");
  };
  return h(
    "form",
    { onsubmit: submit },
    fields,
    checkbox(t("Hidden"), { name: "hidden" }),
    lifetimeField(),
    hint(t("Trade")),
    button,
    result
  );
}

/**
 * Fill `page` with an item: `{kind, id, name}`, where kind is maps or tokens.
 * `picture` is an element that shows its thumbnail.
 */
export async function showDetails(page, client, item, picture, { back, signal }) {
  const leave = h("button", { type: "button", class: "back", onclick: back }, `‹ ${t("Back")}`);
  const body = h("div", { class: "body" });
  page.replaceChildren(leave, picture, h("h1", {}, item.name), body);
  leave.focus();

  let latest;
  const show = (...content) => body.replaceChildren(...content.filter(Boolean));
  const choose = async (id) => {
    await load(id);
    // The picker was rebuilt; keep the keyboard on it.
    if (latest === id) body.querySelector("select")?.focus();
  };
  const load = async (id) => {
    latest = id;
    // Left behind, or another version was chosen meanwhile.
    const stale = () => signal.aborted || latest !== id;
    show(hint(t("Loading")));
    try {
      const record = await client.json(`/${item.kind}/${id}`, { signal });
      if (stale()) return;
      const versions = versionField(record, choose);
      const reason = obstacle(record);
      if (reason) {
        show(versions, hint(reason));
        return;
      }
      const parts =
        item.kind === "maps" ? await mapParts(client, record, signal) : tokenParts(client, record);
      if (!stale()) show(versions, addForm(item, parts));
    } catch (error) {
      if (!stale()) show(problem(errorText(error)));
    }
  };
  await load(item.id);
}
