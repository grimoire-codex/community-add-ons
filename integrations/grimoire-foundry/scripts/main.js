import { BrowserApp } from "./browser-app.js";
import { ConnectionApp } from "./connection-app.js";
import { MODULE_ID, h, t } from "./ui.js";

Hooks.once("init", () => {
  for (const name of ["url", "apiKey"]) {
    // "client" keeps it in this browser. A "world" setting is sent to every player.
    game.settings.register(MODULE_ID, name, { scope: "client", config: false, type: String, default: "" });
  }
  game.settings.registerMenu(MODULE_ID, "connection", {
    name: "GRIMOIRE.Connection.Title",
    label: "GRIMOIRE.Connection.Open",
    hint: "GRIMOIRE.Connection.MenuHint",
    icon: "fa-solid fa-plug",
    type: ConnectionApp,
    restricted: true,
  });
  game.modules.get(MODULE_ID).api = { open: (tab) => BrowserApp.open(tab) };
});

/** Add a Grimoire button to a sidebar directory, opening the browser on `tab`. */
function addButton(html, tab) {
  // v12 passes jQuery, later versions the element itself.
  const root = html instanceof HTMLElement ? html : html[0];
  if (!game.user.isGM || root.querySelector(".grimoire-open")) return;
  const target = root.querySelector(".directory-header .header-actions, .directory-header") ?? root;
  target.append(
    h(
      "button",
      { type: "button", class: "grimoire-open", onclick: () => BrowserApp.open(tab) },
      h("i", { class: "fa-solid fa-book-open", "aria-hidden": "true" }),
      " ",
      t("Title")
    )
  );
}

Hooks.on("renderSceneDirectory", (app, html) => addButton(html, "maps"));
Hooks.on("renderActorDirectory", (app, html) => addButton(html, "tokens"));
Hooks.on("renderPlaylistDirectory", (app, html) => addButton(html, "audio"));
