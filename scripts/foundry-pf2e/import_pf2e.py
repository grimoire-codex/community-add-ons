#!/usr/bin/env python3
"""Build content packs from the Foundry VTT pf2e system, which carries the rules
content of both Pathfinder and Starfinder.

    git clone --depth 1 --filter=blob:none --sparse https://github.com/foundryvtt/pf2e.git
    cd pf2e && git sparse-checkout set packs/pf2e/ancestries packs/pf2e/ancestry-features \\
        packs/pf2e/heritages packs/pf2e/backgrounds packs/pf2e/classes \\
        packs/pf2e/class-features packs/pf2e/feats packs/pf2e/spells packs/pf2e/equipment \\
        packs/sf2e/ancestries packs/sf2e/ancestry-features packs/sf2e/heritages \\
        packs/sf2e/backgrounds packs/sf2e/classes packs/sf2e/class-features \\
        packs/sf2e/feats packs/sf2e/spells packs/sf2e/equipment static/lang
    # then, from this repository
    python3 scripts/foundry-pf2e/import_pf2e.py /path/to/pf2e
    python3 scripts/foundry-pf2e/import_pf2e.py /path/to/pf2e --system sf2e
    python3 scripts/foundry-pf2e/import_pf2e.py /path/to/pf2e --system sf2e --book "Starfinder Tech Core"  # inspect only

`--system` is `pf2e` (the default) or `sf2e`, and chooses that game's skills,
class spell traditions, reserved-material denylist and output packs. Without
`--book` a run builds every book of the system; with it, only that book.

Every Foundry item records the book it comes from and that book's licence. Each
pack takes **one book only**, and only items Foundry marks as ORC - Paizo's
remastered core books, whose rules it publishes under the ORC License. Other
books are left out even when they are ORC too, the way the Draw Steel pack
takes only its core book.

Foundry's descriptions are HTML with its own inline macros (`@UUID[...]`,
`@Damage[...]`, `@Check[...]`). They become plain paragraphs of text, which is
what a sheet's text fields hold - and **rules text only**. Paizo licenses its
rules under ORC but keeps its world as Reserved Material, so colour text goes:
an ancestry's or class's description becomes a summary of what it gives, a
background, heritage, feature or feat loses its lead-in, and any sentence,
section or entry naming a deity, place, plane or organisation is dropped. Each
game's terms are a data file under `reserved/`. Ids are slugs of the names, and
one run gives every pack it writes ids from one shared namespace, so the two
Starfinder packs never reuse each other's.
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import NoReturn

ROOT = pathlib.Path(__file__).resolve().parents[2]

SYSTEMS = {
    "pf2e": {
        "books": {"Pathfinder Player Core": "pf2e-player-core"},
        "skills": ["Acrobatics", "Arcana", "Athletics", "Crafting", "Deception", "Diplomacy",
                   "Intimidation", "Medicine", "Nature", "Occultism", "Performance", "Religion",
                   "Society", "Stealth", "Survival", "Thievery"],
        "traditions": {"Bard": "Occult", "Cleric": "Divine", "Druid": "Primal", "Wizard": "Arcane",
                       # A witch's tradition comes from their patron, so it is chosen.
                       "Witch": ""},
        "tradition_fallback": "your patron's",
        "terms": ["pf2e"],
        # Foundry keeps some rules text in its language files and writes only
        # `@Localize[key]` into the description (Spell Repertoire's per-class
        # paragraphs). These files, read in order, give that text back. A key
        # neither file holds still reads as its words.
        "lang_files": ["en", "re-en"],
        # Kinds a pack is built with but does not write. Grimoire's own contract
        # test holds pf2e-player-core to the sheet's seven types, so its gear is
        # claimed in the run - its ids stay put for when it ships - but no
        # item.json is written.
        "withheld_kinds": {"pf2e-player-core": ["item"]},
        # Directories a run must find. A missing one would otherwise just read
        # as a book without that kind, and quietly write no gear.
        "required_directories": ["equipment"],
    },
    "sf2e": {
        "books": {"Starfinder Player Core": "sf2e-player-core",
                  "Starfinder Tech Core": "sf2e-tech-core"},
        "skills": ["Acrobatics", "Arcana", "Athletics", "Computers", "Crafting", "Deception",
                   "Diplomacy", "Intimidation", "Medicine", "Nature", "Occultism", "Performance",
                   "Piloting", "Religion", "Society", "Stealth", "Survival", "Thievery"],
        # A Mystic's tradition comes from its connection and a Witchwarper's from its
        # paradox, so both are chosen; a Technomancer's is always arcane, which
        # Foundry's class data does not record.
        "traditions": {"Mystic": "", "Witchwarper": "", "Technomancer": "Arcane"},
        "tradition_fallback": "your chosen",
        # Starfinder shares Pathfinder's planes and afterlife (the Boneyard,
        # Heaven, Hell, the Astral Plane), so both term files apply.
        "terms": ["pf2e", "sf2e"],
        "required_directories": ["equipment"],
        # Gear whose sentence naming the setting is colour, though a word in it
        # reads as a rule ("focus", "strike forces", "treated", the 5 of a planet's
        # name). Each was read by a person. An exception holds only while the
        # sentence still opens with these words, so new text is looked at again.
        "colour_sentences": {
            "Aeon Rifle": "A mainstay of the",
            "Aeon Storm": "This submachine gun is a favored weapon",
            "Shooting Starknife": "This traditional star-shaped blade design",
            "Stormbreaker Armor": "Originally developed to protect",
        },
    },
}

ATTRIBUTES = {"str": "Strength", "dex": "Dexterity", "con": "Constitution",
              "int": "Intelligence", "wis": "Wisdom", "cha": "Charisma"}
SIZES = {"tiny": "Tiny", "sm": "Small", "med": "Medium", "lg": "Large", "huge": "Huge",
         "grg": "Gargantuan"}
RANKS = ["Untrained", "Trained", "Expert", "Master", "Legendary"]
ACTIONS = {"1": "[one action]", "2": "[two actions]", "3": "[three actions]",
           "A": "[one action]", "D": "[two actions]", "T": "[three actions]",
           "R": "[reaction]", "F": "[free action]"}


# --- errors ---------------------------------------------------------------------


def fail(message: str) -> NoReturn:
    """One error line naming what it concerns, and a non-zero exit."""
    print(message, file=sys.stderr)
    raise SystemExit(1)


def slug(text: str) -> str:
    text = text.lower().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def title(text: str) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in str(text).replace("-", " ").split())


# --- text ------------------------------------------------------------------------


#: Foundry compendiums of effect items (a spell's "Spell Effect: X", a feat's
#: "Effect: X"). They are the automation's own bookkeeping, not rules text.
_EFFECT_LINK = re.compile(r"Compendium\.\w+\.[\w-]*effects\.")


def _uuid(match: re.Match) -> str:
    target, label = match.group(1), match.group(2)
    effect = _EFFECT_LINK.search(target)
    if label:
        # Foundry titles an effect item's link "Effect: X" (a spell's, "Spell
        # Effect: X"); the prefix is the automation's own bookkeeping, so the
        # sentence keeps just X.
        return re.sub(r"^(?:Spell )?Effect:\s*", "", label) if effect else label
    if "JournalEntry" in target or effect:
        # A bare link to Foundry's rules pages, or an effect item's name, which
        # is the automation's own bookkeeping: neither is part of the sentence.
        return ""
    # A bare link to an item or a creature reads as its name ("piloting a Hoverboard").
    return target.rsplit(".", 1)[-1] if ("Item." in target or "Actor." in target) else ""


# --- Foundry's formulas ------------------------------------------------------------

_FORMULA_TOKEN = re.compile(
    r"\s*(?:(?P<num>\d+(?:\.\d+)?)|(?P<var>@\w+(?:\.\w+)+)|(?P<fn>floor|ceil|max|min)(?=\s*\()"
    r"|(?P<dice>d\d+)|(?P<op>[-+*/(),]))")
_ABILITIES = {"str": "Strength", "dex": "Dexterity", "con": "Constitution",
              "int": "Intelligence", "wis": "Wisdom", "cha": "Charisma"}
_SMALL_WORDS = {"a", "an", "and", "in", "of", "on", "or", "the", "to", "for", "at"}


def _variable(name: str, kind: str = "") -> str:
    """A Foundry formula's variable, as the words a book would use."""
    if name == "@actor.level":
        return "your level"
    if name == "@item.rank" or (name == "@item.level" and kind == "spell"):
        return "the spell's rank"
    if name == "@item.level":
        return "its level"
    # The level an ancestry feat scales with; Foundry writes it as the origin
    # item's level, which for an ancestry feat is the character's own.
    if name == "@item.origin.level":
        return "your level"
    # A weapon's own damage, which equipment macros reference by part.
    if name == "@item.system.damage.dice":
        return "the weapon's damage die"
    if name == "@item.system.damage.die":
        return "the weapon's damage die size"
    ability = re.fullmatch(r"@actor\.abilities\.(\w+)\.mod", name)
    if ability and ability.group(1) in _ABILITIES:
        return f"your {_ABILITIES[ability.group(1)]} modifier"
    return name


