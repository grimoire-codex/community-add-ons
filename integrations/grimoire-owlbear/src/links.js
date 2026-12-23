/**
 * Share links: the public addresses players' browsers load pictures from.
 *
 * Each item gets one link of its own, found again by its label, so adding the
 * same map to five scenes doesn't leave five links to revoke.
 */

import { GrimoireError } from "./api.js";

export const LABEL = "Owlbear Rodeo";

/** Days a link can last, null for never. */
export const LIFETIMES = [null, 365, 90, 30, 7, 1];

const DAY = 24 * 60 * 60 * 1000;

/** Whether a link will still work `days` from now. */
export function outlasts(link, days, now = Date.now()) {
  if (!link.expires_at) return true;
  return days !== null && Date.parse(link.expires_at) >= now + days * DAY;
}

/** A link this extension made that can be used again. */
export function findReusable(links) {
  return links.find(
    (link) =>
      link.state === "active" &&
      link.label === LABEL &&
      !link.has_password &&
      !link.variant &&
      link.file_url
  );
}

/**
 * The address players load, on the server address the GM entered. Grimoire
 * builds `file_url` from its BASE_URL, which may be unset or internal.
 */
export function publicUrl(client, link) {
  if (!link.file_url) throw new GrimoireError("Http", "no share link address");
  const path = link.file_url.slice(link.file_url.lastIndexOf("/api/share/"));
  return client.url + path;
}

/**
 * A link to `type` (map or token) `id` that lasts at least `days`. A link that
 * exists already is only ever extended: other scenes may be using it.
 *
 * `created` tells a new link from one that was there before.
 */
export async function ensureLink(client, type, id, days) {
  const links = await client.json("/share-links", {
    params: { resource_type: type, resource_id: id },
  });
  const existing = findReusable(links);
  if (existing) {
    const link = outlasts(existing, days)
      ? existing
      : await client.json(`/share-links/${existing.id}`, {
          method: "PATCH",
          body: { expires_in_days: days },
        });
    return { link, created: false };
  }
  const link = await client.json("/share-links", {
    method: "POST",
    body: { resource_type: type, resource_id: id, label: LABEL, expires_in_days: days },
  });
  return { link, created: true };
}
