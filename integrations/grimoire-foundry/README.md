# Grimoire for Foundry VTT

Browse your [Grimoire](https://github.com/hunter-read/grimoire) library from
inside Foundry, and import what you need:

- **Maps** become scenes, with their grid, walls, doors, windows and lights.
- **Tokens** become an actor's portrait and token, including the character tokens
  from your Grimoire campaigns.
- **Audio** goes into a playlist. Saved playlists and soundboards import whole.

Files are copied into Foundry, under `grimoire/` in its data folder, so your
players never need access to Grimoire. Importing the same file again reuses the copy.

Made for Foundry v12, v13 and v14. Only GMs see it.

## Install

In Foundry, go to **Add-on Modules → Install Module**, and paste this manifest URL:

```
https://raw.githubusercontent.com/grimoire-codex/community-add-ons/main/integrations/grimoire-foundry/module.json
```

Then enable **Grimoire Library** in your world.

## Connect

1. **Let Foundry call Grimoire.** On your Grimoire server, set
   `CORS_ALLOWED_ORIGINS` to the address you open Foundry at, without a path, and
   restart it:

   ```yaml
   environment:
     CORS_ALLOWED_ORIGINS: "https://foundry.example.com"
   ```

   For the Foundry desktop app that is usually `http://localhost:30000`. Separate
   several addresses with commas.

2. **Create an API key.** In Grimoire, go to **Settings → Connections → API Keys**
   and give a new key **Read** on `maps`, `tokens`, `audio`, `campaigns` and
   `personal` (your saved playlists). It needs nothing else.

3. **Enter both in Foundry**, under **Game Settings → Configure Settings →
   Grimoire Library → Connect to Grimoire**. **Test connection** shows which areas
   the key can read.

The address and key are kept in that browser only, so enter them again on another
computer. Other modules in the same world run in the same page and could read the
key, which is why it should be read-only.

If Foundry is on `https`, Grimoire has to be too: browsers block the mix.

## Use

Click **Grimoire** at the top of the Scenes, Actors or Playlists sidebar, choose
something, and import it.

- **Search** takes the same prefixes as Grimoire, such as `tag:forest`.
- **Versions** (gridless, night, Universal VTT) are offered when a map has them. A
  map without walls starts on its Universal VTT version, if it has one.
- **Walls come from Grimoire.** Draw them on any image map in its
  [VTT editor](https://github.com/hunter-read/grimoire/blob/main/docs/uvtt-editor.md)
  first. Objects such as furniture become terrain walls: players see the object, but
  not what is behind it.
- **PDF maps** import one page at a time.

## Develop

Plain JavaScript, with no build step. To try a change, link this folder into
Foundry's `Data/modules/` as `grimoire-foundry`. Run the tests with:

```bash
node --test integrations/grimoire-foundry/tests/*.mjs
```

To release, raise `version` in `module.json` and the version in its `download`
address. Merging to `main` publishes it.