def _formula(expression: str, kind: str = "") -> str | None:
    """An inline roll formula such as `floor(@actor.level/2)` in words, or None.

    `(floor(@actor.level/2))d8` becomes "(half your level, rounded down)d8". Only
    `+ - * /`, brackets, `floor`, `ceil`, `max`, `min`, numbers, `@actor.level`, `@item.level`
    and `@item.rank` are understood; anything else is left for the caller.
    """
    tokens: list[tuple[str, str]] = []
    position = 0
    text_ = expression.strip()
    while position < len(text_):
        found = _FORMULA_TOKEN.match(text_, position)
        if not found:
            return None
        position = found.end()
        tokens.append((found.lastgroup, found.group(found.lastgroup)))
    cursor = [0]

    def peek() -> tuple[str, str]:
        return tokens[cursor[0]] if cursor[0] < len(tokens) else ("end", "")

    def take() -> tuple[str, str]:
        token = peek()
        cursor[0] += 1
        return token

    def expr():
        node = term()
        while peek()[1] in ("+", "-"):
            node = (take()[1], node, term())
        return node

    def term():
        node = factor()
        while peek()[1] in ("*", "/"):
            node = (take()[1], node, factor())
        return node

    def factor():
        kind_, value = take()
        if kind_ == "num":
            node = ("num", value)
        elif kind_ == "var":
            node = ("var", value)
        elif kind_ == "fn":
            if take()[1] != "(":
                raise ValueError
            node = (value, expr())
            if value in ("max", "min"):
                if take()[1] != ",":
                    raise ValueError
                node += (expr(),)
            if take()[1] != ")":
                raise ValueError
        elif value == "(":
            node = expr()
            if take()[1] != ")":
                raise ValueError
        else:
            raise ValueError
        if peek()[0] == "dice":
            node = ("dice", node, take()[1])
        return node

    def atom(node) -> str:
        words = render(node)
        return words if node[0] in ("num", "var") else f"({words})"

    def render(node) -> str:
        head = node[0]
        if head == "num":
            return node[1]
        if head == "var":
            return _variable(node[1], kind)
        if head == "dice":
            return atom(node[1]) + node[2] if node[1][0] == "num" else f"({render(node[1])}){node[2]}"
        if head in ("max", "min"):
            return f"the {'higher' if head == 'max' else 'lower'} of {atom(node[1])} and {atom(node[2])}"
        if head in ("floor", "ceil"):
            way = "down" if head == "floor" else "up"
            inner = node[1]
            if inner[0] == "/" and inner[2] == ("num", "2"):
                return f"half {atom(inner[1])}, rounded {way}"
            if inner[0] == "/" and inner[2] == ("num", "4"):
                return f"a quarter of {atom(inner[1])}, rounded {way}"
            return f"{render(inner)}, rounded {way}"
        symbol = {"*": "x"}.get(head, head)
        return f"{atom(node[1])} {symbol} {atom(node[2])}"

    try:
        node = expr()
        if cursor[0] != len(tokens):
            return None
        words = render(node)
        # "(half your level, rounded up) force", not "half your level, rounded up force"
        return f"({words})" if node[0] in ("floor", "ceil") else words
    except (ValueError, IndexError):
        return None


def _damage_parts(body: str) -> list[tuple[str, str]]:
    """`(2d6+4)[fire], 1d4[bleed]` as (amount, kinds) pairs, brackets and all."""
    parts, position = [], 0
    while True:
        opening = body.find("[", position)
        closing = body.find("]", opening)
        if opening < 0 or closing < 0:
            return parts
        parts.append((body[position:opening].strip(" ,"), body[opening + 1:closing]))
        position = closing + 1


def _balanced_outer(amount: str) -> bool:
    if not (amount.startswith("(") and amount.endswith(")")):
        return False
    depth = 0
    for index, char in enumerate(amount):
        depth += (char == "(") - (char == ")")
        if depth == 0 and index < len(amount) - 1:
            return False
    return True


def _ternary_default(body: str) -> str:
    """`ternary(test, a, b)` as `b`, its untested value, innermost first.

    Foundry scales a few amounts by proficiency this way (Agonizing Rebuke's
    1d4, 2d4 at master, 3d4 at legendary); the book's sentence after it states
    the higher amounts in words, so the macro gives only the base one.
    """
    while (start := body.find("ternary(")) >= 0:
        depth, commas = 0, []
        for index in range(start + len("ternary"), len(body)):
            char = body[index]
            depth += (char == "(") - (char == ")")
            if char == "," and depth == 1:
                commas.append(index)
            if depth == 0:
                break
        else:
            return body
        if len(commas) != 2:
            return body
        body = body[:start] + body[commas[1] + 1:index].strip() + body[index + 1:]
    return body


def _damage(match: re.Match, kind: str = "") -> str:
    if match.group(2):
        return match.group(2)
    body = _ternary_default(match.group(1).split("|")[0])
    pieces = []
    # A bare amount with no damage type (Touch of Death's `5*@item.level`).
    for amount, kinds in _damage_parts(body) or [(body, "")]:
        # A type the actor chooses (a dragon instinct's) is stated in the
        # rule it comes from, not in Foundry's flag name.
        kinds = "" if kinds.startswith("@") else kinds
        # What a ternary leaves behind: "(2)d6" reads "2d6".
        amount = re.sub(r"\((\d+)\)(?=d\d)", r"\1", amount)
        if re.search(r"@|\b(?:floor|ceil)\b", amount):
            # Foundry's own formula: say it in words rather than leave its syntax.
            amount = _formula(amount, kind) or re.sub(
                r"@\w+\.\w+", lambda m: _variable(m.group(0), kind), amount)
        elif _balanced_outer(amount):
            amount = amount[1:-1]
        pieces.append(f"{amount} {kinds.replace(',', ' ')}".strip())
    return " plus ".join(pieces) or body


def _check(match: re.Match) -> str:
    if match.group(2):
        return match.group(2)
    # The first bare value is the check's type ("reflex"); a bare "basic" after
    # it is a flag, and must not replace the type.
    parts = match.group(1).split("|")
    params = dict(p.split(":", 1) for p in parts if ":" in p)
    bare = [p for p in parts if ":" not in p]
    kind = title(params.get("type") or next((p for p in bare if p != "basic"), ""))
    dc = f"DC {params['dc']} " if params.get("dc", "").isdigit() else ""
    basic = "basic " if "basic" in bare or params.get("basic") == "true" else ""
    return f"{dc}{basic}{kind}".strip()


def _template(match: re.Match) -> str:
    if match.group(2):
        return match.group(2)
    params = dict(p.split(":", 1) if ":" in p else ("type", p) for p in match.group(1).split("|"))
    return f"{params.get('distance', '')}-foot {params.get('type', '')}".strip("- ")


def action_name(slug_: str) -> str:
    """Foundry's action id as the action's name: "make-an-impression" is "Make an Impression"."""
    words = slug_.split("-")
    return " ".join(w if i and w in _SMALL_WORDS else w[:1].upper() + w[1:]
                    for i, w in enumerate(words))


def _act(match: re.Match) -> str:
    macro, body, label = match.group(1), match.group(2), match.group(3)
    if label:
        return label
    # The macro's `key=value` parameters are Foundry's own syntax, not prose.
    words = [part for part in body.split("[")[0].split() if "=" not in part]
    if macro in ("r", "roll"):
        # An inline roll formula, said in words like a damage amount.
        formula = " ".join(words)
        return (_formula(formula) if re.search(r"@|\b(?:floor|ceil)\b", formula) else None) or formula
    if macro == "act":
        # `/act make-an-impression` names the action by its id.
        words = [action_name(w) if re.fullmatch(r"[a-z]+(?:-[a-z]+)*", w) else w for w in words]
    return " ".join(words)


