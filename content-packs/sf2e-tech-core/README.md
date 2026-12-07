# Starfinder Tech Core

Content for the [`starfinder-2e`](../../character-sheets/starfinder-2e/) sheet, from
*Starfinder Tech Core* - the second core rulebook. Install it alongside
[`sf2e-player-core`](../sf2e-player-core/) for the full core game: their class lists
complete each other, Mechanic and Technomancer joining Envoy, Mystic, Operative,
Solarian, Soldier and Witchwarper. Ancestry and feat entries from the two packs are
each other's companions, never duplicates.

| File | Entries | What it holds |
| --- | --- | --- |
| `ancestry.json` | 3 | Hit points, size, speed, boosts and flaw, languages, senses - Living Hologram, SRO and Verthani |
| `heritage.json` | 19 | Heritages, with the ancestry each belongs to ("Versatile" for those that belong to none) |
| `background.json` | 15 | Boosts, trained skills, lore and skill feat |
| `class.json` | 2 | HP a level, key attribute, starting proficiencies, trained and additional skills, spellcasting, level 1 features - Mechanic and Technomancer |
| `feature.json` | 41 | Class features by level, and ancestry features |
| `feat.json` | 321 | Ancestry, class, general and skill feats, with actions, traits and prerequisites |
| `spell.json` | 97 | Spells and cantrips (rank 0), with traditions, casting, range, area, defense and heightening |

## Where it comes from

The [Pathfinder Second Edition system for Foundry VTT](https://github.com/foundryvtt/pf2e)
also carries Paizo's Starfinder Second Edition rules content as JSON, recording each
item's book and licence. The pack takes **Starfinder Tech Core only**, and only items
marked ORC. It was built at Foundry commit `6b1bc5fd06080261a9ace4ab31307a9173a65f33`.

```bash
git clone --filter=blob:none --sparse https://github.com/foundryvtt/pf2e.git
cd pf2e && git checkout 6b1bc5fd06080261a9ace4ab31307a9173a65f33
git sparse-checkout set packs/sf2e/ancestries packs/sf2e/ancestry-features \
    packs/sf2e/heritages packs/sf2e/backgrounds packs/sf2e/classes \
    packs/sf2e/class-features packs/sf2e/feats packs/sf2e/spells
# then, from this repository
python3 scripts/foundry-pf2e/import_pf2e.py /path/to/pf2e --system sf2e
python3 scripts/build_index.py
```

That one run writes **both** Starfinder packs, [`sf2e-player-core`](../sf2e-player-core/)
and [`sf2e-tech-core`](../sf2e-tech-core/), from one shared id namespace, so an id can
never appear in both; `scripts/build_index.py` checks that and fails the build if one
ever does. Without `--system sf2e` the same converter rebuilds
[`pf2e-player-core`](../pf2e-player-core/).

Foundry's descriptions are HTML with its own inline macros. The importer turns
them into plain paragraphs: `@Damage[6d6[fire]]` becomes "6d6 fire",
`@Check[reflex|dc:20|basic]` becomes "DC 20 basic Reflex", and links to Foundry's
own rules pages are dropped.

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
  [`scripts/foundry-pf2e/reserved/sf2e.txt`](../../scripts/foundry-pf2e/reserved/sf2e.txt),
  seeded from the Reserved Material notices of the two books and from setting terms
  in Foundry's data at the commit above, then extended with what upstream review
  and a sweep of the packs' output found still getting through.

Left out by name (a name matching a reserved term):

| Entry | Kind | Term |
| --- | --- | --- |
| Akitonian Activist | background | Akitonian |
| Akiton Battery Hack | feat | Akiton |
| Drift Racer | feat | Drift |
| Tashtari Cluster | feat | Tashtari |
| Summon Drift Prophet | spell | Drift |

The follow-up review added one term to this pack - *Tashtari*, a species of the
setting, the laser wolves of the bestiary - and left one entry out by it: the
Technomancer feat *Tashtari Cluster*, whose rules description never mentions the
species, so the name was all it carried. Four other capitalised candidates were
looked at and kept: *FORTRUN*, one of the Technomancer's four programming-language
mechanics - a class option's label, its in-world backstory (designed by AbadarCorp)
already trimmed or scrubbed by the *Abadar* term; *GG-OS Frame*, one of the
cyborg's three frame-lineage feats, a model designation naming no setting entity,
the pack carrying only its rules; and the coined feat names *Naknight Form* - a
nanite-armour portmanteau - and *Alakablam* - an incantation - with no in-world
referent in the data. Three entries kept their names but lost the sentences
naming the setting, and one lost a field: the Verthani ancestry's languages are
Common, without *Vercite*, the language named after the planet Verces. The
Aeonheart Living Hologram heritage keeps its resonant-power rule but loses the two
sentences naming the Azlanti - one of them also carried the rule to pick human
ancestry feats, which goes with it. The Devotional Verthani heritage keeps its
religious-symbol rule but loses the sentence offering *Oras Lore* and *Green
Faith Lore* as examples of the Lore it grants. And Keeper of Traditions loses
every one of its sentences, each naming Verces or the Pure Ones, so its
description is empty. The borderline calls upstream review asked about - *Skyfire
Wings*, the *Song of the Spheres* in the Remix spell, and Brutaris Player - are
all entries of the other pack and are recorded in its README, along with the
sweep term *Meyel*, the pahtra ancestral goddess, and the *Akashic Record* and
*Grandmother's* keeps.

## Licence

**ORC License.** The pack's `attribution` carries the ORC notice and Paizo's
attribution for *Starfinder Tech Core* verbatim, and Grimoire shows it wherever the
content appears.

- <https://paizo.com/orclicense>

Starfinder is a trademark of Paizo Inc., which is Reserved Material under the ORC
License; this pack is not published, endorsed, or specifically approved by Paizo.
Foundry's code is Apache-2.0; its artwork is not used. **Text only** - no art,
logos or page images.
