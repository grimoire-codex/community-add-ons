/** A small client for Grimoire's REST API. Knows nothing about Owlbear Rodeo. */

/** `code` names a message in strings.js, under Error. */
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

/** Grimoire's own explanation of an error, when it gave one in words. */
async function detailOf(response) {
  try {
    const { detail } = await response.json();
    return typeof detail === "string" ? detail : "";
  } catch {
    return "";
  }
}

export class GrimoireClient {
  constructor(url, key) {
    this.url = normalizeUrl(url);
    this.key = String(key ?? "").trim();
    if (!this.url || !this.key) throw new GrimoireError("NotConfigured");
  }

  async request(path, { method = "GET", params = {}, body, signal } = {}) {
    const url = new URL(`${this.url}/api${path}`);
    for (const [name, value] of Object.entries(params)) {
      if (value !== undefined && value !== null) url.searchParams.set(name, value);
    }
    const headers = { "X-API-Key": this.key };
    if (body) headers["Content-Type"] = "application/json";
    let response;
    try {
      response = await fetch(url, {
        method,
        headers,
        body: body && JSON.stringify(body),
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
      throw new GrimoireError(code, (await detailOf(response)) || `${response.status} ${path}`);
    }
    return response;
  }

  async json(path, options) {
    const response = await this.request(path, options);
    try {
      return await response.json();
    } catch (error) {
      if (error.name === "AbortError") throw error;
      // Grimoire's web app answers unknown addresses with its own page.
      throw new GrimoireError("NotGrimoire");
    }
  }

  async blob(path, options) {
    return (await this.request(path, options)).blob();
  }
}
