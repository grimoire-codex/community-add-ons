import { GrimoireClient } from "./api.js";
import { ElementApplication, MODULE_ID, errorText, field, h, t } from "./ui.js";

/** What the module reads, and the API key permission each needs. */
const CHECKS = [
  ["maps", "/maps", { limit: 1 }],
  ["tokens", "/tokens", { limit: 1 }],
  ["audio", "/audio", { limit: 1 }],
  ["campaigns", "/campaigns", {}],
  ["personal", "/audio-sets", {}],
];

export class ConnectionApp extends ElementApplication {
  static DEFAULT_OPTIONS = {
    id: "grimoire-connection",
    classes: ["grimoire-foundry"],
    window: { title: "GRIMOIRE.Connection.Title", icon: "fa-solid fa-plug" },
    position: { width: 480, height: "auto" },
  };

  build() {
    const get = (name) => game.settings.get(MODULE_ID, name);
    this.url = h("input", { type: "url", placeholder: "https://grimoire.example.com", value: get("url") });
    this.apiKey = h("input", {
      type: "password",
      placeholder: "grim_…",
      autocomplete: "off",
      value: get("apiKey"),
    });
    this.results = h("ul", { class: "grimoire-checks", "aria-live": "polite" });
    return h(
      "div",
      { class: "grimoire-connection" },
      field(t("Connection.Url"), this.url),
      field(t("Connection.Key"), this.apiKey),
      h("p", { class: "hint" }, t("Connection.Hint", { origin: window.location.origin })),
      this.results,
      h(
        "div",
        { class: "grimoire-actions" },
        h("button", { type: "button", onclick: () => this.test() }, t("Connection.Test")),
        h("button", { type: "button", onclick: () => this.save() }, t("Connection.Save"))
      )
    );
  }

  showError(error) {
    this.results.replaceChildren(h("li", { class: "bad" }, errorText(error)));
  }

  async test() {
    let client;
    try {
      client = new GrimoireClient(this.url.value, this.apiKey.value);
    } catch (error) {
      this.showError(error);
      return;
    }
    const rows = [];
    for (const [permission, path, params] of CHECKS) {
      const label = t(`Permission.${permission}`);
      try {
        await client.json(path, { params });
        rows.push(h("li", { class: "good" }, label));
      } catch (error) {
        // Only a missing permission is about this one area.
        if (error.code !== "Forbidden") {
          this.showError(error);
          return;
        }
        rows.push(h("li", { class: "bad" }, t("Connection.NoAccess", { area: label, permission })));
      }
    }
    this.results.replaceChildren(...rows);
  }

  async save() {
    try {
      const client = new GrimoireClient(this.url.value, this.apiKey.value);
      await game.settings.set(MODULE_ID, "url", client.url);
      await game.settings.set(MODULE_ID, "apiKey", client.key);
    } catch (error) {
      this.showError(error);
      return;
    }
    ui.notifications.info(t("Connection.Saved"));
    this.close();
  }
}
