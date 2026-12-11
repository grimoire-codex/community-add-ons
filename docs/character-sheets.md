# Character sheet reference

Everything a character sheet can use: every top-level key, field type, field
property, formula function, layout directive, HTML tag and CSS property Grimoire
accepts. For a walkthrough of adding a sheet to this repository, start with
[`character-sheets/README.md`](../character-sheets/README.md). For the content a
sheet draws from, see [`content-packs/README.md`](../content-packs/README.md).

Nothing in a sheet executes. Formulas are parsed by a small hand-written parser,
never `eval`ed; a custom layout is parsed into a tree and drawn as components,
never inserted as HTML; a stylesheet is filtered and scoped to the sheet. Each
of these is checked when the sheet is **installed**, so a sheet that would break
is refused with a message naming the problem rather than drawing wrong at the
table.

The machine-readable version of this page is
[`schema/character-sheet.schema.json`](../schema/character-sheet.schema.json).
Point your editor at it (`"$schema": "../../schema/character-sheet.schema.json"`)
for completion and inline errors.

## Contents

- [Top-level keys](#top-level-keys)
- [Fields](#fields)
- [Computed values](#computed-values)
- [Formulas](#formulas)
- [Function reference](#function-reference)
- [Defaults, conditions and validators](#defaults-conditions-and-validators)
- [Content types](#content-types)
- [What a pick does: `on_pick`](#what-a-pick-does-on_pick)
- [Simple layout](#simple-layout)
- [Custom HTML layout](#custom-html-layout)
- [Stylesheet](#stylesheet)
- [Mobile layout](#mobile-layout)
- [Limits](#limits)

## Top-level keys

| Key | Required | What it is |
| --- | --- | --- |
| `id` | yes | Lowercase letters, digits, and single `-` or `_` (`dnd-5e-2024`). Matches the directory name. A character stores this id, so **never change it** once published |
| `name` | yes | Shown in the sheet catalogue and on every character |
| `version` | | Semver (`1.2.0`), shown in the catalogue. Bump it on every change |
| `system` | | The game's name, for grouping |
| `description` | | One or two sentences for the catalogue |
| `author` | | Who wrote the sheet |
| `homepage` | | A link for the game or the sheet |
| `license`, `license_url`, `attribution` | | The game's licence. `attribution` is shown verbatim and is required once `license` is set - see [Licensing](../character-sheets/README.md#licensing) |
| `grimoire_min_version` | | The oldest Grimoire release the sheet works with |
| `fields` | | What a character stores. See [Fields](#fields) |
| `computed` | | What is worked out from them. See [Computed values](#computed-values) |
| `validators` | | Warnings the sheet raises. See [Validators](#validators) |
| `content_types` | | The shape of catalog content the sheet picks from. See [Content types](#content-types) |
| `name_field` | | A `text` field that holds the character's name. See [The character's name](#the-characters-name) |
| `layout` | | A simple layout of titled sections. See [Simple layout](#simple-layout) |
| `layout_file` / `layout_html` | | A custom HTML layout, as a sibling file (preferred) or an inline string |
| `styles_file` / `styles` | | Its stylesheet, as a sibling file (preferred) or an inline string |
| `mobile_layout_file` / `mobile_styles_file` | | A second layout and stylesheet for phones. Found by convention as `<id>.mobile.html` / `<id>.mobile.css`, so most sheets never set these. See [Mobile layout](#mobile-layout) |

With neither `layout` nor a custom layout, Grimoire lists every field in
declaration order under one heading - a perfectly good sheet for a rules-light
game.

## Fields

`fields` is an object keyed by field name. A name starts with a letter or `_`
and holds only letters, digits and underscores (`str_mod`, not `str-mod`),
because formulas refer to fields by name.

### Properties every field takes

| Property | What it does |
| --- | --- |
| `type` | One of the types below. Defaults to `text` |
| `label` | What the sheet shows. Defaults to the field name |
| `default` | The value a new character starts with |
| `default_from` | A formula giving the field its value until the player sets one. See [`default_from`](#default_from) |
| `visible_if` | A formula; the field is drawn only while it is true. See [`visible_if`](#visible_if) |
| `placeholder` | Hint text in an empty `text` or `textarea` |

### Field types

| Type | Stores | Extra properties |
| --- | --- | --- |
| `text` | A string | `placeholder` |
| `textarea` | A string, several lines | `rows` (height, default 4), `placeholder` |
| `number` | A number | `min`, `max` |
| `checkbox` | `true` / `false` | |
| `select` | One of its options | `options` (required) |
| `multiselect` | A list of its options | `options` (required) |
| `list` | Rows of typed columns - an inventory, a weapon table | `columns` (required), `add_label`, `empty_text` |
| `content_ref` | One picked catalog entry - a class, a species | `content_type` (required), `on_pick`, `allow_freeform`, `per_entry_fields` |
| `content_list` | Many picked catalog entries - spells, feats | `content_type` (required), `allow_freeform`, `per_entry_fields`, `display_columns`, `add_label`, `empty_text` |
| `image` | A picture the player uploads - a coat of arms, a ship. Needs Grimoire 1.10.0 | |

**`min` and `max` clamp rather than reject.** A score of 25 on a sheet capped at
20 saves as 20; refusing to save a whole character over one box would lose the
player's work.

**`options`** is a list of plain values (`["Str", "Dex"]`) or objects
(`[{ "value": "str", "label": "Strength" }]`). A `select` or `multiselect`
without options is refused.

### Pictures: `image` fields

```json
"coat_of_arms": { "type": "image", "label": "Coat of Arms" }
```

An `image` field is a box the player puts a picture in - PNG, JPEG, WebP or
GIF, up to 5 MB, the same as the character's art. Place it with `<g-field>`
like any other field; the owner gets add, replace and remove buttons, and
everyone else sees the picture. The whole picture is shown, letterboxed to fit,
so an emblem is never cropped. Size the box from the stylesheet through the
`gc-image` class (it is square by default):

```css
.heraldry .gc-image { aspect-ratio: 3 / 4; }
```

Rules that keep it a picture and nothing else:

- It is a field on the character only - not a `list` column, a content type's
  property or a `per_entry_fields` entry - and takes no `default` or
  `default_from`.
- No formula, condition or validator can read it: its value is the stored
  file's name, which means nothing to a sum.
- Saving the sheet never sets it; only an upload does. A sheet update that
  drops the field deletes the picture.

The character's own art is not a field: place it with
[`<g-portrait>`](#directives).

### `list` columns

```json
"equipment": {
  "type": "list", "label": "Equipment", "add_label": "Add item",
  "columns": [
    { "key": "item", "label": "Item", "flex": 3 },
    { "key": "qty", "label": "Qty", "type": "number", "min": 0, "default": 1 },
    { "key": "mass", "label": "Mass", "type": "number", "min": 0 },
    { "key": "equipped", "label": "Worn", "type": "checkbox" }
  ]
}
```

Each column takes `key` (required, an identifier), `label`, `type` (`text`,
`number`, `checkbox`, `select` or `textarea` - not another `list`), `options`
for a select, `min`/`max` for a number, `default` for new rows, `default_from`
to work the cell out from the sheet (see [below](#a-list-column-worked-out-per-row)),
and `flex` for its relative width. Up to 20 columns, and 500 rows per character.

`"readonly": true` shows a column's cells without letting the player type into
them, in the list and inside a [`<g-repeat>`](#directives) - for a record the
sheet writes itself, such as what a level gained gave. The rest of the row, and
adding, moving and removing rows, stay the player's. It is a view setting, not
a lock: what is written there is still saved. Needs Grimoire 1.12.0 or later;
older ones ignore it.

A list stores an array of row objects keyed by column:
`[{ "item": "Rope", "qty": 1, "mass": 1, "equipped": false }]`. The list
functions - [`count_where`](#function-reference), `sum_where`, `column`,
`sum_qty`, `at` - read it.

### Catalog fields: `content_ref` and `content_list`

A catalog field opens a searchable browser over the entries of one
[content type](#content-types). It stores a **reference**, never a copy:

```json
{ "_ref": "fireball", "_source": "srd", "_per": { "prepared": true } }
```

so an erratum to the entry reaches every character who picked it. A reference
to an entry that is not installed still saves and still opens; the sheet shows
it as missing.

| Property | What it does |
| --- | --- |
| `content_type` | Which of the sheet's `content_types` it picks from. Required |
| `allow_freeform` | Adds an **Add custom** button, so the player can add an entry the catalog lacks. It is stored inline as `{ "_inline": true, "name": "…", … }` with the content type's own properties |
| `per_entry_fields` | The character's own notes on each pick - prepared, equipped, uses left. An object of ordinary field definitions, stored under `_per` |
| `display_columns` | `content_list` only. Draws the list as a table of the entries' own properties: `["level", "range"]`, or `[{ "key": "level", "label": "Lvl" }]` |
| `add_label`, `empty_text` | The add button's text, and what an empty list says |
| `entry_note` | A [formula](#formulas) shown beside each entry's name in the catalog browser, for what the player picks by that the name does not say - a weapon's mastery, a feat's prerequisite. It reads the candidate as `entry` beside the character's own fields and computed values: `"len(entry.mastery) ? entry.mastery : ''"`. Text or a number is shown; an empty or failed result shows nothing. A property the entry lacks reads as `0`, so guard it with `len()` as here. Needs Grimoire 1.12.0 or later; older ones ignore it |
| `on_pick` | `content_ref` only. Rules that run when the player picks. See [`on_pick`](#what-a-pick-does-on_pick) |

The player's `_per` notes win over the entry's own values when a formula reads
the entry, so `count_refs(spells, 'prepared')` counts what the player ticked.

**Every sheet must work with no content installed.** A catalog field with
nothing installed is still a field: `allow_freeform` lets the player type
entries in, `ref()` reads as empty, and a `default_from` falls back to its
`default`.

### The character's name

`"name_field": "hero_name"` names a `text` field that holds the character's
name. It starts as the name the player gave when creating the character, and
renaming either one renames the other, so the character list and the sheet
agree.

## Computed values

`computed` is an object keyed by name, each a formula and a label:

```json
"computed": {
  "str_mod": { "formula": "floor((strength - 10) / 2)", "label": "STR Mod" },
  "attack": { "formula": "signed(str_mod + prof)", "label": "Attack" },
  "prof": { "formula": "2 + floor((level - 1) / 4)", "label": "Proficiency" }
}
```

- A computed name cannot also be a field name.
- A computed value may use others, declared in any order - they are worked out
  in as many passes as the chain needs (up to 12), so a cycle stops rather than
  spins.
- Computed values are **never stored**. They are worked out every time the
  sheet is read, so fixing a formula in a new version corrects every existing
  character.
- **The player can override any computed value**, and everything built on it
  follows. That is a Grimoire rule, not something a sheet opts into: write the
  formula for the ordinary case and let the table handle the exceptions.

A formula naming a field or computed value that does not exist is refused at
install.

## Formulas

Computed values, `default_from`, `visible_if`, validator rules, `<g-if test>`
and `visible_if` attributes all use the same small language.

| | |
| --- | --- |
| Arithmetic | `+ - * / %`, unary `-`, parentheses |
| Comparison | `== != < <= > >=` |
| Logic | `and`, `or`, `not` (or `&&`, `\|\|`) |
| Conditional | `cond ? a : b` |
| Literals | numbers (`3`, `1.5`), strings (`'elf'` or `"elf"`), `true`, `false`, `null` |
| Names | any field or computed value on the sheet |
| Calls | the [functions below](#function-reference) - nothing else |

How values behave, which is what keeps a half-filled sheet drawing:

- **An empty or unknown value reads as 0** in arithmetic. A level box mid-edit
  is `0`, not an error.
- **Dividing by zero gives 0.**
- **Text reads as a number only when it is a plain decimal**: `12`, `-3.5`,
  `+4`, `.5`. Anything else - `1e3`, `0x10`, `1,000` - reads as 0.
- `%` gives the remainder with the divisor's sign, so `x % 2` is 0 or 1 even
  when `x` is negative: `-7 % 3` is 2.
- `==` and `!=` compare values as written, so `ancestry == 'elf'` works; `<`,
  `>` and friends compare numerically.
- In a condition, `0`, `"0"`, `"false"`, an empty string and an empty list are
  false; everything else is true.
- `+` is always arithmetic. To build text, use [`concat`](#function-reference).
- A column name passed to a list function is a **string**: `count_where(gear,
  'equipped')`. A bare `equipped` would be read as a field of that name first.
- Inside a [`<g-repeat>`](#custom-html-layout), the current row's columns are
  names too, along with `_index` (the row's position, from 0).
- A formula fails, as one with a mistake does, when it is longer than 20,000
  characters, nests more than 64 levels deep, or works out a number larger than
  10^15 (a million billion).

## Function reference

The complete, closed set. A formula calling anything else is refused at
install.

### Numbers

| Function | Result |
| --- | --- |
| `floor(x)`, `ceil(x)` | Round down / up |
| `round(x)`, `round(x, digits)` | Round to the nearest whole number, or to `digits` places (up to 15; a negative `digits` rounds to tens, hundreds…). A half rounds away from zero: `round(2.5)` is 3, `round(-2.5)` is -3. Grimoire 1.12.0 and earlier rounded a half to the even number on the server, so `round(2.5)` was stored as 2 |
| `abs(x)` | Absolute value |
| `min(a, b, …)`, `max(a, b, …)` | Smallest / largest. Also takes a list: `max(column(gear, 'qty'))` |
| `sum(a, b, …)` | Total. Also takes a list |
| `clamp(x, low, high)` | `x` held between `low` and `high` |

### Text and logic

| Function | Result |
| --- | --- |
| `signed(x)` | A modifier as a sheet prints one: `+3`, `-1`, `+0`. A whole number has no `.0`: `signed(3.0)` is `+3` |
| `concat(a, b, …)` | Values joined as text: `concat(level, 'd', 8)` is `5d8`. Empty values print as nothing, whole numbers without `.0`, and `true` and `false` in lower case; capped at 1000 characters |
| `if(cond, a, b)` | `a` when `cond` is true, else `b` - the same as `cond ? a : b` |
| `len(x)` | Length of a list or a string |
| `contains(x, value)` | Whether a list (a `multiselect`) holds `value`, or text contains it (case-insensitive): `contains(skill_profs, 'Athletics')` |

### `list` fields

| Function | Result |
| --- | --- |
| `count_where(rows, 'col')` | How many rows have `col` true. `count_where(rows, 'col', value)` counts rows where `col` equals `value` |
| `sum_where(rows, 'col')` | Total of `col` across every row |
| `sum_where(rows, 'col', 'where')` | Total of `col` across rows where `where` is true; add a fourth argument to match a value instead: `sum_where(gear, 'mass', 'location', 'pack')` |
| `any_where(rows, 'col')` | Whether any row has `col` true (or equal to a third argument) |
| `column(rows, 'col')` | Every row's `col`, as a list - for `sum`, `min` and `max` |
| `at(rows, n, 'col')` | One row's `col`, picked by position: `at(weapons, 1, 'damage')` is the second weapon's damage. Counts from `0`; a negative `n` counts from the end, so `at(weapons, -1, 'damage')` is the last one. Leave out `'col'` for the whole row. Reads as empty (`''`, which is `0` in arithmetic) when there is no such row or column. Works on a `content_list` too: `at(classes, 0, 'hit_die')` reads the first pick's property, the player's per-entry notes on top |
| `sum_qty(rows, 'col')` | Total of `col` times each row's `qty` - carried weight, cargo. A blank quantity counts once; `0` counts as none. Name a different quantity column with a third argument: `sum_qty(cargo, 'tons', 'count')`. Works on a `content_list` too, reading each entry's property and the player's per-entry quantity |

### Catalog fields

| Function | Result |
| --- | --- |
| `ref(field, 'prop')` | One property of the entry picked into a `content_ref`: `ref(klass, 'hit_die')`. Reads as empty (`''`, which is `0` in arithmetic) when nothing is picked or the entry lacks the property |
| `sum_refs(field, 'prop')` | Total of one property across every entry in a `content_list` |
| `count_refs(field)` | How many entries a `content_list` holds |
| `count_refs(field, 'prop')` | How many have `prop` true; add a third argument to match a value: `count_refs(spells, 'level', 0)` counts cantrips |
| `has_ref(field, 'entry-id')` | Whether a list holds a reference to one entry id |

The catalog functions read the player's `_per` notes on top of the entry, and
an `allow_freeform` entry's own values, so a homebrew spell marked prepared is
counted like a catalog one.

## Defaults, conditions and validators

### `default_from`

Gives a field its value until the player sets one:

```json
"speed": { "type": "number", "default": 30, "default_from": "ref(species, 'speed')" }
```

The field stays an ordinary editable field. Picking a species fills it in and
marks it **auto**; the player can type over it, and the reset button hands it
back. An empty result falls back to `default`, so with no species picked - or
nothing installed at all - it is 30.

`default_from` reads **fields only, not computed values**: defaults are filled
in before anything is computed, so a computed name would silently read as
nothing, and is refused at install instead.

Use it rather than a computed value for anything a player might reasonably set
themselves.

#### A list column worked out per row

A `list` column can take a `default_from` too, worked out once for each row.
Its formula sees the sheet's fields with **that row's columns** laid over them,
the same names a `<g-repeat>` sees, so a column shadows a field of the same
name. A family record whose ages follow the campaign year:

```json
"campaign_year": { "type": "number", "label": "Year", "default": 1890 },
"family_records": {
  "type": "list",
  "columns": [
    { "key": "name", "label": "Name" },
    { "key": "born", "type": "number", "label": "Born" },
    { "key": "age", "type": "number", "label": "Age", "min": 0,
      "default_from": "born ? campaign_year - born : null" }
  ]
}
```

For a column, an **empty cell** is what counts as not set: every row is stored
with every column, so there is no missing key to go by. An empty cell shows the
formula's result, marked **auto**, and the result is clamped by `min`/`max`. A
value the player types wins - `0` included - and clearing the cell hands it
back. An empty result falls back to the column's `default`, then to an empty
cell. The worked-out value is never saved into the row, so it keeps following
the formula, and everything else on the sheet - computed values,
`sum_where(family_records, 'age')`, validators, `<g-if>` inside the repeat -
sees it as the cell shows it.

The same rules as a field's `default_from` apply - fields only, not computed
values, and no image fields - plus two of a column's own: it may not read
another column that has a `default_from` (each row is worked out in one pass),
and a `checkbox` column cannot have one, since an unticked box is already a
value. Needs Grimoire 1.11.0.

- Make a year column a `number`. A `text` cell such as "Spring 1890" reads as
  `0` in arithmetic, and the age would come out as the whole campaign year.
- Values players already typed into the column are kept when an update to your
  sheet adds `default_from`. They follow the formula once cleared.

### `visible_if`

A formula on a field, a simple-layout section, or a `<g-field>`,
`<g-computed>`, `<g-section>` or `<g-tab>` in a custom layout. The thing is
drawn only while it is true:

```json
"spell_dc": { "type": "number", "label": "Spell DC", "visible_if": "casts_spells" }
```

Hiding never deletes a value - the player can still reach every value from
**All values** in the sheet's header, whatever the layout shows.

### Validators

Warnings the sheet raises as the player fills it in:

```json
"validators": [
  {
    "rule": "len(prepared_spells) <= max_prepared",
    "message": "More spells prepared than your maximum allows",
    "field": "prepared_spells",
    "severity": "warning"
  }
]
```

The `rule` states what **should** hold; the message shows when it does not.
`field` attaches the message to one field (omit it for the whole sheet), and
`severity` is `warning` (the default) or `error`. **Neither blocks saving** - a
sheet mid-edit is routinely invalid, and a table's house rule is as good as the
book's. Up to 200 validators.

A validator with a `field` waits while that field is hidden, so the player is
never warned about something the sheet is not showing them. The field counts as
hidden while its own [`visible_if`](#visible_if) is false, or while every place
the layout draws it is inside a hidden section, `<g-tab>` or `<g-if>`. A field
the layout never places still gets its warning, since **All values** reaches
it. A validator with no `field` is about the whole sheet and always shows, so
give `field` to any rule that only matters while a field is on screen.

## Content types

`content_types` declares the shape of the catalog content the sheet picks from.
A [content pack](../content-packs/README.md) supplies the entries; the sheet
says what an entry looks like and how the browser presents it.

```json
"content_types": {
  "spell": {
    "label": "Spell",
    "label_plural": "Spells",
    "identity_field": "name",
    "fields": {
      "name": { "type": "text", "label": "Name" },
      "level": { "type": "number", "label": "Level" },
      "school": { "type": "select", "label": "School",
                  "options": ["Abjuration", "Evocation", "Illusion"] },
      "description": { "type": "textarea", "label": "Description" }
    },
    "sort_default": ["level", "name"],
    "search_fields": ["name", "description"],
    "filter_fields": ["level", "school"],
    "compact_display": "Level {level} {school}"
  }
}
```

| Key | What it does |
| --- | --- |
| `fields` | The entry's properties, as ordinary [field definitions](#fields). Required |
| `label`, `label_plural` | What the browser calls one entry, and several |
| `identity_field` | The property that names an entry - what a pick shows and what the catalog sorts by. Defaults to `name` |
| `sort_default` | Properties the browser sorts by, in order |
| `search_fields` | Properties full-text search indexes. Omit it and every text value is indexed |
| `filter_fields` | Properties the browser offers as filters, each with the values present |
| `filter_depends` | Filters that narrow within another, child to parent: `{"origin": "class"}` lists only the chosen class's origins. The child waits for its parent to be chosen (unless some entry has it without one) and clears when the parent changes. Both must be in `filter_fields`, one level deep. Older Grimoire releases ignore it |
| `compact_display` | A one-line summary under each entry's name, with `{property}` placeholders |

Every key that names a property is checked against `fields` at install. A pack
entry's properties are kept only if the content type declares them - so
**declare every property a formula or an `on_pick` rule reads**, or it is
dropped when the pack loads. Up to 50 content types per sheet.

Declare only what a character picks from. Reference material a table looks up
but no character picks - conditions, rules, monsters - is declared by the
[content pack](../content-packs/README.md#a-packs-own-content-types) that
carries it, in its `_meta.json`, with the same keys as above. Grimoire merges a
pack's types under the sheet's, and the sheet's declaration wins a name clash.
Those types appear read-only in a system's **Compendium** tab once an admin or
GM links the pack to a library system.

## What a pick does: `on_pick`

A `content_ref` may carry rules that run when the player picks an entry:

```json
"background": {
  "type": "content_ref", "content_type": "background",
  "on_pick": [
    { "grant": "skill_profs", "from": "skill_proficiencies" },
    { "grant": "feats", "ref": "feat_id", "name": "feat" }
  ]
},
"klass": {
  "type": "content_ref", "content_type": "class",
  "on_pick": [
    { "choose": "skill_profs", "count": "skill_choices", "from": "skill_options",
      "label": "Choose class skill proficiencies" }
  ]
}
```

Each rule has exactly one verb. The verb's value is the **target field** on the
character; every other key names a **property of the picked entry**.

| Rule | Target | What it does |
| --- | --- | --- |
| `{ "grant": "t", "from": "p" }` | `multiselect` | Adds the values in list property `p` |
| `{ "grant": "t", "ref": "p", "name": "q" }` | `content_list` | Adds the entry whose id is in `p`; if the catalog has no such entry, adds `q` as a freeform entry. Either key may be given alone |
| `{ "grant": "t", "from": "p", "names": "q", "carry": { … } }` | `content_list` | Adds several entries: `p` lists ids (a list, or comma-separated text), `q` the names to fall back to in the same order. `carry` copies properties of the pick onto the freeform entries it adds: `{ "species": "name" }` sets each trait's `species` to the picked species' `name` |
| `{ "choose": "t", "from": "p", "count": n, "label": "…" }` | `multiselect` | Asks the player to choose `count` values (1-20, or a property holding the number) from list property `p`. They can always put it off |

Everything a pick adds is remembered, so changing the pick takes it back off -
but only what it added, never something the player gave themselves. A rule may
not target its own field. Up to 20 rules per field.

Grimoire refuses to install a sheet whose rule reads a property its content type
does not declare, so a typo is caught at install rather than at the table.

## Simple layout

`layout` is a list of sections, drawn as titled cards in a responsive grid:

```json
"layout": [
  { "title": "Abilities", "fields": ["strength", "dexterity", "str_mod"] },
  { "title": "Spellcasting", "fields": ["spell_dc", "spells"], "visible_if": "casts_spells" }
]
```

A section takes `title`, `fields` (field and computed names, or
`{ "field": "name" }` objects) and `visible_if`. A computed value in a section
is drawn as a value the player can click to override. If no section names any
computed value, they are all drawn together in a **Derived** section at the end.

## Custom HTML layout

For a sheet that should follow its printed original, write an HTML template in
a sibling `<id>.html` file (or name it with `layout_file`). It is real HTML with
`g-` directives where the interactive parts go:

```html
<div class="sheet">
  <g-section title="Abilities" name="abilities">
    <div class="score">
      <g-label name="strength" />
      <g-field name="strength" label="" variant="compact" />
      <g-value name="str_mod" />
    </div>
  </g-section>
  <g-if test="level >= 4">
    <g-field name="feat" />
  </g-if>
</div>
```

### Directives

| Directive | Attributes | What it draws |
| --- | --- | --- |
| `<g-field>` | `name`, `label`, `placeholder`, `variant`, `readonly`, `visible_if`, `stepper` | The field's real control. `label=""` hides the label; `label="…"` replaces it. `variant="compact"` draws a number as a plain box without the browser's spinner - for a narrow cell. `readonly` shows it without editing. `stepper` on a number field (or a number column or per-entry field in a `<g-repeat>`) draws − and + buttons around it, held to its `min` and `max`, and `stepper="reset"` adds a button back to its `default` (0 when it has none), so a −/+ pair costs no `actions`. A field with `default_from` keeps its own reset to the automatic value; a per-entry field resets to its `default`, not to what `default_from` worked out when the entry was added. Style it through `.gc-stepper`, `.gc-stepper-button` and `.gc-stepper-reset`. `stepper` needs Grimoire 1.13.0 or later; older ones refuse it at install |
| `<g-computed>` | `name`, `label`, `visible_if` | A calculated value with its label; the player can click it to override. `label=""` hides the label |
| `<g-value>` | `name`, `markdown` | A value alone, as plain text - any field or computed value. A computed value, or a `text` or `number` field, can still be clicked to set. With `markdown`, a text value is drawn as Markdown instead (lists, emphasis, tables, links), for display only: raw HTML stays text and an image shows as its description. An empty value, or one that is not text, draws nothing. `markdown` needs Grimoire 1.12.0 or later, which older ones refuse at install |
| `<g-label>` | `name`, `text` | A field's label alone, or `text` in its place |
| `<g-section>` | `title`, `name`, `visible_if` | A `<section class="gc-section">` with an optional `<h3>` title. `name` becomes `data-section="…"`, a styling hook |
| `<g-if>` | `test` | Its contents, while the formula is true |
| `<g-repeat>` | `over` | Its contents once per row of a `list` field. Inside, `<g-field name="qty">` is **that row's** `qty` cell, and formulas see the row's columns and `_index` |
| `<g-order>`, `<g-order-item>` | `<g-order field>`, `<g-order-item key>` | Blocks the player drags into their own order - attacks drawn from several lists, say. Each row a `<g-repeat>` inside draws is one block, `<g-order-item key="unarmed">` is a fixed block, and a `<g-if>` that holds lends its blocks. The order is kept in `field`, a `text` or `textarea` field, as one key per line: a `<g-order-item>` by its `key`, a list row as `<list>:<first column's value>`, and a repeat of a key as `<key>#2`. A block the order does not know yet comes first. Each block gets a drag handle (mouse, pen, touch, or the arrow keys); a read-only sheet shows the order without handles. Style it through `.gc-order`, `.gc-order-block`, `.gc-order-handle` and `.gc-order-content`. A `<g-order>` may hold only `<g-repeat>`, `<g-order-item>` and `<g-if>`, and orders do not nest. Needs Grimoire 1.12.0 or later; older ones refuse it at install |
| `<g-tabs>`, `<g-tab>` | `<g-tab title title_from visible_if>` | Pages - the second page of a printed sheet. Only the chosen tab is drawn. `title_from` is a formula naming the tab once it has a value - `<g-tab title="Squire" title_from="squire_name">` reads "Squire" until the squire is named, then the name. An empty result falls back to `title`, then to the page number; long titles are cut at 40 characters. `title_from` needs Grimoire 1.11.0 |
| `<g-option>` | `field`, `value`, `label` | One checkbox for one option of multiselect `field`, so each box can sit where the printed sheet puts it - a proficiency dot beside its skill |
| `<g-tier>` | `value`, `fields`, `labels`, `titles`, `label` | One dropdown for which rung of a ladder of multiselects holds `value`. `fields` lists the multiselects lowest rung first (`"skill_profs skill_expertise"`); `labels` is the short text shown closed and `titles` the full names in the list, both `\|`-separated, one more than the fields (the first is "none"). Choosing a rung adds `value` to every list up to it and removes it above |
| `<g-pips>` | `count`, `value`, `label` | `count` boxes - a number, or a field or computed name - with the first `value` ticked, `value` naming a `number` field. Ticking one uses everything up to it. Spell slots, stress, a feature's uses |
| `<g-portrait>` | `visible_if` | The character's art, large - the header only has room for a thumbnail. Framed the way the player chose (they pick a focus point and zoom when they open it), and opens the art full size when clicked. The owner gets an "Add art" box when there is none; anyone else sees nothing there. A `<figure class="gc-portrait">`, 3:4 and full width by default - size it from the stylesheet, as the D&D 5e sheet does with `aspect-ratio` and `max-height`. Needs Grimoire 1.10.0 |

A layout naming a field or computed value the sheet does not declare is refused
at install. A field with its own `visible_if` honours it wherever it is drawn,
so the condition need not be repeated in the layout.

Keep each cell of a repeated row in its own element (`<span class="…">`), so a
row keeps its columns even if one cell draws nothing.

### Tags and attributes

**Allowed tags:** `div`, `span`, `section`, `article`, `header`, `footer`,
`aside`, `main`, `h1`-`h6`, `p`, `br`, `hr`, `small`, `strong`, `em`, `b`, `i`,
`u`, `s`, `ul`, `ol`, `li`, `dl`, `dt`, `dd`, `table`, `thead`, `tbody`,
`tfoot`, `tr`, `td`, `th`, `caption`, `figure`, `figcaption`, `img`, `fieldset`,
`legend`, `label`, `details`, `summary`, and the directives above.

**Allowed attributes:** `class`, `id`, `title`, `role` and `aria-label` on any
tag, plus:

| Tag | Also takes |
| --- | --- |
| `img` | `src`, `alt`, `width`, `height`, `loading` |
| `td` | `colspan`, `rowspan` |
| `th` | `colspan`, `rowspan`, `scope` |
| `label` | `for` |
| `details` | `open` |

**Refused:** `script`, `style`, `iframe`, `object`, `embed`, `svg`, `math`,
`template`, `form` and every form control (`input`, `select`, `textarea`,
`button`, `option`) - the directives draw real controls for you, which is what
stops a sheet forging one that looks like part of the app. Also refused: every
`on*` event attribute, the `style` attribute (use the stylesheet), and any
`src` or `href` that is not relative or `https:`.

## Stylesheet

Put the CSS in a sibling `<id>.css` file (or name it with `styles_file`).

**Every selector is scoped to the sheet.** `.score` becomes
`.<sheet-scope> .score`, so a sheet cannot restyle the app around it. `:root`,
`html` and `body` become the sheet's own root, so `:root { --ink: #222 }`
declares sheet-wide variables as you would expect, and a selector starting `&`
attaches to the root: `&.dark` matches the sheet's root element. `&` may only
start a selector, and what follows it must step down into the sheet (`& .a`,
`&.dark > .a`), not across to its siblings - `& ~ *`, `& + div`, or a selector
that opens with `~` or `+`, is refused. Rules do not nest: write
`.a .b { … }`, not `.a { & .b { … } }`.

**At-rules:** `@media`, `@supports`, `@container` and `@layer` only.
`@import`, `@font-face` and `@keyframes` are refused - one loads a file, one a
font over the network, one animates.

**Values:** a value may call only these functions: `var()`, `env()`, `calc()`,
`min()`, `max()`, `clamp()` and the other maths functions (`round()`, `mod()`,
`rem()`, `abs()`, `sign()`, `pow()`, `sqrt()`, `hypot()`, `log()`, `exp()` and
the trigonometric ones), the colour functions (`rgb()`, `rgba()`, `hsl()`,
`hsla()`, `hwb()`, `lab()`, `lch()`, `oklab()`, `oklch()`, `color()`,
`color-mix()`, `light-dark()`), the gradients (`linear-gradient()`,
`radial-gradient()`, `conic-gradient()` and their `repeating-` forms), and the
grid-track helpers `repeat()`, `minmax()` and `fit-content()`. Anything else is
refused - `url(…)` wherever it appears and however it is spelt, `image-set()`,
`attr()`, `expression()` - because an image belongs in an `<img src>`, not the
stylesheet. A custom property's value is held to the same rule.

**Properties:** custom properties (`--anything`) are always allowed. Otherwise
only these:

| Group | Properties |
| --- | --- |
| Layout | `display`, `flex`, `flex-direction`, `flex-wrap`, `flex-grow`, `flex-shrink`, `flex-basis`, `gap`, `row-gap`, `column-gap`, `grid`, `grid-template`, `grid-template-columns`, `grid-template-rows`, `grid-template-areas`, `grid-area`, `grid-column`, `grid-row`, `grid-auto-flow`, `grid-auto-columns`, `grid-auto-rows`, `align-items`, `align-content`, `align-self`, `justify-items`, `justify-content`, `justify-self`, `place-items`, `place-content`, `place-self`, `order` |
| Box | `margin` and `margin-*`, `padding` and `padding-*`, `width`, `min-width`, `max-width`, `height`, `min-height`, `max-height`, `box-sizing`, `overflow`, `overflow-x`, `overflow-y`, `aspect-ratio` |
| Borders and surfaces | `border`, `border-top`, `border-right`, `border-bottom`, `border-left`, `border-width`, `border-style`, `border-color`, `border-radius` and its four corners, `border-collapse`, `border-spacing`, `background`, `background-color`, `box-shadow`, `outline`, `outline-offset`, `opacity` |
| Type | `color`, `font`, `font-family`, `font-size`, `font-weight`, `font-style`, `font-variant`, `font-stretch`, `line-height`, `letter-spacing`, `word-spacing`, `text-align`, `text-decoration`, `text-transform`, `text-indent`, `text-overflow`, `text-shadow`, `white-space`, `word-break`, `overflow-wrap`, `vertical-align`, `writing-mode`, `list-style`, `list-style-type`, `list-style-position` |
| Other | `visibility`, `cursor`, `table-layout`, `caption-side`, `object-fit`, `object-position` |

There is **no `position`** of any kind, no `transform`, no `z-index` and no
animation: those are how a stylesheet escapes its box or covers the page. Lay a
sheet out with grid and flex instead. Fonts are limited to what the reader's
device has, since a sheet cannot load one - name a fallback stack.

The app's theme tokens (`var(--gold)`, `var(--text)`, `var(--bg-card)`,
`var(--border)`) are in scope, and using them is what lets a sheet follow the
reader's light or dark theme.

## Mobile layout

A sheet may ship a second layout just for phones: `<id>.mobile.html`, with an
optional `<id>.mobile.css` beside it. Grimoire draws it instead of the regular
layout on a screen 640px wide or less in the web app, and always in the mobile
app, which shows sheets through the same renderer. Without one, a phone gets the
regular layout, squeezed to fit.

```
character-sheets/my-game/
├── my-game.json
├── my-game.html          # the regular layout
├── my-game.css
├── my-game.mobile.html   # optional - drawn on phones instead
└── my-game.mobile.css    # optional - styles the phone layout
```

The files are found by convention, or named explicitly with
`mobile_layout_file` and `mobile_styles_file`, as `layout_file` and
`styles_file` are. A mobile layout does not need a regular HTML one: a sheet
with a simple JSON [`layout`](#simple-layout), like `cairn`, can still ship a
phone layout. A `.mobile.css` with no `.mobile.html` is an error, since there
would be nothing for it to style.

**It is the same language.** The phone layout takes exactly the same tags,
attributes and [directives](#directives) as a custom HTML layout, and its
stylesheet the same [CSS subset](#stylesheet), scoped to the sheet the same way.
The same [limits](#limits) apply to each file. Write the stylesheet to stand on
its own rather than relying on the regular `.css` being applied alongside it.

**Nothing may become unreachable on a phone.** Every field and computed value
the regular layout shows should have a place in the phone one; reorganise, do
not cut. A value only **All values** can reach is one the layout forgot.

Designing for a phone:

- **Use more tabs.** A printed sheet's two pages become five or six
  `<g-tab>`s - for example Main, Skills, Combat, Spells, Gear, Notes - so each
  fits a phone screen with little scrolling. Put what changes in play (hit
  points, conditions, the scores rolls reach for) on the first tab, and what
  matters only while building a character (point totals, base values) at the
  end of a later one. Keep tab titles to one short word, so the row of tabs fits.
- **One column first.** Stack sections rather than setting them side by side;
  a two- or three-across grid suits only short things like ability scores or a
  pair of current/maximum boxes.
- **Large touch targets.** Aim for 44px-tall controls. Wrap a `<g-option>` or
  checkbox `<g-field>` in a `<label>` so the whole cell toggles it, and use
  16px text in inputs - smaller text makes a phone zoom in when a box is tapped.
  The renderer sizes its controls inline, so resizing them needs `!important`.
- **`variant="compact"`** for number boxes: no spinner, and a numeric keyboard
  on a phone.
- **No wide tables.** A row with more than four or five columns forces
  sideways scrolling; break it into a card per row, or move secondary columns
  to their own line.

Every sheet in this repository ships a phone layout to copy from: `cairn` is
the smallest, `call-of-cthulhu-7e` shows a two-page sheet reorganised for a
phone, and `traveller-2e` turns wide lists into a card per row.

A mobile layout needs no `grimoire_min_version`: a Grimoire release that
predates them ignores the files and draws the regular layout everywhere.

## Limits

Far above any real sheet; they exist so a hostile document cannot exhaust the
server.

| | |
| --- | --- |
| Fields | 4000 |
| Computed values | 6000 |
| Validators | 200 |
| Content types | 50 |
| `list` columns / rows | 20 / 500 |
| `on_pick` rules per field | 20 |
| `choose` count | 1-20 |
| Layout HTML | 1 MiB, 32000 elements, 64 deep |
| Stylesheet | 128 KiB |
| Whole sheet document | 2 MiB |

Grimoire 1.12.0 and earlier allow only 1000 fields, 1500 computed values, a
layout of 256 KiB and 8000 elements, and a sheet document of 512 KiB, and refuse
to install a sheet over them. A sheet that needs the larger limits should set
`grimoire_min_version` to 1.13.0.
