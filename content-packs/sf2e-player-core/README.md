# Starfinder Player Core

Content for the [`starfinder-2e`](../../character-sheets/starfinder-2e/) sheet, from
*Starfinder Player Core* - the core rulebook:

| File | Entries | What it holds |
| --- | --- | --- |
| `ancestry.json` | 10 | Hit points, size, speed, boosts and flaw, languages, senses |
| `heritage.json` | 39 | Heritages, with the ancestry each belongs to ("Versatile" for those that belong to none) |
| `background.json` | 33 | Boosts, trained skills, lore and skill feat |
| `class.json` | 6 | HP a level, key attribute, starting proficiencies, trained and additional skills, spellcasting, level 1 features - Envoy, Mystic, Operative, Solarian, Soldier and Witchwarper |
| `feature.json` | 123 | Class features by level, and ancestry features |
| `feat.json` | 525 | Ancestry, class, general and skill feats, with actions, traits and prerequisites |
| `spell.json` | 152 | Spells and cantrips (rank 0), with traditions, casting, range, area, defense and heightening |

## Where it comes from

The [Pathfinder Second Edition system for Foundry VTT](https://github.com/foundryvtt/pf2e)
also carries Paizo's Starfinder Second Edition rules content as JSON, recording each
item's book and licence. The pack takes **Starfinder Player Core only**, and only items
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
| Golarion Survivor Human | heritage | Golarion |
| Akitonian Kasatha | heritage | Akitonian |
| Swarm Exile Shirren | heritage | Swarm |
| Akitonian Ysoki | heritage | Akitonian |
| Kasath Survivalist | heritage | Kasath |
| Meyel's Chosen Pahtra | heritage | Meyel |
| Gap Influenced | feature | Gap |
| Brutaris Player | background | Brutaris |
| Drift-Touched | feat | Drift |
| Triune's Chosen | feat | Triune |
| Drift Blink | feat | Drift |
| Frequent Drifter | feat | Drifter |
| Drift Strike | feat | Drift |
| Drift Hop | feat | Drift |
| Revitalized by the Drift | feat | Drift |
| Swarm Evolution | feat | Swarm |
| Damoritosh's Claw | feat | Damoritosh |
| Damoritosh's Grip | feat | Damoritosh |
| Starfinder Field Agent Dedication | feat | Starfinder |
| Starfinder Provisions | feat | Starfinder |
| Meyel's Melody | feat | Meyel |
| Forge Drift Beacon | spell | Drift |
| Skyfire Wings | spell | Skyfire |

Left out by requirement - an entry that requires one left out above goes with it,
so the whole Starfinder Field Agent archetype leaves, not just its dedication.
Scrub Psyche leaves with it too: its prerequisite, the Gap Influenced paradox,
was left out by name, and Foundry writes that prerequisite in lower case, which
the requirement match now ignores:

| Entry | Kind | Requires |
| --- | --- | --- |
| Always on Alert | feat | Starfinder Field Agent Dedication |
| Mission Briefing | feat | Starfinder Field Agent Dedication |
| Swap Upgrades | feat | Starfinder Field Agent Dedication |
| Veteran Trap Finder | feat | Mission Briefing |
| Scrub Psyche | feat | Gap Influenced paradox |

Entries were kept even though a field named the setting, and lost that field or
sentence instead: the Ysoki's languages are Common and Ysoki, without *Akitonian*,
and the Barathu and Lashunta lose the languages named after their planets -
*Brethedan* and *Castrovelian*; the Spacefarer background keeps no lore, where the
book gives it *Drift Lore*. Where a sentence naming the setting states a rule, that
sentence goes too even though the entry stays: the Defiant Shirren heritage keeps
its benefit and its Rebellious Defiance action without naming the Swarm, and
Scatter Thoughts keeps its rule without the Swarm lead-in. The Remix spell keeps
its Quickened rule without the *Song of the Spheres* lead-in, and Disciple of the
Cycle keeps its rule without the sentence granting it *Skyfire Wings* and
*Entropy Strike* - its "each of these occult innate spells" is left pointing at
nothing. The Specialty Crafting feat keeps its specialties table and rules
without its *Abadarcorp* travel-suit example, now that the term covers the
corporation's name as well as the deity's.

Upstream review flagged three terms as borderline, and each was looked at in the
books and the setting behind them. *Skyfire Wings* is left out: *Skyfire* is the
Skyfire Legion's - a mercenary faction of the setting since the first Starfinder
core rulebook - and the spell name takes that word the way the Swarm and Drift
entries do, no ordinary use of the word appearing elsewhere in the two ORC books
the converter reads. *The Song of the Spheres* is reserved - it is the goddess Desna's epithet
and the name of the cosmic force the Rhythm connection channels - while the Remix
spell itself stays, its name naming no reserved term. The Brutaris Player
background is left out: *brutaris* is a sport invented for the setting, and the
background is named after it. A sweep of both packs' output for capitalised names
that are not game terms added *Meyel*, the pahtra ancestral goddess, whose name
two entries carry, and left these alone: the *cycle* solarian trait and *cycle*
in ordinary use - a mechanic of the class, not the kasathan philosophy of the same
name; the *infosphere*, the setting's net, used as a common noun and naming the
Infosphere Director class feature and the Infosphere Lore skill; *damaya* and
*Korasha*, the lashunta heritages' subtype labels; and the *aeon stone*, an item
of the living hologram rules. The follow-up review's candidates were looked at
one by one too. *Grandmother's Lore* and *Grandmother's Favorite* keep their
names - the owner ruled that *grandmother* is a standard dictionary word, harder
to argue is specific to any system. The *Akashic Record* stays as well: it is
the public-domain theosophical repository of all knowledge the Akashic connection
draws on, and the sentences naming it are the connection's own rules - its
Harmony and the effects of four spells - so denying it would take rules out
rather than setting; the Starfinder-specific dressing (a library on the Astral
Plane, the Akashic Society) belongs to books the converter does not read. The
five Tech Core candidates are recorded in that pack's README. The bare
*Starfinder* term, finally, matches the
trademark's uses in entry names and nowhere else: the two books carry the word in
no other entry name or sentence, and the book titles the converter filters on are
not copied into the packs.

## Licence

**ORC License.** The pack's `attribution` carries the ORC notice and Paizo's
attribution for *Starfinder Player Core* verbatim, and Grimoire shows it wherever the
content appears.

- <https://paizo.com/orclicense>

Starfinder is a trademark of Paizo Inc., which is Reserved Material under the ORC
License; this pack is not published, endorsed, or specifically approved by Paizo.
Foundry's code is Apache-2.0; its artwork is not used. **Text only** - no art,
logos or page images.
