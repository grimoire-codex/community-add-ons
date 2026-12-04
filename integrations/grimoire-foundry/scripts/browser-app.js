import { titleOf } from "./files.js";
import {
  applyToken,
  importAudio,
  importAudioSet,
  importMap,
  storeCharacterToken,
  storeToken,
} from "./importers.js";
import { ConnectionApp } from "./connection-app.js";
import { ElementApplication, checkbox, createClient, errorText, field, h, option, t } from "./ui.js";

const PAGE_SIZE = 48;
const TABS = ["maps", "tokens", "audio", "sets", "campaign"];
const LIBRARY = ["maps", "tokens", "audio"];
const ICONS = {
  maps: "fa-map",
  tokens: "fa-circle-user",
  audio: "fa-music",
  sets: "fa-compact-disc",
  campaign: "fa-book-open",
  character: "fa-user",
};
const THUMBNAILS = { maps: "thumbnail", tokens: "thumbnail", audio: "artwork" };
/** Campaign resource types, as the library collections they come from. */
const RESOURCES = { map: "maps", token: "tokens", audio: "audio" };

const icon = (name) => h("i", { class: `fa-solid ${name}`, "aria-hidden": "true" });

const isVtt = (filename) => /\.(uvtt|dd2vtt)$/i.test(filename);

export class BrowserApp extends ElementApplication {
  static DEFAULT_OPTIONS = {
    id: "grimoire-browser",
    classes: ["grimoire-foundry"],
    window: { title: "GRIMOIRE.Title", icon: "fa-solid fa-book-open", resizable: true },
    position: { width: 960, height: 680 },
  };

  static #instance;

  static open(tab) {
    this.#instance ??= new this();
    if (tab) this.#instance.tab = tab;
    return this.#instance.render({ force: true });
  }

  tab = "maps";
  query = { q: "", folder: "", sort: "path" };
  offset = 0;
  campaignId = "";
  thumbnails = [];

  build() {
    this.tabs = h("nav", { class: "grimoire-tabs" });
    this.toolbar = h("div", { class: "grimoire-toolbar" });
    this.grid = h("div", { class: "grimoire-grid" });
    this.pager = h("div", { class: "grimoire-pager" });
    this.details = h("aside", { class: "grimoire-details" });
    this.selectTab(this.tab);
    return h(
      "div",
      { class: "grimoire-browser" },
      this.tabs,
      this.toolbar,
      h("div", { class: "grimoire-body" }, h("div", { class: "grimoire-main" }, this.grid, this.pager), this.details)
    );
  }

  _onClose(options) {
    super._onClose(options);
    this.startLoading();
  }

  selectTab(tab) {
    this.tab = tab;
    this.offset = 0;
    this.query = { q: "", folder: "", sort: "path" };
    this.tabs.replaceChildren(
      ...TABS.map((name) =>
        h(
          "button",
          { type: "button", "aria-pressed": String(name === tab), onclick: () => this.selectTab(name) },
          icon(ICONS[name]),
          t(`Tab.${name}`)
        )
      )
    );
    this.toolbar.replaceChildren();
    this.showHint();
    if (LIBRARY.includes(tab)) this.buildFilters();
    this.load();
  }

  buildFilters() {
    const folders = h("datalist", { id: "grimoire-folders" });
    let timer;
    const search = (event) => {
      clearTimeout(timer);
      timer = setTimeout(() => this.filter({ q: event.target.value }), 300);
    };
    this.toolbar.replaceChildren(
      h("input", { type: "search", placeholder: t("Search"), "aria-label": t("Search"), oninput: search }),
      h("input", {
        type: "search",
        list: folders.id,
        placeholder: t("Folder"),
        "aria-label": t("Folder"),
        onchange: (event) => this.filter({ folder: event.target.value }),
      }),
      h(
        "select",
        { "aria-label": t("Sort.Label"), onchange: (event) => this.filter({ sort: event.target.value }) },
        ["path", "name", "added_at"].map((sort) => option(sort, t(`Sort.${sort}`)))
      ),
      folders
    );
    this.loadFolders(folders);
  }