def _localize(match: re.Match) -> str:
    """`@Localize[PF2E.NPC.Abilities.Glossary.FrightfulPresence]` reads as its words."""
    key = match.group(1).rsplit(".", 1)[-1]
    return " ".join(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", key).replace("_", " ").split())


# The system's language files, read by `run` when its config names them. Empty
# means every `@Localize` reads as its key's words, as Starfinder's still do.
LANG: list[dict] = []


def lang_text(key: str) -> str | None:
    """A language key's text from the first file that holds it, or None."""
    for table in LANG:
        node = table
        for part in key.split("."):
            node = node.get(part) if isinstance(node, dict) else None
            if node is None:
                break
        if isinstance(node, str):
            return node
    return None


def _localize_from_lang(match: re.Match) -> str:
    # A label in braces wins, as for every other macro; a key no file holds is
    # left for `_localize` to read as words.
    if match.group(2):
        return match.group(2)
    found = lang_text(match.group(1))
    return match.group(0) if found is None else found


def text(markup: str | None, kind: str = "") -> str:
    """Foundry description HTML as plain paragraphs.

    `kind` is the content type the text belongs to; "spell" lets `@item.level`
    read as the spell's rank.
    """
    s = markup or ""
    # "<p><strong>Bard</strong> @Localize[...]</p>": the bold name heads the
    # paragraphs the key expands to (Spell Repertoire), so it stands alone
    # rather than running into "The collection of spells...".
    s = re.sub(r"(<p>\s*<strong>[^<]+</strong>)\s*(?=@Localize\[)", r"\1</p><p>", s)
    # Language-file text first, so the macros inside it are read like the rest.
    # It can itself hold a `@Localize`, so expand a few times.
    if LANG:
        for _ in range(3):
            expanded = re.sub(r"@Localize\[([^\]]+)\](?:\{([^}]*)\})?", _localize_from_lang, s)
            if expanded == s:
                break
            s = expanded
    # A paragraph that is only a link to Foundry's rules pages ("Druid", closing a
    # class) points at the book, and is not text: it goes, label and all.
    s = re.sub(r"<p>\s*@UUID\[[^\]]*JournalEntry[^\]]*\](?:\{[^}]*\})?\s*</p>", "", s)
    s = re.sub(r"@UUID\[([^\]]+)\](?:\{([^}]*)\})?", _uuid, s)
    s = re.sub(r"@Damage\[((?:[^\[\]]|\[[^\]]*\])*)\](?:\{([^}]*)\})?",
               lambda m: _damage(m, kind), s)
    s = re.sub(r"@Check\[([^\]]+)\](?:\{([^}]*)\})?", _check, s)
    # "a basic @Check[fortitude|basic] save": the text and the check both say it.
    s = re.sub(r"\bbasic (?=basic\b)", "", s)
    s = re.sub(r"@Template\[([^\]]+)\](?:\{([^}]*)\})?", _template, s)
    s = re.sub(r"@Localize\[([^\]]+)\](?:\{([^}]*)\})?", _localize, s)
    s = re.sub(r"@\w+\[[^\]]*\](?:\{([^}]*)\})?", lambda m: m.group(1) or "", s)
    s = re.sub(r"\[\[/(\w+) ([^\]]*?)(?: #[^\]]*)?\]\](?:\{([^}]*)\})?", _act, s)
    s = re.sub(r'<span class="action-glyph">([^<]*)</span>',
               lambda m: ACTIONS.get(m.group(1).strip().upper(), m.group(1)), s)
    s = re.sub(r"<hr\s*/?>", "\n\n", s)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<li[^>]*>", "\n- ", s)
    s = re.sub(r"</(td|th)>", " | ", s)
    s = re.sub(r"</(p|h\d|ul|ol|tr|table|div|section)>", "\n\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace(" ", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


# --- rules text only ------------------------------------------------------------


class RuleLost(Exception):
    """A sentence that states a rule names the setting and cannot be cleaned.

    The whole entry is left out, rather than shipped without its rule.
    """

    def __init__(self, sentence: str, term: str):
        super().__init__(sentence)
        self.sentence, self.term = sentence, term


#: A sentence that opens "For example" illustrates a rule; it is not one.
_EXAMPLE = re.compile(r"^For example\b", re.IGNORECASE)

#: Words that mark a sentence as stating a mechanical rule - a bonus, a
#: proficiency, a number, an automatic outcome - rather than setting colour. A
#: sentence naming the setting that matches is cleaned, or its entry left out;
#: one that does not is colour and is dropped.
_STATES_RULE = re.compile(
    r"\b(?:gain\w*|bonus\w*|penalt\w+|automatically|trained|(?-i:Speed)|critical\w*|(?-i:DC)|resist\w*|"
    r"immun\w+|saving throws?|damage|debilitat\w+|must be|can't|cannot|activity|add|select|choose|\d+(?:st|nd|rd|th)-rank|\d+)\b",
    re.IGNORECASE)


#: A prerequisite that excludes rather than requires ("You aren't a ...").
_NEGATED = re.compile(r"\b(?:not|never|aren['’]t|isn['’]t|don['’]t|doesn['’]t|haven['’]t|hasn['’]t)\b",
                      re.IGNORECASE)


class Reserved:
    """One game's Reserved Material: the terms its packs must not carry.

    The terms are data files under `reserved/`; a game may list several (Starfinder
    shares Pathfinder's planes and afterlife). Everything that filters text lives
    here, so nothing reads a module-level denylist.
    """

    def __init__(self, systems: list[str]):
        directory = pathlib.Path(__file__).with_name("reserved")
        terms: list[str] = []
        for system in systems:
            lines = (directory / f"{system}.txt").read_text(encoding="utf-8").splitlines()
            terms += [line.strip() for line in lines
                      if line.strip() and not line.lstrip().startswith("#")]
        self.term = "(?:" + "|".join(terms) + ")"
        self.pattern = re.compile(r"\b(" + "|".join(terms) + r")\b")
        self.clause = re.compile(r"\s*,?\s*(?:or|and)\s+(?:the\s+)?" + self.pattern.pattern)
        t = r"\b" + self.term + r"\b"
        # Ways to take only the phrase naming the setting out of a sentence that
        # states a rule, tried in order; the sentence is kept when none remains.
        # Each removes something illustrative or incidental. A phrase that scopes
        # the rule ("a bonus about Verces") is never removed: that would widen it,
        # so the entry is left out instead.
        self._phrases = [
            # (Abadar Lore, for example) / (including when in transit in the Drift)
            re.compile(r"\s*\((?:[^()]*?)" + t + r"[^()]*\)"),
            # ..., such as Oras Lore or Green Faith Lore.
            re.compile(r",?\s+(?:such as|like|for example|including)\b[^.;]*?" + t + r"[^.;]*(?=[.;])"),
            # "...and the Drift Lore skill." / "...or a creature allied with the Swarm," - a
            # last item that names the setting, up to the end of the clause
            re.compile(r"\s+(?:and|or)\s+(?:\S+\s+){0,9}?" + t + r"(?:\s+\w+){0,2}(?=[,.;]|$)"),
            # "adamantine, aucturnite, and noqual": one item of a comma list
            re.compile(r",\s+(?:the\s+)?(?:\w+\s+){0,2}" + t + r"(?:\s+\w+){0,2}(?=,)"),
            # "...once per day by meditating to realign yourself with the First World;"
            re.compile(r"\s+by\s+\w+ing\s+to\s+(?:\S+\s+){0,8}?" + t + r"(?=[;,.])"),
            # "The time spent in the Boneyard leaves..." / "their time in the Boneyard has left..."
            re.compile(r"(?:\s+spent)?\s+(?:in|within)\s+(?:the\s+)?" + t + r"(?=\s+(?:leaves?|has|have)\b)"),
            # ", the original language that was suppressed by the Veskarium."
            re.compile(r",\s+(?:the|a|an)\b[^,.;]*?" + t + r"[^,.;]*(?=[.;])"),
            re.compile(r"\s+(?:that|which|who)\b[^,.;]*?" + t + r"[^,.;]*(?=[.;])"),
        ]
        # "If X has decided ..., or if the target doesn't wish to return, ..."
        self._condition = re.compile(r"^If\b[^,.]*?" + t + r"[^,.]*?,?\s+or\s+(?:if\s+)?(?=the\b)")
        # "You gain Azlanti as a bonus language, and you can select ..."
        self._first_clause = re.compile(r"^[^,]*?" + t + r"[^,]*,\s+and\s+(?=you\b)", re.IGNORECASE)
        # "A favored weapon of Hellknights of the Order of the Eclipse, the spiked
        # head of this flail ...": an opening "A <word> <word> of ..." set off
        # before the subject. Only that shape, and never with a number in it, so a
        # phrase that scopes the rule ("A creature within 30 feet of the Swarm,
        # the target ...", "An ally who worships Pharasma, the target ...") stays.
        self._opening_phrase = re.compile(
            r"^(?:A|An)\s(?:[A-Za-z-]+\s){1,2}of\s[^,\d]*?" + t + r"[^,\d]*,\s+(?=the\b)")

    def search(self, value: str) -> re.Match | None:
        return self.pattern.search(value)

    def _without_phrase(self, sentence: str) -> str | None:
        """`sentence` with the phrase naming the setting taken out, or None if it can't be."""
        fixed = sentence
        if self._condition.search(fixed):
            fixed = self._condition.sub("If ", fixed, count=1)
        for opening in (self._first_clause, self._opening_phrase):
            if opening.search(fixed):
                fixed = opening.sub("", fixed, count=1)
                fixed = fixed[:1].upper() + fixed[1:]
        for phrase in self._phrases:
            if not self.search(fixed):
                break
            fixed = phrase.sub("", fixed)
        return None if self.search(fixed) else re.sub(r"\s+([,.;])", r"\1", fixed).strip()

    def scrub(self, body: str, item: bool = False, colour: str = "") -> str:
        """Drop every sentence, list item, table row or section that names the setting.

        A section under a heading that names it - Avatar's forms, one per deity -
        goes with its heading, up to the next heading, and an introduction left
        pointing at nothing ("...listed for your deity below:") goes too.

        A sentence that states a rule keeps its rule: only the phrase naming the
        setting goes. When that cannot be done, `RuleLost` is raised, and the
        caller leaves the whole entry out. It is raised too when sentences naming
        the setting were dropped and what is left, outside the heightened
        entries, is colour alone: the dropped sentences were the rule, though no
        keyword said so ("you know which direction to travel to reach the
        Starstone").

        Gear (`item=True`) often has no rule prose beyond `Upgrades: 1`, so
        colour alone is what is left of most items. There, only a dropped
        sentence with rule words (`_RULE_WORDS`) counts towards that check: the
        Laser Pistol's "the most popular sidearm in the Pact Worlds thanks to
        its reliability" is colour and goes, and the pistol stays.

        A sentence naming the setting that opens with `colour` was read by a person
        and is colour whatever words it holds, so it goes without either check.
        """
        kept_paragraphs: list[str] = []
        skipping = False
        dropped: tuple[str, str] | None = None
        for paragraph in body.split("\n\n"):
            if _heading(paragraph):
                skipping = bool(self.search(paragraph))
                if skipping:
                    continue
            elif skipping:
                continue
            lines = []
            for line in paragraph.split("\n"):
                if line.startswith("- ") or " | " in line:
                    found = self.search(line)
                    if not found:
                        lines.append(line)
                    elif dropped is None and (not item or _RULE_WORDS.search(line)):
                        dropped = (line, found.group(0))
                    continue
                sentences = []
                for sentence in _SENTENCE.split(line):
                    found = self.search(sentence)
                    if not found:
                        sentences.append(sentence)
                    elif colour and sentence.startswith(colour):
                        continue
                    elif _STATES_RULE.search(sentence) and not _EXAMPLE.search(sentence):
                        fixed = self._without_phrase(sentence)
                        if fixed is None:
                            raise RuleLost(sentence, found.group(0))
                        sentences.append(fixed)
                    elif dropped is None and (not item or _RULE_WORDS.search(sentence)):
                        dropped = (sentence, found.group(0))
                if sentences:
                    lines.append(" ".join(sentences))
            if any(l.strip() for l in lines):
                kept_paragraphs.append("\n".join(lines))
        while kept_paragraphs and kept_paragraphs[-1].rstrip().endswith(":"):
            kept_paragraphs.pop()
        # Nothing left at all is not this case: the caller stops the build on an
        # empty description, which wants a person to look.
        if dropped and kept_paragraphs and not any(
                _RULE_WORDS.search(k) for k in kept_paragraphs if not k.startswith("Heightened")):
            raise RuleLost(*dropped)
        return "\n\n".join(kept_paragraphs)

    def scrub_clause(self, value: str) -> str:
        """A short field loses only the clause naming the setting, not all of it."""
        return self.clause.sub("", value).strip()

    def kept(self, names) -> list[str]:
        """A list field (languages, lores, prerequisites) loses each member that names the setting."""
        return [n for n in names if n and not self.search(n)]

    def rules(self, markup: str, kind: str = "", item: bool = False, colour: str = "") -> str:
        return self.scrub(text(markup, kind), item=item, colour=colour)


#: Words that mark a sentence as a rule rather than colour. Deliberately broad:
#: a lead-in is trimmed only while none of these appear, so a rule is never cut
#: for want of a keyword - some colour survives instead.
_RULE_WORDS = re.compile(
    r"\b(gain\w*|increas\w*|proficien\w*|bonus\w*|penalt\w*|resist\w*|trait\w*|feats?|"
    r"reactions?|actions?|activit\w*|DC|sav\w+ throws?|saves?|damage|Hit Points|Speed|vision|"
    r"critical\w*|skills?|checks?|spells?|cantrips?|level|ignor\w*|reduc\w*|treat\w*|immun\w*|"
    r"frequency|trigger\w*|requirement\w*|conditions?|can|can't|cannot|must|choose|instead|"
    r"once|per|rounds?|minutes?|hours?|feet|Strike\w*|attack\w*|rolls?|trained|expert|master|"
    r"legendary|familiar|focus|lesson|curriculum|patron skill|spell list|muse|off-guard|target\w*)\b",
    re.IGNORECASE)

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\[(])")


def _heading(paragraph: str) -> bool:
    return len(paragraph.split()) <= 6 and not paragraph.rstrip().endswith((".", ":", ";", ","))


def without_flavour(markup: str) -> str:
    """Foundry marks an ancestry's or class's colour text as italic paragraphs."""
    return re.sub(r"<p>\s*<em>.*?</em>\s*</p>", "", markup or "", flags=re.S)


def from_first_rule(body: str, marker: str) -> str:
    """A background opens with a paragraph of colour; the rules start at `marker`."""
    paragraphs = body.split("\n\n")
    for index, paragraph in enumerate(paragraphs):
        if marker in paragraph.lower():
            return "\n\n".join(paragraphs[index:])
    return body


def lead_trimmed(body: str, whole_paragraphs: bool = False) -> str:
    """Drop colour from the start, up to the first sentence that states a rule.

    A feat opens with a sentence of colour before its rule; a subclass option
    or heritage may open with a whole paragraph of it.
    """
    paragraphs = body.split("\n\n")
    while (whole_paragraphs and len(paragraphs) > 1 and not _RULE_WORDS.search(paragraphs[0])
           and not _heading(paragraphs[0])):
        paragraphs.pop(0)
    sentences = _SENTENCE.split(paragraphs[0])
    while len(sentences) > 1 and not _RULE_WORDS.search(sentences[0]):
        sentences.pop(0)
    return "\n\n".join([" ".join(sentences)] + paragraphs[1:])


# --- sources ---------------------------------------------------------------------


def load(source: str, system: str, book: str, directory: str,
         res: Reserved) -> tuple[list[dict], int, list[tuple[str, str]]]:
    """One Foundry pack directory's items that `book` published under ORC.

    Returns them sorted by name, how many of the directory's items that book
    published at all, counting the ones whose names are Reserved Material and
    so are left out, and the names of those left out with the term each names.
    """
    items = []
    matched = 0
    dropped: list[tuple[str, str]] = []
    for path in sorted(glob.glob(os.path.join(source, "packs", system, directory, "**", "*.json"),
                                 recursive=True)):
        try:
            with open(path, encoding="utf-8") as handle:
                item = json.load(handle)
        except (json.JSONDecodeError, OSError) as error:
            fail(f"error: {path}: {error}")
        if not isinstance(item, dict) or "system" not in item:
            continue
        publication = item["system"].get("publication") or {}
        if publication.get("title") != book or publication.get("license") != "ORC":
            continue
        matched += 1
        # An entry named after the setting (First World Magic) is Reserved
        # Material in its name, so it is left out whole.
        named = res.search(item["name"])
        if named:
            dropped.append((item["name"], named.group(0)))
            continue
        items.append(item)
    return sorted(items, key=lambda i: i["name"]), matched, dropped


def item_name(uuid: str) -> str:
    return uuid.rsplit("Item.", 1)[-1]


def boosts(system: dict) -> str:
    parts = []
    for slot in (system.get("boosts") or {}).values():
        values = slot.get("value") or []
        if len(values) >= 6:
            parts.append("Free")
        elif values:
            parts.append(" or ".join(ATTRIBUTES[v] for v in values))
    return ", ".join(parts)


def actions(system: dict) -> str:
    kind = (system.get("actionType") or {}).get("value")
    count = (system.get("actions") or {}).get("value")
    if kind == "action" and count:
        return ACTIONS.get(str(count), "")
    return ACTIONS.get({"reaction": "R", "free": "F"}.get(kind, ""), "")


def traits(system: dict, res: Reserved | None = None) -> str:
    # A trait that names the setting ("Gap Touched") is left out of the list,
    # the way languages and lores are, so the field carries no Reserved term.
    values = [title(t) for t in (system.get("traits") or {}).get("value") or []]
    if res is not None:
        values = [v for v in values if v and not res.search(v)]
    return ", ".join(values)


def ancestry_rules(system: dict, res: Reserved) -> str:
    """What an ancestry gives, in words - its own text is colour only."""
    extra = system.get("additionalLanguages") or {}
    flaws = [ATTRIBUTES[v] for slot in (system.get("flaws") or {}).values() for v in slot.get("value") or []]
    parts = [
        f"Hit Points: {system.get('hp', 0)}. Size: {SIZES.get(system.get('size'), 'Medium')}. "
        f"Speed: {system.get('speed', 25)} feet.",
        f"Attribute boosts: {boosts(system)}." + (f" Attribute flaw: {', '.join(flaws)}." if flaws else ""),
        "Languages: " + ", ".join(res.kept(title(l) for l in (system.get("languages") or {}).get("value") or [])) + ".",
    ]
    if extra.get("value"):
        parts.append("Additional languages equal to your Intelligence modifier (if it's positive), "
                     "chosen from " + ", ".join(res.kept(title(l) for l in extra["value"])) + ".")
    if (system.get("vision") or "normal") != "normal":
        parts.append(f"{title(system['vision'])}.")
    parts.append(f"Traits: {traits(system, res)}.")
    body = res.rules(without_flavour((system.get("description") or {}).get("value")))
    return "\n\n".join(parts + ([body] if body else []))


def class_rules(name: str, system: dict, cfg: dict) -> str:
    """A class's starting numbers and proficiencies, in words."""
    saves = system.get("savingThrows") or {}
    trained = system.get("trainedSkills") or {}
    skills = [title(v) for v in trained.get("value") or []]
    parts = [
        "Key attribute: " + " or ".join(ATTRIBUTES[k] for k in (system.get("keyAbility") or {}).get("value") or []) + ".",
        f"Hit Points: {system.get('hp', 8)} plus your Constitution modifier at each level.",
        f"Perception: {RANKS[system.get('perception', 0)]}. Saving throws: Fortitude "
        f"{RANKS[saves.get('fortitude', 0)]}, Reflex {RANKS[saves.get('reflex', 0)]}, "
        f"Will {RANKS[saves.get('will', 0)]}.",
        "Skills: " + (f"trained in {', '.join(skills)}, and " if skills else "trained in ")
        + f"{trained.get('additional', 0)} more skills plus your Intelligence modifier.",
        "Class DC: Trained.",
    ]
    if system.get("spellcasting"):
        tradition = cfg["traditions"].get(name) or cfg["tradition_fallback"]
        parts.append(f"Spellcasting: Trained in {tradition.lower()} spell attack modifier and spell DC.")
    body = cfg["reserved"].rules(without_flavour((system.get("description") or {}).get("value")))
    return "\n\n".join(parts + ([body] if body else []))


def rarity(system: dict) -> str:
    return title((system.get("traits") or {}).get("rarity") or "common")


# --- equipment (item) ---------------------------------------------------

_CURRENCY = [("pp", "pp"), ("gp", "gp"), ("sp", "sp"), ("cp", "cp")]


def price_text(price, system: str = "pf2e") -> str:
    """Foundry's `system.price` as a book would print it: `3 gp, 2 sp`, or ``.

    A price Foundry sets for a bundle - Arrows (10) for 1 sp - carries `per`;
    the book's count goes after it, `1 sp per 10`, so one arrow is not 1 sp.

    Starfinder prices are in credits, which Foundry keeps in the `sp` slot
    (1 gp is 10 credits, as its sheet counts them): `30 credits`.
    """
    if not isinstance(price, dict):
        return ""
    value = price.get("value")
    if not isinstance(value, dict) or not value:
        return ""
    if system == "sf2e":
        credits = (100 * (value.get("pp") or 0) + 10 * (value.get("gp") or 0)
                   + (value.get("sp") or 0) + (value.get("cp") or 0) / 10)
        if not credits:
            return ""
        amount = int(credits) if float(credits).is_integer() else credits
        text = f"{amount:,} credit{'' if amount == 1 else 's'}"
    else:
        parts = [f"{value[key]} {label}" for key, label in _CURRENCY if value.get(key)]
        text = ", ".join(parts)
    per = price.get("per")
    if text and isinstance(per, int) and per > 1:
        text += f" per {per:,}"
    return text


def bulk_text(value) -> str:
    """Foundry stores Light Bulk as 0.1 and negligible Bulk as 0; a book prints `L` and `—`."""
    if value is None:
        return ""
    if value == 0:
        return "—"
    if value == 0.1:
        return "L"
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)


# Usage ids Foundry abbreviates, spelled out. The language file is not in the
# sparse checkout. The holy and unholy ids are named the wrong way round in
# Foundry: the Holy rune, which no unholy weapon can take, has `wo-holy-rune`.
# These follow the rule, as Foundry's labels do, not the id.
_USAGE_ABBREVIATED = {
    "etched-onto-lm-nonmetal-armor": "etched-onto-light-or-medium-nonmetal-armor",
    "etched-onto-med-heavy-armor": "etched-onto-medium-or-heavy-armor",
    "etched-onto-weapon-wo-holy-rune": "etched-onto-a-weapon-without-an-unholy-rune",
    "etched-onto-weapon-wo-unholy-rune": "etched-onto-a-weapon-without-a-holy-rune",
    "held-in-one-plus-hands": "held-in-one-or-more-hands",
    "installed-in-one-handed-weapon-grip": "installed-in-a-one-handed-weapon-grip",
    "installed-in-ranged-weapon-without-a-loudener": "installed-in-a-ranged-weapon-without-a-loudener",
    "installed-in-two-handed-weapon": "installed-in-a-two-handed-weapon",
    # "Other" tells a reader nothing.
    "other": "",
}


def usage_text(value) -> str:
    """A usage id as words: `held-in-one-hand` reads "Held in one hand"."""
    if not value:
        return ""
    value = _USAGE_ABBREVIATED.get(str(value), str(value))
    # Foundry writes some usage ids without the space ("worngloves").
    value = re.sub(r"^worn(?=[a-z])", "worn ", value)
    words = " ".join(value.replace("-", " ").split())
    # The id loses the hyphen a book keeps: "a two-handed weapon".
    words = re.sub(r"\b(one|two) handed\b", r"\1-handed", words)
    return words[:1].upper() + words[1:]


def damage_text(damage: dict) -> str:
    """A weapon's damage as a book prints it: `1d8 slashing`, `1 piercing`,
    `1 acid plus 1d6 persistent acid`."""
    parts = []
    kind = damage.get("damageType") or ""
    dice, die = damage.get("dice") or 0, damage.get("die") or ""
    if die and dice:
        parts.append(f"{dice}{die} {kind}".strip())
    elif dice:
        parts.append(f"{dice} {kind}".strip())
    persistent = damage.get("persistent") or {}
    if persistent.get("number") and persistent.get("faces"):
        parts.append(f"{persistent['number']}d{persistent['faces']} persistent "
                     f"{persistent.get('type') or kind}".strip())
    return " plus ".join(parts)


def _required(entry: dict, field: str):
    """`system[field]` of a Foundry item; missing, it stops the build naming both."""
    value = entry["system"].get(field)
    if value is None:
        fail(f'error: item "{entry["name"]}": Foundry field system.{field} is missing')
    return value


#: How many hands a weapon's usage id holds it in, as a book's Hands column prints it.
_HANDS = {"held-in-one-hand": "1", "held-in-two-hands": "2", "held-in-one-plus-hands": "1+",
          "held-in-one-or-two-hands": "1 or 2"}


def item_stats(entry: dict, grade: bool) -> dict:
    """The stat block a book prints for a weapon, armor or shield.

    Other gear gets none of these fields, rather than zeros that would read as
    real numbers; a weapon with no range (a melee weapon) gets no range.
    """
    s = entry["system"]
    kind = entry.get("type", "")
    stats: dict = {}
    if kind == "armor":
        stats = {
            "ac_bonus": _required(entry, "acBonus"), "dex_cap": _required(entry, "dexCap"),
            "check_penalty": _required(entry, "checkPenalty"),
            "speed_penalty": _required(entry, "speedPenalty"),
            "armor_category": title(_required(entry, "category")),
            "armor_group": title(s.get("group") or "")}
        if s.get("strength"):
            stats["strength_req"] = s["strength"]
    elif kind == "shield":
        hp = s.get("hp") or {}
        stats = {"ac_bonus": _required(entry, "acBonus"),
                 "speed_penalty": _required(entry, "speedPenalty"),
                 "hardness": s.get("hardness") or 0, "hit_points": hp.get("max") or 0}
        if hp.get("max"):
            # A shield's Broken Threshold is half its Hit Points; Foundry works it out.
            stats["broken_threshold"] = hp["max"] // 2
    elif kind == "weapon":
        damage = _required(entry, "damage")
        stats = {"weapon_category": title(_required(entry, "category")),
                 "weapon_group": title(s.get("group") or "")}
        # A grenade that only blinds or a smoke grenade deals no damage, and a
        # weapon worn on the hand is not held: those fields are left out.
        if damage_text(damage):
            stats["damage"] = damage_text(damage)
            stats["damage_type"] = title(damage.get("damageType") or "")
        hands = _HANDS.get((s.get("usage") or {}).get("value"))
        if hands:
            stats["hands"] = hands
        if s.get("range"):
            stats["range"] = s["range"]
        reload = (s.get("reload") or {}).get("value")
        if reload not in (None, ""):
            # Foundry's "-" is a weapon that is never reloaded; a book prints a dash.
            stats["reload"] = "—" if reload == "-" else str(reload)
        capacity = (s.get("ammo") or {}).get("capacity")
        if capacity:
            stats["capacity"] = capacity
        if s.get("expend"):
            stats["expend"] = s["expend"]
    if grade and stats and s.get("grade"):
        stats["grade"] = title(s["grade"])
    return stats


def build(source: str, system: str, book: str, cfg: dict,
          ids: dict[str, str]) -> tuple[dict[str, list[dict]], list[tuple[str, str, str]]]:
    """One book's content rows by kind, and what was left out as (name, kind, why).

    This writes nothing. An entry is left out when its name is Reserved Material,
    when it requires one that was, or when a sentence that states its rule names
    the setting and cannot be cleaned (`RuleLost`). One whose description comes
    out empty is an error: it would be a kept entry with nothing in it.
    """
    res: Reserved = cfg["reserved"]
    out: dict[str, list[dict]] = {k: [] for k in (
        "ancestry", "heritage", "background", "class", "feature", "feat", "spell", "item")}
    matched = 0
    omitted: list[tuple[str, str, str]] = []
    # The names left out so far; the feats pass below also adds the names of
    # feats that require one of them.
    left_out: set[str] = set()

    def load_all(directory: str, kind: str) -> list[dict]:
        nonlocal matched
        items, count, dropped = load(source, system, book, directory, res)
        matched += count
        for name, term in dropped:
            left_out.add(name)
            omitted.append((name, kind, f"named {term}"))
        return items

    def describe(name: str, kind: str, make) -> str | None:
        """An entry's description, or None when it must be left out; an empty one is an error."""
        try:
            body = make()
        except RuleLost as lost:
            left_out.add(name)
            omitted.append((name, kind, f"rule names {lost.term}"))
            return None
        if not body.strip():
            fail(f'error: {kind} "{name}": the description is empty once the setting is removed')
        return body

    def claim(name: str, kind: str) -> str:
        # First come keeps the plain slug; a later type with the same name -
        # the Shield Block class feature after the Shield Block feat - is
        # suffixed with its type.
        wanted = slug(name)
        entry_id = wanted if wanted not in ids else f"{wanted}-{kind}"
        ids[entry_id] = kind
        return entry_id

    by_name: dict[tuple[str, str], str] = {}

    # Load every directory before any output: the chain check below matches
    # requirements against the entries left out of every kind, not only the
    # feats - a feat can require a class feature or a heritage just as it can
    # a feat.
    feats = load_all("feats", "feat")
    classes = load_all("classes", "class")
    class_features = load_all("class-features", "feature")
    ancestry_features = load_all("ancestry-features", "feature")
    spells = load_all("spells", "spell")
    ancestries = load_all("ancestries", "ancestry")
    heritages = load_all("heritages", "heritage")
    backgrounds = load_all("backgrounds", "background")
    # Equipment comes from a directory the other kinds do not use.
    equipment = load_all("equipment", "item")

    # Every description is written before any entry is placed, so an entry left
    # out for its rule is known before the chain check and the id claims.
    feat_text = {f["name"]: describe(f["name"], "feat", lambda f=f: lead_trimmed(
        res.rules(f["system"]["description"]["value"]))) for f in feats if f["name"] not in left_out}
    feature_text = {("class", f["name"]): describe(f["name"], "feature", lambda f=f: lead_trimmed(
        res.rules(f["system"]["description"]["value"]), whole_paragraphs=True))
        for f in class_features if f["name"] not in left_out}
    feature_text.update({("ancestry", f["name"]): describe(f["name"], "feature", lambda f=f: res.rules(
        f["system"]["description"]["value"])) for f in ancestry_features if f["name"] not in left_out})
    spell_text = {f["name"]: describe(f["name"], "spell", lambda f=f: res.rules(
        f["system"]["description"]["value"], "spell")) for f in spells if f["name"] not in left_out}
    heritage_text = {f["name"]: describe(f["name"], "heritage", lambda f=f: lead_trimmed(
        res.rules(f["system"]["description"]["value"]), whole_paragraphs=True))
        for f in heritages if f["name"] not in left_out}
    background_text = {f["name"]: describe(f["name"], "background", lambda f=f: from_first_rule(
        res.rules(f["system"]["description"]["value"]), "attribute boost"))
        for f in backgrounds if f["name"] not in left_out}
    ancestry_text = {f["name"]: describe(f["name"], "ancestry", lambda f=f: ancestry_rules(f["system"], res))
                     for f in ancestries if f["name"] not in left_out}
    class_text = {f["name"]: describe(f["name"], "class", lambda f=f: class_rules(f["name"], f["system"], cfg))
                  for f in classes if f["name"] not in left_out}
    # Gear entries are terse: a battery or a round can carry no prose beyond its
    # stats, so an item's description is allowed to come out empty where a feat's
    # is not.
    item_text: dict[str, str] = {}
    colour = cfg.get("colour_sentences", {})
    for f in equipment:
        if f["name"] in left_out:
            continue
        try:
            item_text[f["name"]] = res.rules((f["system"].get("description") or {}).get("value"),
                                             item=True, colour=colour.get(f["name"], ""))
        except RuleLost as lost:
            left_out.add(f["name"])
            omitted.append((f["name"], "item", f"rule names {lost.term}"))

    # A feat that requires an entry left out goes with it, so a whole
    # archetype leaves when its dedication's name is Reserved Material: the
    # Starfinder Field Agent feats all require the dedication, and Veteran
    # Trap Finder requires one of those. Scrub Psyche requires the Gap
    # Influenced paradox, which Foundry writes in lower case, so the match
    # ignores case. Each pass adds the next link of the chain, until no
    # requirement names anything left out.
    changed = True
    while changed:
        changed = False
        for f in feats:
            if f["name"] in left_out:
                continue
            # A prerequisite that rules an entry out ("You aren't an aeonheart
            # living hologram") is not a requirement for it: Reprogram
            # Appearance is open to every other living hologram.
            required = [p.get("value", "")
                        for p in (f["system"].get("prerequisites") or {}).get("value") or []
                        if not _NEGATED.search(p.get("value", ""))]
            needs = [gone for gone in left_out for value in required
                     if re.search(r"\b" + re.escape(gone) + r"\b", value, re.IGNORECASE)]
            if needs:
                left_out.add(f["name"])
                omitted.append((f["name"], "feat", f"requires {needs[0]}"))
                changed = True
    # Feats come first in the output, so a feat keeps the plain id that
    # backgrounds point at.
    for f in feats:
        if f["name"] in left_out:
            continue
        s = f["system"]
        entry_id = claim(f["name"], "feat")
        by_name[("feat", f["name"])] = entry_id
        out["feat"].append({
            "_id": entry_id, "name": f["name"], "level": (s.get("level") or {}).get("value", 1),
            "category": title(s.get("category", "")), "actions": actions(s), "traits": traits(s, res),
            "rarity": rarity(s),
            "prerequisites": "; ".join(res.kept(res.scrub_clause(p.get("value", "")) for p in (s.get("prerequisites") or {}).get("value") or [])),
            "description": feat_text[f["name"]]})

    class_names = {c["name"].lower(): c["name"] for c in classes}
    for f in class_features:
        if f["name"] in left_out:
            continue
        s = f["system"]
        entry_id = claim(f["name"], "feature")
        by_name[("feature", f["name"])] = entry_id
        owners = [class_names[t] for t in (s.get("traits") or {}).get("value") or [] if t in class_names]
        out["feature"].append({
            "_id": entry_id, "name": f["name"], "origin": ", ".join(owners),
            "level": (s.get("level") or {}).get("value", 1), "actions": actions(s),
            "traits": traits(s, res), "description": feature_text[("class", f["name"])]})
    for f in ancestry_features:
        if f["name"] in left_out:
            continue
        s = f["system"]
        entry_id = claim(f["name"], "feature")
        by_name[("feature", f["name"])] = entry_id
        out["feature"].append({
            "_id": entry_id, "name": f["name"], "origin": "Ancestry", "level": 0,
            "actions": actions(s), "traits": traits(s, res),
            "description": feature_text[("ancestry", f["name"])]})

    for sp in spells:
        if sp["name"] in left_out:
            continue
        s = sp["system"]
        kinds = (s.get("traits") or {}).get("value") or []
        area = s.get("area") or {}
        defense = (s.get("defense") or {})
        save = (defense.get("save") or {}) if defense else {}
        duration = s.get("duration") or {}
        out["spell"].append({
            "_id": claim(sp["name"], "spell"), "name": sp["name"],
            # Foundry gives a cantrip level 1 and the cantrip trait; the book
            # lists cantrips apart, so they are rank 0 here.
            "rank": 0 if "cantrip" in kinds else (s.get("level") or {}).get("value", 1),
            "traditions": ", ".join(title(t) for t in (s.get("traits") or {}).get("traditions") or []),
            "traits": traits(s, res), "rarity": rarity(s),
            "cast": ACTIONS.get(str((s.get("time") or {}).get("value", "")),
                                str((s.get("time") or {}).get("value", ""))),
            "range": (s.get("range") or {}).get("value", "") or "",
            "area": f"{area['value']}-foot {area['type']}" if area and area.get("value") else "",
            "targets": (s.get("target") or {}).get("value", "") or "",
            "defense": (("basic " if save.get("basic") else "") + title(save.get("statistic", ""))).strip()
            if save else ("AC" if defense and defense.get("passive") else ""),
            "duration": ("sustained up to " if duration.get("sustained") else "") + (duration.get("value") or ""),
            "description": spell_text[sp["name"]]})

    for a in ancestries:
        if a["name"] in left_out:
            continue
        s = a["system"]
        features = [i["name"] for i in (s.get("items") or {}).values()
                    if ("feature", i["name"]) in by_name]
        flaws = [ATTRIBUTES[v] for slot in (s.get("flaws") or {}).values() for v in slot.get("value") or []]
        out["ancestry"].append({
            "_id": claim(a["name"], "ancestry"), "name": a["name"], "hp": s.get("hp", 0),
            "size": SIZES.get(s.get("size"), "Medium"), "speed": s.get("speed", 25),
            "boosts": boosts(s), "flaws": ", ".join(flaws), "rarity": rarity(s),
            "languages": ", ".join(res.kept(title(l) for l in (s.get("languages") or {}).get("value") or [])),
            "vision": title(s.get("vision") or "normal"),
            "feature_ids": ", ".join(by_name[("feature", n)] for n in features),
            "feature_names": ", ".join(n.replace(",", "") for n in features),
            "description": ancestry_text[a["name"]]})

    for h in heritages:
        if h["name"] in left_out:
            continue
        s = h["system"]
        out["heritage"].append({
            "_id": claim(h["name"], "heritage"), "name": h["name"],
            # A versatile heritage (Changeling, Nephilim) belongs to no one ancestry.
            "ancestry": ((s.get("ancestry") or {}).get("name") or "Versatile"),
            "rarity": rarity(s), "traits": traits(s, res), "description": heritage_text[h["name"]]})

    for b in backgrounds:
        if b["name"] in left_out:
            continue
        s = b["system"]
        automation = s.get("rules") or []
        feats = [item_name(i["uuid"]) for i in (s.get("items") or {}).values()]
        # Some grant their feat by rule instead; one that depends on a choice
        # (Cat Fall or Quick Jump) is named both ways and left for the player.
        granted = [item_name(r["uuid"]) for r in automation if r.get("key") == "GrantItem"]
        conditional = [item_name(r["uuid"]) for r in automation
                       if r.get("key") == "GrantItem" and r.get("predicate")]
        feats += [f for f in granted if f not in conditional]
        feat = next((f for f in feats if ("feat", f) in by_name), feats[0] if feats else "")
        if not feat and conditional:
            feat = " or ".join(conditional)
        either = [title(ch["value"]) for r in automation if r.get("key") == "ChoiceSet"
                  and isinstance(r.get("choices"), list)
                  for ch in r["choices"] if title(ch.get("value", "")) in cfg["skills"]]
        trained = s.get("trainedSkills") or {}
        out["background"].append({
            "_id": claim(b["name"], "background"), "name": b["name"], "boosts": boosts(s),
            "skills": [title(v) for v in trained.get("value") or [] if title(v) in cfg["skills"]],
            "either_skills": either,
            "lore": ", ".join(res.kept(trained.get("lore") or [])), "feat": feat,
            "feat_id": by_name.get(("feat", feat), ""), "rarity": rarity(s),
            "description": background_text[b["name"]]})

    for c in classes:
        if c["name"] in left_out:
            continue
        s = c["system"]
        first = [i["name"] for i in sorted((s.get("items") or {}).values(), key=lambda i: i["name"])
                 if i["level"] == 1 and ("feature", i["name"]) in by_name]
        either = [title(ch["value"]) for r in s.get("rules") or [] if r.get("key") == "ChoiceSet"
                  and isinstance(r.get("choices"), list)
                  for ch in r["choices"] if title(ch.get("value", "")) in cfg["skills"]]
        saves = s.get("savingThrows") or {}
        defenses = s.get("defenses") or {}
        trained = s.get("trainedSkills") or {}
        out["class"].append({
            "_id": claim(c["name"], "class"), "name": c["name"], "hp_per_level": s.get("hp", 8),
            "key_ability": ", ".join(ATTRIBUTES[k] for k in (s.get("keyAbility") or {}).get("value") or []),
            # Ranks as the sheet's proficiency values: trained is 2, legendary 8.
            "perception": 2 * s.get("perception", 0), "fortitude": 2 * saves.get("fortitude", 0),
            "reflex": 2 * saves.get("reflex", 0), "will": 2 * saves.get("will", 0),
            "unarmored": 2 * defenses.get("unarmored", 0), "light_armor": 2 * defenses.get("light", 0),
            "medium_armor": 2 * defenses.get("medium", 0), "heavy_armor": 2 * defenses.get("heavy", 0),
            "armor": ", ".join(f"{RANKS[defenses[k]]} in {k} armor" if k != "unarmored" else
                               f"{RANKS[defenses[k]]} in unarmored defense"
                               for k in ("unarmored", "light", "medium", "heavy") if defenses.get(k)),
            "weapons": ", ".join(f"{RANKS[r]} in {k} " + ("attacks" if k == "unarmed" else "weapons")
                                 for k, r in (s.get("attacks") or {}).items() if isinstance(r, int) and r),
            "trained_skills": [title(v) for v in trained.get("value") or [] if title(v) in cfg["skills"]],
            "either_skills": either,
            "additional_skills": trained.get("additional", 0),
            "skill_options": cfg["skills"],
            "tradition": cfg["traditions"].get(c["name"], "") if s.get("spellcasting") else "",
            "spellcaster": bool(s.get("spellcasting")),
            "feature_ids": ", ".join(by_name[("feature", n)] for n in first),
            "feature_names": ", ".join(n.replace(",", "") for n in first),
            "description": class_text[c["name"]]})

    # Equipment becomes the pack's `item` reference type.
    for it in equipment:
        if it["name"] in left_out:
            continue
        s = it["system"]
        tr = traits(s, res)
        desc = item_text[it["name"]]
        if not desc.strip():
            # Foundry carries no prose for this entry - a battery, a keycard -
            # so it is described by its type, level and traits.
            cat = title(it.get("type", "")) or "Item"
            lvl = (s.get("level") or {}).get("value", 0)
            desc = cat + (f" (level {lvl})" if lvl else "") + (f"; traits: {tr}" if tr else "") + "."
        out["item"].append({
            "_id": claim(it["name"], "item"), "name": it["name"],
            "level": (s.get("level") or {}).get("value", 0),
            "price": price_text(s.get("price"), system),
            # Foundry stores a coin's Bulk as the 1 that 1,000 coins weigh, and
            # applies the 1,000 in code; the book prints the rule, so the entry does.
            "bulk": ("1 per 1,000 coins" if s.get("category") == "coin"
                     else bulk_text((s.get("bulk") or {}).get("value"))),
            "traits": tr, "rarity": rarity(s),
            "usage": usage_text((s.get("usage") or {}).get("value")),
            "category": title(it.get("type", "")),
            **item_stats(it, system == "sf2e"),
            "description": desc})

    if not matched:
        fail(f'error: book "{book}": no ORC items found in {os.path.join(source, "packs", system)}')
    return out, omitted


#: The one public source the packs are built from; their READMEs pin a commit of it.
#: GitHub ignores the case of an owner and repository name.
PUBLIC_REPO = re.compile(r"^(?:https://|ssh://)?(?:[^@/]+@)?github\.com[:/]foundryvtt/pf2e(?:\.git)?/?$",
                         re.IGNORECASE)


def check_source(source: str) -> str:
    """The commit `source` is at, once it is known to be public foundryvtt/pf2e.

    A pack's README pins a commit anyone can check out. A checkout of a fork, a
    commit that exists only locally, or files edited since that commit would
    build packs nobody else can rebuild, so the run stops before writing anything.
    """
    def git(*args: str) -> str | None:
        """The command's output, or None when it fails."""
        try:
            done = subprocess.run(["git", "-C", source, *args], capture_output=True, text=True)
        except FileNotFoundError:
            fail("error: git: not found; the converter needs it to check where its source came from")
        return done.stdout.strip() if done.returncode == 0 else None

    url = git("remote", "get-url", "origin")
    if not url:
        fail(f"error: {source}: not a git checkout of foundryvtt/pf2e; clone "
             "https://github.com/foundryvtt/pf2e.git and check out the commit the pack's README pins")
    if not PUBLIC_REPO.search(url):
        fail(f"error: {source}: its origin is {url}, not https://github.com/foundryvtt/pf2e; "
             "build only from the public repository")
    head = git("rev-parse", "--verify", "HEAD")
    if not head or not git("branch", "-r", "--contains", head, "--list", "origin/*"):
        fail(f"error: {source}: commit {(head or 'HEAD')[:10]} is not on any branch of "
             "foundryvtt/pf2e (git fetch origin, or check out a public commit)")
    # Only the JSON the converter reads; an ignored file is read like any other.
    changed = git("status", "--porcelain", "--untracked-files=all", "--ignored", "--",
                  ":(glob)packs/**/*.json", ":(glob)static/lang/*.json")
    if changed is None:
        fail(f"error: {source}: git status failed, so its files can't be checked against {head[:10]}")
    if changed:
        lines = changed.splitlines()
        fail(f"error: {source}: {len(lines)} file(s) differ from commit {head[:10]}, "
             f"such as {lines[0].split(maxsplit=1)[1]}; restore them, or use a fresh clone")
    return head


def run(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(
        description="Build content packs from a sparse checkout of foundryvtt/pf2e.")
    parser.add_argument("source", nargs="?", default=".", help="path to that checkout")
    parser.add_argument("--system", choices=sorted(SYSTEMS), default="pf2e",
                        help="which game's content to build")
    parser.add_argument("--book", help="build one book of that system instead of all of them")
    args = parser.parse_args(argv)
    # The denylist travels with the system's config, so every filter gets it
    # from `cfg` and nothing reads a module-level copy.
    cfg = {**SYSTEMS[args.system], "reserved": Reserved(SYSTEMS[args.system]["terms"])}

    books = cfg["books"]
    if args.book is not None:
        if args.book not in books:
            fail(f'error: book "{args.book}": {args.system} has no such book; '
                 "choose from " + ", ".join(books))
        books = {args.book: books[args.book]}
        # Ids are claimed across every book in one run; one book alone gets a
        # fresh namespace and can take different suffixes, so never commit it.
        print(f'warning: --book builds "{args.book}" alone, so its ids may differ from a '
              "combined build; do not commit its output", file=sys.stderr)

    head = check_source(args.source)
    print(f"building from foundryvtt/pf2e at {head}", file=sys.stderr)
    packs_dir = os.path.join(args.source, "packs", args.system)
    if not os.path.isdir(packs_dir):
        fail(f"error: {packs_dir}: not found (sparse-checkout packs/{args.system}/...?)")
    for name in cfg.get("required_directories", []):
        if not os.path.isdir(os.path.join(packs_dir, name)):
            fail(f"error: {os.path.join(packs_dir, name)}: not found "
                 f"(sparse-checkout packs/{args.system}/{name}?)")
    LANG.clear()
    for name in cfg.get("lang_files", []):
        lang = os.path.join(args.source, "static", "lang", f"{name}.json")
        if not os.path.isfile(lang):
            fail(f"error: {lang}: not found (sparse-checkout static/lang?)")
        with open(lang, encoding="utf-8") as handle:
            LANG.append(json.load(handle))

    # One id namespace for the whole run, since a sheet installs a system's packs
    # together, and every book is built before any pack is written.
    ids: dict[str, str] = {}
    built = [(pack_id, build(args.source, args.system, book, cfg, ids))
             for book, pack_id in books.items()]
    packs = [(pack_id, rows) for pack_id, (rows, _) in built]
    for pack_id, (_, omitted) in built:
        for name, kind, why in sorted(omitted, key=lambda o: (o[1], o[0])):
            print(f"left out of {pack_id}: {kind} {name} ({why})", file=sys.stderr)
    for pack_id, rows in packs:
        pack = ROOT / "content-packs" / pack_id
        pack.mkdir(parents=True, exist_ok=True)
        for kind, entries in rows.items():
            if kind in cfg.get("withheld_kinds", {}).get(pack_id, []):
                continue
            (pack / f"{kind}.json").write_text(json.dumps(entries, indent=1, ensure_ascii=False) + "\n")
            print(f"{kind:11} {len(entries)}" if len(packs) == 1
                  else f"{pack_id} {kind:11} {len(entries)}")


if __name__ == "__main__":
    run(sys.argv[1:])
