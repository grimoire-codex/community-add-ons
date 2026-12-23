# Starfinder Player Core

Content for the [`starfinder-2e`](../../character-sheets/starfinder-2e/) sheet, from
*Starfinder Player Core* - the core rulebook:

| File | Entries | What it holds |
| --- | --- | --- |
| `ancestry.json` | 10 | Hit points, size, speed, boosts and flaw, languages, senses |
| `heritage.json` | 38 | Heritages, with the ancestry each belongs to ("Versatile" for those that belong to none) |
| `background.json` | 33 | Boosts, trained skills, lore and skill feat |
| `class.json` | 6 | HP a level, key attribute, starting proficiencies, trained and additional skills, spellcasting, level 1 features - Envoy, Mystic, Operative, Solarian, Soldier and Witchwarper |
| `feature.json` | 123 | Class features by level, and ancestry features |
| `feat.json` | 521 | Ancestry, class, general and skill feats, with actions, traits and prerequisites |
| `spell.json` | 151 | Spells and cantrips (rank 0), with traditions, casting, range, area, defense and heightening |
| `item.json` | 448 | Weapons, armor, gear, consumables and magic items, with level, price in credits, Bulk, traits, rarity and usage. Weapons add category, group, damage, hands, range, reload, capacity and expend; armor its AC bonus, Dex cap, check and Speed penalties, Strength, category and group; shields their AC bonus, Hardness, Hit Points and Broken Threshold |

The `item` type is this pack's own, declared in its `_meta.json` under
`content_types`. Grimoire shows it, read-only, in the Starfinder **Compendium** tab
on **1.12.0 or later**. Older Grimoire ignores the key and stores the entries as
written, so adding it to a published pack is safe.

## Where it comes from