  async loadFolders(list) {
    try {
      const { groups } = await createClient().json(`/${this.tab}/groups`);
      list.replaceChildren(...groups.filter((group) => group.path).map((group) => option(group.path, "")));
    } catch {
      // Only suggestions; the list itself reports the problem.
    }
  }

  filter(change) {
    Object.assign(this.query, change);
    this.offset = 0;
    this.load();
  }

  /** Cancel what is on its way, and free the thumbnails on screen. */
  startLoading() {
    this.loading?.abort();
    this.loading = new AbortController();
    for (const url of this.thumbnails.splice(0)) URL.revokeObjectURL(url);
    return this.loading.signal;
  }

  async load() {
    const signal = this.startLoading();
    this.pager.replaceChildren();
    this.grid.replaceChildren(h("p", { class: "hint" }, t("Loading")));
    try {
      const client = createClient();
      const loaders = { sets: "loadSets", campaign: "loadCampaign" };
      const items = await this[loaders[this.tab] ?? "loadLibrary"](client, signal);
      if (signal.aborted) return;
      this.grid.replaceChildren(
        ...(items.length
          ? items.map((item) => this.card(client, item, signal))
          : [h("p", { class: "hint" }, t("Empty"))])
      );
    } catch (error) {
      if (signal.aborted) return;
      this.grid.replaceChildren(
        h("p", { class: "grimoire-error" }, errorText(error)),
        h("button", { type: "button", onclick: () => new ConnectionApp().render({ force: true }) }, t("Connection.Open"))
      );
    }
  }

  async loadLibrary(client, signal) {
    const { q, folder, sort } = this.query;
    const params = {
      q,
      sort,
      order: sort === "added_at" ? "desc" : "asc",
      folder: folder || undefined,
      limit: PAGE_SIZE,
      offset: this.offset,
    };
    const { total, items } = await client.list(this.tab, params, signal);
    if (!signal.aborted) this.buildPager(total);
    return items.map((item) => ({
      kind: this.tab,
      id: item.id,
      name: item.title || titleOf(item.filename),
      thumbnail: (item.has_thumbnail || item.has_artwork) && this.thumbnailPath(this.tab, item.id),
    }));
  }

  thumbnailPath(collection, id) {
    return `/${collection}/${id}/${THUMBNAILS[collection]}`;
  }

  buildPager(total) {
    const turn = (direction) => () => {
      this.offset += direction * PAGE_SIZE;
      this.load();
    };
    const last = Math.min(this.offset + PAGE_SIZE, total);
    if (!total) return;
    this.pager.replaceChildren(
      h("button", { type: "button", disabled: this.offset === 0, onclick: turn(-1) }, t("Previous")),
      h("span", {}, t("Range", { first: this.offset + 1, last, total })),
      h("button", { type: "button", disabled: last >= total, onclick: turn(1) }, t("Next"))
    );
  }

  async loadSets(client, signal) {
    const { sets } = await client.json("/audio-sets", { signal });
    return sets.map((set) => ({
      kind: "sets",
      id: set.id,
      name: set.name,
      note: t(`Set.${set.kind}`, { count: set.count }),
    }));
  }

  async loadCampaign(client, signal) {
    const campaigns = await client.json("/campaigns", { signal });
    if (signal.aborted || !campaigns.length) return [];
    if (!campaigns.some((campaign) => campaign.id === this.campaignId)) {
      this.campaignId = campaigns[0].id;
    }
    const choose = (event) => {
      this.campaignId = event.target.value;
      this.showHint();
      this.load();
    };
    this.toolbar.replaceChildren(
      h(
        "select",
        { "aria-label": t("Tab.campaign"), onchange: choose },
        campaigns.map((campaign) => option(campaign.id, campaign.name, campaign.id === this.campaignId))
      )
    );
    const path = `/campaigns/${this.campaignId}`;
    const [campaign, resources] = await Promise.all([
      client.json(path, { signal }),
      client.json(`${path}/resources`, { signal }),
    ]);
    const characters = campaign.members
      .filter((member) => member.has_token)
      .map((member) => {
        const token = member.is_owner ? `${path}/owner/token` : `${path}/members/${member.id}/token`;
        return {
          kind: "character",
          id: member.is_owner ? campaign.id : member.id,
          name: member.character_name || member.display_name || member.username,
          path: token,
          thumbnail: token,
        };
      });
    const items = resources
      .filter((resource) => resource.resource_type in RESOURCES)
      .map((resource) => {
        const kind = RESOURCES[resource.resource_type];
        return {
          kind,
          id: resource.resource_id,
          name: titleOf(resource.name),
          thumbnail: resource.has_thumbnail && this.thumbnailPath(kind, resource.resource_id),
        };
      });
    return [...characters, ...items];
  }

