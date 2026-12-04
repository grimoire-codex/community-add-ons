/** A small read-only client for Grimoire's REST API. Knows nothing about Foundry. */

/** `code` names a message in lang/en.json, under GRIMOIRE.Error. */
export class GrimoireError extends Error {
  constructor(code, detail = "") {
    super(detail || code);
    this.name = "GrimoireError";
    this.code = code;
    this.detail = detail;
  }
}

/** The server's address without a trailing slash or `/api`. Throws on anything but http(s). */
export function normalizeUrl(value) {
  const text = String(value ?? "").trim();
  if (!text) return "";
  let url;
  try {
    url = new URL(text);
  } catch {
    throw new GrimoireError("BadUrl");
  }
  if (!["http:", "https:"].includes(url.protocol)) throw new GrimoireError("BadUrl");
  return url.origin + url.pathname.replace(/\/+$/, "").replace(/\/api$/, "");
}

const STATUS_CODES = { 401: "BadKey", 403: "Forbidden", 404: "NotFound", 429: "TooMany" };

/** Browsers refuse http requests from an https page, except to this computer. */
function isMixedContent(url) {
  if (globalThis.location?.protocol !== "https:") return false;
  const { protocol, hostname } = new URL(url);
  return protocol === "http:" && !["localhost", "127.0.0.1", "[::1]"].includes(hostname);
}

export class GrimoireClient {
  constructor(url, key) {
    this.url = normalizeUrl(url);
    this.key = String(key ?? "").trim();
    if (!this.url || !this.key) throw new GrimoireError("NotConfigured");
  }

  async request(path, { params = {}, signal } = {}) {
    const url = new URL(`${this.url}/api${path}`);
    for (const [name, value] of Object.entries(params)) {
      if (value !== undefined && value !== null) url.searchParams.set(name, value);
    }
    let response;
    try {
      response = await fetch(url, {
        headers: { "X-API-Key": this.key },
        credentials: "omit",
        signal,
      });
    } catch (error) {
      if (error.name === "AbortError") throw error;
      // The browser doesn't say why a request failed: offline and a missing
      // CORS header look the same from here.
      throw new GrimoireError(isMixedContent(url) ? "MixedContent" : "Unreachable");
    }
    if (!response.ok) {
      const code = STATUS_CODES[response.status] ?? "Http";
      throw new GrimoireError(code, `${response.status} ${path}`);
    }
    return response;
  }

  async json(path, options) {
    const response = await this.request(path, options);
    try {
      return await response.json();
    } catch {
      // Grimoire's web app answers unknown addresses with its own page.
      throw new GrimoireError("NotGrimoire");
    }
  }

  async blob(path, options) {
    return (await this.request(path, options)).blob();
  }

  /** One page of maps, tokens or audio, as `{total, items}`. */
  async list(collection, params, signal) {
    const data = await this.json(`/${collection}`, { params, signal });
    return { total: data.total, items: data[collection] };
  }
}