The [Pathfinder Second Edition system for Foundry VTT](https://github.com/foundryvtt/pf2e)
also carries Paizo's Starfinder Second Edition rules content as JSON, recording each
item's book and licence. The pack takes **Starfinder Player Core only**, and only items
marked ORC. It was built at Foundry commit `312d70f4b2800b9ecf99e4fafab164eb904ca72b`.

```bash
git clone --filter=blob:none --sparse https://github.com/foundryvtt/pf2e.git
cd pf2e && git checkout 312d70f4b2800b9ecf99e4fafab164eb904ca72b
git sparse-checkout set packs/sf2e/ancestries packs/sf2e/ancestry-features \
    packs/sf2e/heritages packs/sf2e/backgrounds packs/sf2e/classes \
    packs/sf2e/class-features packs/sf2e/feats packs/sf2e/spells \
    packs/sf2e/equipment static/lang
# then, from this repository
python3 scripts/foundry-pf2e/import_pf2e.py /path/to/pf2e --system sf2e
python3 scripts/build_index.py
```

That one run writes **both** Starfinder packs, [`sf2e-player-core`](../sf2e-player-core/)
and [`sf2e-tech-core`](../sf2e-tech-core/), from one shared id namespace, so the two
never reuse each other's ids. Without `--system sf2e` the same converter rebuilds
[`pf2e-player-core`](../pf2e-player-core/).

Foundry's descriptions are HTML with its own inline macros. The importer turns
them into plain paragraphs: `@Damage[6d6[fire]]` becomes "6d6 fire",
`@Check[reflex|dc:20|basic]` becomes "DC 20 basic Reflex", an action macro becomes the
action's name (`[[/act make-an-impression]]` reads "Make an Impression"), a roll formula
is said in words (`floor(@actor.level/2)` reads "half your level, rounded down"), a
link reads as its own label or the item or creature it names, and a bare link to
Foundry's own rules pages or effect items is dropped.

## Rules text only

Paizo licenses Starfinder's rules under ORC but keeps its world - planets, factions,
deities, the Drift - as Reserved Material. So the pack carries rules text only:

- An ancestry's or class's description is a summary of what it gives (hit points,
  boosts, languages, starting proficiencies), not the book's colour text.
- A background, heritage, feature or feat loses the colour sentences it opens with.
  The trim stops at the first sentence that states a rule, so a rule is never cut;
  some colour sharing a sentence with a rule survives.
- Any sentence, list item, table row or section naming the setting is dropped, and
  any entry named after a reserved term is left out entirely. The terms live in
  [`scripts/foundry-pf2e/reserved/`](../../scripts/foundry-pf2e/reserved/): Starfinder
  uses `sf2e.txt` and `pf2e.txt` together, since the two games share planes and an
  afterlife.
- A sentence that states a rule keeps its rule. Only the phrase naming the setting
  goes: an example in brackets, a "such as" tail, one of two conditions, a last item in
  a list. When the phrase scopes the rule and cannot go without changing it, the whole
  entry is left out and listed below. So is an entry that loses every sentence of its
  rule, with nothing left but colour. A kept entry with an empty description stops the
  build.
- Gear often has no rule prose beyond `Upgrades: 1`, so an item is left out for
  being colour alone only when a dropped sentence had rule words in it. The Laser
  Pistol loses "the most popular sidearm in the Pact Worlds" and keeps its stats.
  Aeon Rifle and Shooting Starknife lose a colour sentence that only looks like a rule; the
  converter lists those by name.

Left out by name (a name matching a reserved term):

| Entry | Kind | Term |
| --- | --- | --- |
| Brutaris Player | background | Brutaris |
| Damoritosh's Claw | feat | Damoritosh |
| Damoritosh's Grip | feat | Damoritosh |
| Drift Blink | feat | Drift |
| Drift Hop | feat | Drift |
| Drift Strike | feat | Drift |
| Drift-Touched | feat | Drift |
| Frequent Drifter | feat | Drifter |
| Meyel's Melody | feat | Meyel |
| Revitalized by the Drift | feat | Drift |
| Starfinder Field Agent Dedication | feat | Starfinder |
| Starfinder Provisions | feat | Starfinder |
| Swarm Evolution | feat | Swarm |
| Triune's Chosen | feat | Triune |
| Gap Influenced | feature | Gap |
| Akitonian Kasatha | heritage | Akitonian |
| Akitonian Ysoki | heritage | Akitonian |
| Golarion Survivor Human | heritage | Golarion |
| Kasath Survivalist | heritage | Kasath |
| Meyel's Chosen Pahtra | heritage | Meyel |
| Swarm Exile Shirren | heritage | Swarm |
| Abadarcorp Travel Suit | item | Abadarcorp |
| Aucturnite Chakram | item | Aucturnite |
| Kyokor Plating | item | Kyokor |
| Skyfire Armor | item | Skyfire |
| Skyfire Sword | item | Skyfire |
| Veskarium Imperial Plate | item | Veskarium |
| Forge Drift Beacon | spell | Drift |
| Skyfire Wings | spell | Skyfire |

Left out because a sentence that states its rule names the setting and the rule cannot be kept without it:

| Entry | Kind | Term in the rule |
| --- | --- | --- |
| Cosmic Traveler | feat | Drift |
| Disciple of the Cycle | feat | Skyfire |
| Grandmother's Lore | feat | Lao Shu Po |
| Spectra Ascendant | feat | Drift |
| Prismeni | heritage | Drift |
| Seek the Stars | spell | Pact Worlds |

Left out by requirement - an entry that requires one left out above goes with it:

| Entry | Kind | Requires |
| --- | --- | --- |
| Always on Alert | feat | Starfinder Field Agent Dedication |
| Mission Briefing | feat | Starfinder Field Agent Dedication |
| Scrub Psyche | feat | Gap Influenced |
| Swap Upgrades | feat | Starfinder Field Agent Dedication |
| Veteran Trap Finder | feat | Mission Briefing |

Some entries keep their rule and lose only a field or a phrase: the Ysoki have no
*Akitonian*, the Barathu and Lashunta no *Brethedan* or *Castrovelian*, and the
Spacefarer background no *Drift Lore*. Consecrate, Raise Dead, Resurrect and
Skittermander Lore are among those that lose a phrase and keep what they do.

Kept on purpose: ancestry names (kasatha, lashunta, vesk, ysoki, shirren and so on),
as `pf2e-player-core` keeps its own; *infosphere*, used as a common noun; the
*Akashic Record*, whose sentences are the connection's own rules; and *grandmother*,
an ordinary word, in Grandmother's Favorite.

## Licence

**ORC License.** The pack's `attribution` carries the ORC notice and Paizo's
attribution for *Starfinder Player Core* verbatim, and Grimoire shows it wherever the
content appears.

- <https://paizo.com/orclicense>

Starfinder is a trademark of Paizo Inc., which is Reserved Material under the ORC
License; this pack is not published, endorsed, or specifically approved by Paizo.
Foundry's code is Apache-2.0; its artwork is not used. **Text only** - no art,
logos or page images.