  card(client, item, signal) {
    const picture = h("span", { class: "grimoire-picture" }, icon(ICONS[item.kind]));
    if (item.thumbnail) this.loadThumbnail(client, item.thumbnail, picture, signal);
    const card = h(
      "button",
      { type: "button", class: "grimoire-card", title: item.name, onclick: () => this.select(client, item, card) },
      picture,
      h("span", { class: "grimoire-name" }, item.name),
      item.note ? h("small", {}, item.note) : null
    );
    return card;
  }

  /** Images can't send the API key themselves, so they are fetched and shown from memory. */
  async loadThumbnail(client, path, picture, signal) {
    try {
      const blob = await client.blob(path, { signal });
      if (signal.aborted) return;
      const url = URL.createObjectURL(blob);
      this.thumbnails.push(url);
      picture.replaceChildren(h("img", { src: url, alt: "" }));
    } catch {
      // The icon stays.
    }
  }

  showHint() {
    this.selected = null;
    this.details.replaceChildren(h("p", { class: "hint" }, t("Choose")));
  }

  async select(client, item, card) {
    this.grid.querySelector(".selected")?.classList.remove("selected");
    card.classList.add("selected");
    await this.showDetails(client, item);
  }

  async showDetails(client, item) {
    this.selected = item;
    const show = (...content) => {
      if (this.selected === item) this.details.replaceChildren(h("h3", {}, item.name), ...content.flat());
    };
    show(h("p", { class: "hint" }, t("Loading")));
    try {
      const forms = {
        maps: "mapForm",
        tokens: "tokenForm",
        audio: "audioForm",
        sets: "setForm",
        character: "characterForm",
      };
      show(await this[forms[item.kind]](client, item));
    } catch (error) {
      show(h("p", { class: "grimoire-error" }, errorText(error)));
    }
  }

  /** The import button. `run` returns the message to show when it is done. */
  importForm(label, fields, run) {
    const button = h("button", { type: "submit" }, label);
    const submit = async (event) => {
      event.preventDefault();
      button.disabled = true;
      button.textContent = t("Importing");
      const progress = (done, total) => (button.textContent = t("ImportingOf", { done, total }));
      try {
        ui.notifications.info(await run(new FormData(event.target), progress));
      } catch (error) {
        ui.notifications.error(errorText(error));
      }
      button.disabled = false;
      button.textContent = label;
    };
    return h("form", { onsubmit: submit }, fields, button);
  }

  /** A picker for an item's other versions (gridless, night, Universal VTT...). */
  versionField(client, item, record) {
    const main = {
      id: record.variant_main_id,
      kind: record.variant_main_kind,
      label: record.variant_main_label,
      filename: record.variant_main_filename,
    };
    const versions = [main, ...record.variants];
    if (versions.length < 2) return null;
    const label = (version) =>
      [version.kind.replaceAll("-", " "), version.label].filter(Boolean).join(" · ") || version.filename;
    const choose = (event) => this.showDetails(client, { ...item, id: event.target.value, chosen: true });
    return field(
      t("Version"),
      h(
        "select",
        { onchange: choose },
        versions.map((version) => option(version.id, label(version), version.id === record.id))
      )
    );
  }

