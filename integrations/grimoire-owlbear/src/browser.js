/** The library: tabs, search, and the grid of maps and tokens. */

import { connectionForm } from "./connection.js";
import { showDetails } from "./details.js";
import { checkbox, errorText, h, hint, problem, select } from "./dom.js";
import * as settings from "./settings.js";
import { t } from "./strings.js";

const PAGE_SIZE = 48;
const TABS = ["maps", "tokens", "campaign", "connection"];
/** Campaign resource types that can go in a scene, as the collections they come from. */
const RESOURCES = { map: "maps", token: "tokens" };

const titleOf = (filename) => filename.replace(/\.[a-z0-9]+$/i, "");

export class Browser {
  query = {};
  offset = 0;
  campaignId = "";
  revealed = true;
  thumbnails = [];
  loading = new AbortController();
  viewing = new AbortController();

  constructor(root) {
    this.tabs = h("nav");
    this.toolbar = h("div", { class: "row toolbar" });
    this.grid = h("div", { class: "grid" });
    this.pager = h("div", { class: "row pager" });
    this.list = h("section", {}, this.toolbar, this.grid, this.pager);
    this.page = h("section", { class: "details", hidden: true });
    root.replaceChildren(this.tabs, this.list, this.page);
    this.selectTab(settings.get("url") && settings.get("apiKey") ? "maps" : "connection");
  }

  selectTab(tab) {
    this.tab = tab;
    this.offset = 0;
    this.query = { q: "", folder: "", sort: "path" };
    this.tabs.replaceChildren(
      ...TABS.map((name) =>
        h(
          "button",
          {
            type: "button",
            "aria-current": name === tab ? "page" : null,
            onclick: () => this.selectTab(name),
          },
          t(`Tab.${name}`)
        )
      )
    );
    this.toolbar.replaceChildren();
    this.startLoading();
    this.closePage();
    if (tab === "connection") {
      this.openPage(connectionForm(() => this.selectTab("maps")));
      return;
    }
    if (tab !== "campaign") this.buildFilters();
    this.load();
  }

  /** Show something in place of the list, which keeps its place underneath. */
  openPage(...content) {
    this.page.replaceChildren(...content);
    this.page.hidden = false;
    this.list.hidden = true;
  }

  closePage() {
    this.viewing.abort();
    this.page.hidden = true;
    this.page.replaceChildren();
    this.list.hidden = false;
  }

