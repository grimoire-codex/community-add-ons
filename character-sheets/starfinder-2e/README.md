# Starfinder 2e

A character sheet for **Starfinder Second Edition**, with a custom HTML layout.

## What it covers

Four pages: **Character**, **Feats & Features**, **Spells** and **Gear & Notes**.

- **Proficiency ranks** that add your level only once you are trained - which
  is the thing most sheets get wrong. An untrained check stays flat as you
  level; a trained one scales.
- **Six attribute modifiers** (not scores), **Perception**, the **three saves**,
  **class DC** and **armor class**, each with its rank
- **The eighteen skills**, each with an untrained / trained / expert / master /
  legendary dropdown and its modifier worked out - **Computers** keyed to
  Intelligence and **Piloting** to Dexterity - plus two Lore skills
- **Strikes** with **range, ammunition, capacity and expend**, so a weapon's
  magazine and how each shot spends it sit on the row
- **Hit points**, dying as boxes, wounded, doomed and hero points
- **Spellcasting**: spell DC and attack, spell slots by rank as boxes to tick,
  cantrips and focus points. The **Spells** page appears only while the
  character's class casts spells
- **Feats**, **class and ancestry features** and **spells** as lists whose rows
  open to their full text
- Strikes, conditions, equipment with **bulk** against a `5 + Strength` limit
  and a count of invested items, **credits** and notes

On a phone the sheet has its own layout, `starfinder-2e.mobile.html` and
`.mobile.css`, with the same content in one column across eight tabs:
**Main** (hit points, dying, wounded and doomed, hero points, armor class,
Perception, saves, attribute modifiers and conditions - what a turn reaches
for), **Skills** (every skill with its rank, then the two Lores), **Combat**
(strikes, each weapon a card so all eight columns stay readable, then class DC
and speed, then armor details and proficiencies), **Feats**, **Spells** (DC,
attack, slots and focus points, then tradition and caster level - hidden for a
non-caster), **Gear** (equipment, bulk and invested items, then credits),
**Bio** (name, ancestry, class and the rest, level and XP) and **Notes**.

## With the Starfinder Player Core pack

Install the [`sf2e-player-core`](../../content-packs/sf2e-player-core/) pack and
picks fill the sheet in. The packs are added separately from this sheet:

| Pick | What it does |
| --- | --- |
| Ancestry | Adds its ancestry features; sets size, speed, senses and languages, and its hit points |
| Heritage | Warns if it belongs to a different ancestry |
| Background | Trains its skill (or asks which, where there is a choice); adds its skill feat; fills in its Lore |
| Class | Trains its skills and asks for the rest; adds its level 1 features; sets Perception, saves, armor proficiency, key attribute, hit points a level and spellcasting. A class with more than one key attribute, such as Witchwarper, leaves the choice to you and shows the options beside it |

Maximum hit points are the ancestry's hit points plus, for every level, the
class's hit points plus your Constitution modifier. A caster's spell slots follow
the full-caster table: two of a new rank when you first reach it, three from the
next level, and one 10th-rank slot at 19th.

**Every value can be set by hand.** A value filled in from a pick shows a link
marker; type over it and it is yours, and the marker resets it. Nothing needs the
pack - with no content installed, every field is a plain field and every list
takes custom entries. Attribute boosts are yours to apply: the sheet records the
resulting modifiers, and warns if one is above +4 at 1st level.

Ability fields hold **modifiers**, not scores, which is how second-edition
character sheets are normally filled in.

## Licence

Starfinder Second Edition's rules are available under the **ORC License**.

The credit Grimoire displays, reproduced in `attribution`:

> This product is based on the Starfinder Second Edition rules, published by
> Paizo Inc. under the ORC License. Starfinder is a trademark of Paizo Inc. See
> https://paizo.com/orclicense.

- Licence: <https://paizo.com/orclicense>

This wording follows the ORC notice Paizo publishes - the same source
`pathfinder-2e` uses. The sheet reproduces the structure of a character, not
rules text, and includes no artwork, logos or printed-sheet trade dress.

## Credits

This sheet is adapted from the
[`pathfinder-2e`](../pathfinder-2e/) sheet by Hunter Read
([`hunter-read`](https://github.com/hunter-read)): its data model, its desktop
and phone layouts, and its README are the base this sheet was built on.