  async record(client, item) {
    const record = await client.json(`/${item.kind}/${item.id}`);
    record.unavailable =
      (record.is_missing && t("Missing")) || (record.is_archive && t("Archive")) || null;
    return record;
  }

  async mapForm(client, item) {
    let map = await this.record(client, item);
    const authoringOf = (id) => client.json(`/maps/${id}/vtt/authoring`);
    let authoring = map.unavailable ? null : await authoringOf(map.id);
    // A map without walls may be linked to a Universal VTT version that has them.
    const vtt = map.variants.find((variant) => isVtt(variant.filename) && !variant.is_missing);
    if (!item.chosen && vtt && !authoring?.data) {
      map = await this.record(client, { ...item, id: vtt.id });
      authoring = await authoringOf(map.id);
    }
    const versions = this.versionField(client, item, map);
    if (map.unavailable) return [versions, h("p", { class: "hint" }, map.unavailable)].filter(Boolean);

    const counts = {
      walls: authoring.wall_count + authoring.object_wall_count,
      doors: authoring.portal_count,
      lights: authoring.light_count,
    };
    const fields = [
      versions,
      map.page_count > 1
        ? field(t("Page"), h("input", { type: "number", name: "page", min: 1, max: map.page_count, value: 1 }))
        : null,
      authoring.data
        ? checkbox(t("Geometry", counts), "geometry")
        : h("p", { class: "hint" }, t("NoGeometry")),
    ];
    return this.importForm(t("Import.maps"), fields, async (form) => {
      const scene = await importMap(client, map, {
        page: Number(form.get("page") ?? 1),
        geometry: form.has("geometry"),
        authoring,
      });
      return t("Done.maps", { name: scene.name });
    });
  }

  tokenFields() {
    const actors = game.actors.contents.toSorted((a, b) => a.name.localeCompare(b.name));
    return [
      field(
        t("Actor"),
        h(
          "select",
          { name: "actorId" },
          option("", t("NewActor")),
          actors.map((actor) => option(actor.id, actor.name))
        )
      ),
      checkbox(t("Portrait"), "portrait"),
      checkbox(t("PrototypeToken"), "token"),
    ];
  }

  actorForm(item, extra, store) {
    return this.importForm(t("Import.tokens"), [extra, ...this.tokenFields()], async (form) => {
      const actor = await applyToken(await store(), {
        actorId: form.get("actorId"),
        name: item.name,
        portrait: form.has("portrait"),
        token: form.has("token"),
      });
      return t("Done.tokens", { name: actor.name });
    });
  }

  async tokenForm(client, item) {
    const token = await this.record(client, item);
    const versions = this.versionField(client, item, token);
    if (token.unavailable) return [versions, h("p", { class: "hint" }, token.unavailable)].filter(Boolean);
    return this.actorForm(item, versions, () => storeToken(client, token));
  }

  characterForm(client, item) {
    return this.actorForm(item, null, () => storeCharacterToken(client, item));
  }

  async audioForm(client, item) {
    const track = await this.record(client, item);
    const versions = this.versionField(client, item, track);
    if (track.unavailable) return [versions, h("p", { class: "hint" }, track.unavailable)].filter(Boolean);
    const playlist = field(
      t("Playlist"),
      h(
        "select",
        { name: "playlistId" },
        option("", t("NewPlaylist")),
        game.playlists.contents.map((existing) => option(existing.id, existing.name))
      )
    );
    return this.importForm(t("Import.audio"), [versions, playlist], async (form) => {
      const added = await importAudio(client, track, {
        playlistId: form.get("playlistId"),
        playlistName: track.album || item.name,
      });
      return t("Done.audio", { name: item.name, playlist: added.name });
    });
  }

  setForm(client, item) {
    return this.importForm(t("Import.sets"), [], async (form, progress) => {
      const { playlist, skipped } = await importAudioSet(client, item.id, progress);
      if (skipped.length) ui.notifications.warn(t("Skipped", { names: skipped.join(", ") }));
      return t("Done.sets", { name: playlist.name });
    });
  }
}
