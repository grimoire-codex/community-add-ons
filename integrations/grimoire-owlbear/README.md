# Grimoire for Owlbear Rodeo

Browse your [Grimoire](https://github.com/hunter-read/grimoire) library from
inside an [Owlbear Rodeo](https://www.owlbear.rodeo) room, and add what you need to the scene:

- **Maps** go on the map layer, lined up with the scene's grid.
- **Tokens** go on the character layer, at the size you choose.
- **Campaign** lists the maps and tokens linked to one of your campaigns.

Only the GM can use it.

## Before you start

Owlbear Rodeo loads every picture in each player's own browser, straight from your
Grimoire server. So your server needs:

- an **https address your players can reach**. A home network address won't work.
- [share links](https://github.com/hunter-read/grimoire/blob/main/docs/sharing.md)
  turned on, and an account allowed to create them. GMs are by default.

If a login page such as Authelia or Cloudflare Access sits in front of Grimoire, let
`/api/` through without it. Players only need `/api/share/`.

**Adding something to a scene makes it public.** The extension creates a share link for
it, and anyone in the room can copy that address and open the file, without a Grimoire
account, until the link expires or you revoke it. Nothing else in your library is exposed.

## Install

In Owlbear Rodeo, open your profile, choose **Add Extension**, and paste this address:

```
https://grimoire-codex.github.io/community-add-ons/grimoire-owlbear/manifest.json
```

Then turn on **Grimoire Library** in your room's extensions.

## Connect

1. **Let the extension call Grimoire.** On your Grimoire server, set
   `CORS_ALLOWED_ORIGINS` and restart it. Separate several addresses with commas:

   ```yaml
   environment:
     CORS_ALLOWED_ORIGINS: "https://grimoire-codex.github.io"
   ```

2. **Create an API key.** In Grimoire, go to **Settings → Connections → API Keys** and
   give a new key **Read** on `maps`, `tokens` and `campaigns`, and **Read and write** on
   `share-links`. It needs nothing else. If you aren't an admin, ask one to turn on API
   keys for you first, under **Settings → People**.

3. **Enter both in Owlbear Rodeo.** Click the Grimoire icon at the top left of the room,
   and fill in **Connection**. **Test connection** shows which areas the key can read.

The address and key are kept in that browser only, so enter them again on another computer.

## Use

Open a scene, click the Grimoire icon, choose something, and add it.

- **Search** takes the same prefixes as Grimoire, such as `tag:forest`.
- **Versions** (gridless, night, Universal VTT) are offered when an item has them.
- **The grid comes from Grimoire.** If a map comes in at the wrong size, correct its grid
  on the map's page in Grimoire, then add it again.
- **PDF maps** add their first page, which is all a share link serves.
- **Walls, doors and lights** are not added, and neither are videos.

## Share links

Each map or token gets one link, labelled "Owlbear Rodeo", however many scenes it is in.
**Share link lasts** sets how long it works. Adding the same item again can extend its
link but never shortens it, because another scene may be using it.

When a link ends, the picture stops loading in every scene that uses it. Removing a
picture from a scene does not end its link: revoke it in Grimoire, under
**Settings → Connections → Share links**.

## Develop

Plain JavaScript, bundled with esbuild.

```bash
npm ci
npm test
npm run dev    # hosts it at http://localhost:5180/manifest.json
```

To try a change in a real room, install that address, and add `http://localhost:5180` to
`CORS_ALLOWED_ORIGINS`.

Merging to `main` publishes it to GitHub Pages. Raise `version` in `package.json` with
each change.