  buildFilters() {
    const folders = h("datalist", { id: "folders" });
    let timer;
    const search = (event) => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        // The tab may have changed while the GM was typing.
        if (event.target.isConnected) this.filter({ q: event.target.value });
      }, 300);
    };
    this.toolbar.replaceChildren(
      h("input", {
        type: "search",
        placeholder: t("Search"),
        "aria-label": t("Search"),
        oninput: search,
      }),
      h("input", {
        type: "search",
        list: folders.id,
        placeholder: t("Folder"),
        "aria-label": t("Folder"),
        onchange: (event) => this.filter({ folder: event.target.value }),
      }),
      select(
        {
          "aria-label": t("Sort.Label"),
          onchange: (event) => this.filter({ sort: event.target.value }),
        },
        ["path", "name", "added_at"].map((sort) => [sort, t(`Sort.${sort}`)])
      ),
      folders
    );
    this.loadFolders(folders, this.tab);
  }

  async loadFolders(list, tab) {
    try {
      const { groups } = await settings.createClient().json(`/${tab}/groups`);
      list.replaceChildren(
        ...groups.filter((group) => group.path).map((group) => h("option", { value: group.path }))
      );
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
    this.loading.abort();
    this.loading = new AbortController();
    for (const url of this.thumbnails.splice(0)) URL.revokeObjectURL(url);
    return this.loading.signal;
  }

  async load() {
    const signal = this.startLoading();
    this.pager.replaceChildren();
    this.grid.replaceChildren(hint(t("Loading")));
    try {
      const client = settings.createClient();
      const items = await (this.tab === "campaign"
        ? this.loadCampaign(client, signal)
        : this.loadLibrary(client, signal));
      if (signal.aborted) return;
      this.grid.replaceChildren(
        ...(items.length ? items.map((item) => this.card(client, item, signal)) : [hint(t("Empty"))])
      );
    } catch (error) {
      if (signal.aborted) return;
      this.grid.replaceChildren(
        problem(errorText(error)),
        h("button", { type: "button", onclick: () => this.selectTab("connection") }, t("Connection.Open"))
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
    const data = await client.json(`/${this.tab}`, { params, signal });
    if (!signal.aborted) this.buildPager(data.total);
    return data[this.tab].map((item) => ({
      kind: this.tab,
      id: item.id,
      name: titleOf(item.filename),
      thumbnail: item.has_thumbnail,
    }));
  }

  buildPager(total) {
    const last = Math.min(this.offset + PAGE_SIZE, total);
    if (total <= PAGE_SIZE) return;
    const turn = (direction) => () => {
      this.offset += direction * PAGE_SIZE;
      this.load();
    };
    this.pager.replaceChildren(
      h("button", { type: "button", disabled: this.offset === 0, onclick: turn(-1) }, t("Previous")),
      h("span", {}, t("Range", { first: this.offset + 1, last, total })),
      h("button", { type: "button", disabled: last >= total, onclick: turn(1) }, t("Next"))
    );
  }

  async loadCampaign(client, signal) {
    const campaigns = await client.json("/campaigns", { signal });
    if (signal.aborted || !campaigns.length) return [];
    if (!campaigns.some((campaign) => campaign.id === this.campaignId)) {
      this.campaignId = campaigns[0].id;
    }
    // Built once per visit, so changing it doesn't take the keyboard off it.
    if (!this.toolbar.hasChildNodes()) this.buildCampaignPicker(campaigns);
    const resources = await client.json(`/campaigns/${this.campaignId}/resources`, { signal });
    return resources
      .filter((resource) => resource.resource_type in RESOURCES)
      .filter((resource) => !this.revealed || resource.visibility !== "gm")
      .map((resource) => ({
        kind: RESOURCES[resource.resource_type],
        id: resource.resource_id,
        name: titleOf(resource.name),
        thumbnail: resource.has_thumbnail,
      }));
  }

  buildCampaignPicker(campaigns) {
    this.toolbar.replaceChildren(
      select(
        {
          "aria-label": t("Tab.campaign"),
          onchange: (event) => {
            this.campaignId = event.target.value;
            this.load();
          },
        },
        campaigns.map((campaign) => [campaign.id, campaign.name]),
        this.campaignId
      ),
      checkbox(t("Revealed"), {
        checked: this.revealed,
        onchange: (event) => {
          this.revealed = event.target.checked;
          this.load();
        },
      })
    );
  }

  card(client, item, signal) {
    const picture = h("span", { class: "picture" });
    if (item.thumbnail) this.loadThumbnail(client, item, picture, signal);
    const card = h(
      "button",
      { type: "button", class: "card", title: item.name, onclick: () => this.open(client, item, card) },
      picture,
      h("span", { class: "name" }, item.name)
    );
    return card;
  }

  /** Images can't send the API key themselves, so they are fetched and shown from memory. */
  async loadThumbnail(client, item, picture, signal) {
    try {
      const blob = await client.blob(`/${item.kind}/${item.id}/thumbnail`, { signal });
      if (signal.aborted) return;
      const url = URL.createObjectURL(blob);
      this.thumbnails.push(url);
      picture.replaceChildren(h("img", { src: url, alt: "" }));
    } catch {
      // The card keeps its name.
    }
  }

  open(client, item, card) {
    this.viewing = new AbortController();
    this.openPage();
    showDetails(this.page, client, item, card.querySelector(".picture").cloneNode(true), {
      back: () => {
        this.closePage();
        card.focus();
      },
      signal: this.viewing.signal,
    });
  }
}
