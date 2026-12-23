/** The form for the server's address and API key. */

import OBR from "@owlbear-rodeo/sdk";

import { GrimoireClient } from "./api.js";
import { errorText, field, h, hint } from "./dom.js";
import * as settings from "./settings.js";
import { t } from "./strings.js";

/** What the extension uses, and the API key permission each needs. */
const CHECKS = [
  ["maps", "/maps", { limit: 1 }],
  ["tokens", "/tokens", { limit: 1 }],
  ["campaigns", "/campaigns", {}],
  ["share-links", "/share-links/permission", {}],
];

/**
 * Whether the key may create links and not only list them. Asks to delete a link
 * that doesn't exist: Grimoire checks the key first, so nothing can change.
 */
async function canWriteLinks(client) {
  try {
    await client.request("/share-links/connection-test", { method: "DELETE" });
  } catch (error) {
    if (error.code === "Forbidden") return false;
    if (error.code !== "NotFound") throw error;
  }
  return true;
}

/** The connection form. `onSaved` runs once new details are stored. */
export function connectionForm(onSaved) {
  const url = h("input", {
    type: "url",
    placeholder: "https://grimoire.example.com",
    value: settings.get("url"),
  });
  const key = h("input", {
    type: "password",
    placeholder: "grim_…",
    autocomplete: "off",
    value: settings.get("apiKey"),
  });
  const results = h("ul", { class: "checks", "aria-live": "polite" });
  const good = (text) => h("li", { class: "good" }, text);
  const bad = (text) => h("li", { class: "bad" }, text);

  async function check(client, [permission, path, params]) {
    const area = t(`Permission.${permission}`);
    try {
      const answer = await client.json(path, { params });
      if (permission === "share-links") {
        if (!answer.enabled) return bad(t("Connection.SharingOff"));
        if (!answer.allowed) return bad(t("Connection.NoSharing"));
        if (!(await canWriteLinks(client))) return bad(t("Connection.NoWrite"));
      }
      return good(area);
    } catch (error) {
      // Only a missing permission is about this one area.
      if (error.code !== "Forbidden") throw error;
      return bad(
        permission === "share-links"
          ? t("Connection.NoWrite")
          : t("Connection.NoAccess", { area, permission })
      );
    }
  }

  async function test() {
    results.replaceChildren(h("li", {}, t("Loading")));
    try {
      const client = new GrimoireClient(url.value, key.value);
      const rows = [];
      for (const area of CHECKS) rows.push(await check(client, area));
      results.replaceChildren(...rows);
    } catch (error) {
      results.replaceChildren(bad(errorText(error)));
    }
  }

  function save(event) {
    event.preventDefault();
    try {
      const client = new GrimoireClient(url.value, key.value);
      settings.set("url", client.url);
      settings.set("apiKey", client.key);
    } catch (error) {
      results.replaceChildren(bad(errorText(error)));
      return;
    }
    OBR.notification.show(t("Connection.Saved"), "SUCCESS");
    onSaved();
  }

  return h(
    // The browser's own check would refuse an address before ours explains why.
    "form",
    { class: "connection", novalidate: true, onsubmit: save },
    field(t("Connection.Url"), url),
    hint(t("Connection.Public")),
    field(t("Connection.Key"), key),
    hint(t("Connection.Private")),
    hint(t("Connection.Origin", { origin: window.location.origin })),
    results,
    h(
      "div",
      { class: "row" },
      h("button", { type: "button", onclick: test }, t("Connection.Test")),
      h("button", { type: "submit", class: "primary" }, t("Connection.Save"))
    )
  );
}
