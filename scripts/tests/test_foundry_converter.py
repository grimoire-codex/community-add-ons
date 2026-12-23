"""Tests for the Foundry converter, `scripts/foundry-pf2e/import_pf2e.py`.

These cover the text the converter writes into the Pathfinder and Starfinder
content packs: what happens to a sentence that names the setting, how Foundry's
action ids and formulas read, and what makes a build stop.
"""
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def load_module(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, REPO / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


conv = load_module("import_pf2e", "scripts/foundry-pf2e/import_pf2e.py")


#: The real check, for the source tests at the end; every other test builds from a
#: fixture tree that is not a git checkout.
check_source = conv.check_source


@pytest.fixture(autouse=True)
def any_source(monkeypatch):
    monkeypatch.setattr(conv, "check_source", lambda source: "0" * 40)


@pytest.fixture(scope="module")
def sf2e():
    return conv.Reserved(conv.SYSTEMS["sf2e"]["terms"])


# --- which terms apply ------------------------------------------------------------


def test_starfinder_also_reserves_pathfinders_planes_and_afterlife(sf2e):
    for term in ("Boneyard", "Heaven", "Nirvana", "Outer Rifts", "Astral Plane", "Plane of Fire"):
        assert sf2e.search(f"a trip to the {term}"), term


def test_starfinder_reserves_aucturn_and_what_is_named_after_it(sf2e):
    assert sf2e.search("the planet Aucturn")
    assert sf2e.search("adamantine, aucturnite, and noqual")


def test_hell_is_reserved_but_not_the_bullet_hell_feat(sf2e):
    assert sf2e.search("sent to Hell")
    assert not sf2e.search("Bullet Hell")


def test_pathfinder_terms_do_not_include_starfinders():
    pf = conv.Reserved(conv.SYSTEMS["pf2e"]["terms"])
    assert not pf.search("the Drift")
    assert pf.search("the Boneyard")


# --- a sentence that states a rule keeps it ----------------------------------------


@pytest.mark.parametrize("before, after", [
    # an example in brackets
    ("Creatures anathema to your deity (such as undead for Pharasma or Sarenrae) take a -1 status penalty.",
     "Creatures anathema to your deity take a -1 status penalty."),
    # a trailing "such as"
    ("You gain the Additional Lore skill feat for one Lore skill of your choice, "
     "such as Oras Lore or Green Faith Lore.",
     "You gain the Additional Lore skill feat for one Lore skill of your choice."),
    # one of two conditions
    ("If Pharasma has decided that the creature's time has come (at the GM's discretion), or if the "
     "creature doesn't wish to return to life, this spell automatically fails.",
     "If the creature doesn't wish to return to life, this spell automatically fails."),
    ("If Pharasma has decided that the target's time has come or the target doesn't wish to return, "
     "this ritual automatically fails.",
     "If the target doesn't wish to return, this ritual automatically fails."),
    # a clause tacked on after the rule
    ("You gain the Additional Lore feat, and you learn Morandomandranan, the original language "
     "that was suppressed by the Veskarium.",
     "You gain the Additional Lore feat, and you learn Morandomandranan."),
    # the last item
    ("You're trained in the Piloting skill and the Drift Lore skill.",
     "You're trained in the Piloting skill."),
    ("If you roll a success against an effect from a creature with the kucharn trait or a creature "
     "that you know is allied with the Swarm, you get a critical success instead.",
     "If you roll a success against an effect from a creature with the kucharn trait, "
     "you get a critical success instead."),
    # an item in the middle of a list
    ("Add the following precious materials: adamantine (standard-grade), aucturnite, and noqual.",
     "Add the following precious materials: adamantine (standard-grade), and noqual."),
    # a participle
    ("The time spent in the Boneyard leaves the target Clumsy 2 for 1 week.",
     "The time leaves the target Clumsy 2 for 1 week."),
    ("Their time in the Boneyard has left them temporarily debilitated.",
     "Their time has left them temporarily debilitated."),
    # the first of two clauses
    ("You gain Azlanti as a bonus language, and you can select ancestry feats from the human ancestry.",
     "You can select ancestry feats from the human ancestry."),
])
def test_only_the_phrase_naming_the_setting_goes(sf2e, before, after):
    assert sf2e.scrub(before) == after


def test_a_rule_that_cannot_be_cleaned_leaves_the_entry_out(sf2e):
    for sentence in ("While you're in the Drift, you gain the cosmic trait.",
                     "You gain a +1 circumstance bonus on Society checks to Recall Knowledge about Verces.",
                     "You gain Entropy Strike and Skyfire Wings as 3rd-rank occult innate spells."):
        with pytest.raises(conv.RuleLost) as lost:
            sf2e.scrub("A first sentence.\n" + sentence)
        assert lost.value.sentence == sentence


def test_colour_naming_the_setting_is_dropped(sf2e):
    body = "You gain a +1 status bonus to Will saves.\n\nYour ancestors fled the Swarm long ago."
    assert sf2e.scrub(body) == "You gain a +1 status bonus to Will saves."


def test_an_example_naming_the_setting_is_dropped_not_a_lost_rule(sf2e):
    body = ("You gain a +1 bonus. For example, if you were making an Abadarcorp travel suit, "
            "the GM might give you half your bonus.")
    assert sf2e.scrub(body) == "You gain a +1 bonus."


def test_a_phrase_that_scopes_a_rule_is_not_removed_to_widen_it(sf2e):
    # Dropping "about Verces" would turn a narrow bonus into a general one.
    with pytest.raises(conv.RuleLost):
        sf2e.scrub("You gain a +1 circumstance bonus on checks about Verces and verthanis.")


def test_an_entry_left_with_colour_and_no_rule_is_left_out(sf2e):
    # Neither rule sentence has a rule keyword, so each is dropped as colour;
    # what is left is colour and a heightened entry, so the rule is gone.
    body = ("In your mind's eye, you chart a path through the cosmos. If you're in Pact Worlds "
            "space, you know which direction to travel to reach the Starstone.\n\n"
            "Heightened (7th) You can instead know the direction to a familiar location.")
    with pytest.raises(conv.RuleLost) as lost:
        sf2e.scrub(body)
    assert lost.value.term == "Pact Worlds"


def test_colour_dropped_beside_a_rule_does_not_leave_the_entry_out(sf2e):
    body = "Your ancestors fled the Swarm. You can Stride twice."
    assert sf2e.scrub(body) == "You can Stride twice."


def test_an_items_colour_naming_the_setting_goes_and_the_item_stays(sf2e):
    # Laser Pistol: `Upgrades: 1` and a paragraph of colour, no rule prose.
    body = ("Upgrades: 1\n\nThis compact pistol is the most popular sidearm in the Pact Worlds "
            "thanks to its reliability. Most common laser pistols have a lightweight polycarbon body.")
    assert sf2e.scrub(body, item=True) == (
        "Upgrades: 1\n\nMost common laser pistols have a lightweight polycarbon body.")


def test_an_items_rule_naming_the_setting_still_leaves_it_out(sf2e):
    body = "Upgrades: 1\n\nIt deals 1d6 fire damage to creatures in the Drift Beacon's area."
    with pytest.raises(conv.RuleLost) as lost:
        sf2e.scrub(body, item=True)
    assert lost.value.term == "Drift"


def test_an_item_left_with_colour_after_a_rule_sentence_goes_is_left_out(sf2e):
    # "focus" is a rule word, so the dropped sentence may have been the rule.
    body = ("Upgrades: 0\n\nA mainstay of the Azlanti Star Empire, this rifle has a slot to "
            "focus its beams.")
    with pytest.raises(conv.RuleLost):
        sf2e.scrub(body, item=True)


def test_an_items_colour_beside_its_rules_goes(sf2e):
    body = ("Developed by scientists who survived a Swarm attack, this augmentation spits acid.\n\n"
            "Effect You exhale acid in a 15-foot cone, dealing 3d6 acid damage.")
    # Despoiler Maw: "attack" is a rule word, but the item's rules are still there.
    assert sf2e.scrub(body, item=True) == \
        "Effect You exhale acid in a 15-foot cone, dealing 3d6 acid damage."


def test_a_sentence_read_as_colour_goes_whatever_words_it_holds(sf2e):
    body = ("Upgrades: 0\n\nA mainstay of the Azlanti Star Empire, this rifle has a slot to "
            "focus its beams.")
    assert sf2e.scrub(body, item=True, colour="A mainstay of the") == "Upgrades: 0"
    # Foundry rewrote the sentence, so nobody has read it yet.
    with pytest.raises(conv.RuleLost):
        sf2e.scrub(body, item=True, colour="A favorite of the")


def test_a_colour_exception_does_not_touch_a_sentence_without_the_setting(sf2e):
    body = "Upgrades: 1\n\nThis blade is well balanced."
    assert sf2e.scrub(body, item=True, colour="This blade") == body


# --- a build stops, or leaves an entry out ------------------------------------------


def foundry_feat(name: str, description: str) -> dict:
    return {"name": name, "system": {
        "publication": {"title": "Starfinder Player Core", "license": "ORC"},
        "description": {"value": description}, "level": {"value": 1}, "category": "general",
        "traits": {"value": [], "rarity": "common"}, "prerequisites": {"value": []},
        "actionType": {"value": "passive"}, "actions": {"value": None}}}


def foundry_tree(tmp_path: Path, *feats: dict) -> Path:
    directory = tmp_path / "packs" / "sf2e" / "feats"
    directory.mkdir(parents=True)
    for feat in feats:
        (directory / (feat["name"].lower().replace(" ", "-") + ".json")).write_text(json.dumps(feat))
    return tmp_path


def sf2e_config() -> dict:
    return {**conv.SYSTEMS["sf2e"], "reserved": conv.Reserved(conv.SYSTEMS["sf2e"]["terms"])}


def test_a_kept_entry_with_an_empty_description_fails_the_build(tmp_path, capsys):
    source = foundry_tree(tmp_path, foundry_feat("Empty Feat", "<p>The Drift is home to you.</p>"))
    with pytest.raises(SystemExit):
        conv.build(str(source), "sf2e", "Starfinder Player Core", sf2e_config(), {})
    error = capsys.readouterr().err
    assert "Empty Feat" in error and "empty" in error


def test_an_entry_that_loses_its_rule_is_left_out_and_listed(tmp_path):
    source = foundry_tree(
        tmp_path,
        foundry_feat("Walker", "<p>While you're in the Drift, you gain the cosmic trait.</p>"),
        foundry_feat("Plain Feat", "<p>You gain a +1 status bonus to Will saves.</p>"))
    out, omitted = conv.build(str(source), "sf2e", "Starfinder Player Core", sf2e_config(), {})
    assert [f["name"] for f in out["feat"]] == ["Plain Feat"]
    assert omitted == [("Walker", "feat", "rule names Drift")]


def test_a_feat_that_requires_one_left_out_for_its_rule_goes_with_it(tmp_path):
    follower = foundry_feat("Follow Up", "<p>You gain a +1 status bonus to Will saves.</p>")
    follower["system"]["prerequisites"] = {"value": [{"value": "Walker"}]}
    source = foundry_tree(
        tmp_path,
        foundry_feat("Walker", "<p>While you're in the Drift, you gain the cosmic trait.</p>"),
        follower)
    out, omitted = conv.build(str(source), "sf2e", "Starfinder Player Core", sf2e_config(), {})
    assert out["feat"] == []
    assert {name for name, _, _ in omitted} == {"Walker", "Follow Up"}


def test_a_prerequisite_that_excludes_a_left_out_entry_does_not_take_a_feat_with_it(tmp_path):
    # Reprogram Appearance is open to every living hologram but the one left out.
    open_to_others = foundry_feat("Open To Others", "<p>You gain a +1 status bonus to Will saves.</p>")
    open_to_others["system"]["prerequisites"] = {"value": [{"value": "You aren’t a Walker."}]}
    source = foundry_tree(
        tmp_path,
        foundry_feat("Walker", "<p>While you're in the Drift, you gain the cosmic trait.</p>"),
        open_to_others)
    out, omitted = conv.build(str(source), "sf2e", "Starfinder Player Core", sf2e_config(), {})
    assert [f["name"] for f in out["feat"]] == ["Open To Others"]
    assert omitted == [("Walker", "feat", "rule names Drift")]


def test_two_builds_take_their_denylist_from_their_own_config(tmp_path):
    # Nothing is read from a module-level copy: the same text filters differently
    # under each game's config.
    source = foundry_tree(tmp_path, foundry_feat("Plain Feat", "<p>You gain a +1 bonus. The Drift is vast.</p>"))
    sf, pf = sf2e_config(), {**conv.SYSTEMS["pf2e"], "reserved": conv.Reserved(conv.SYSTEMS["pf2e"]["terms"])}
    sf_out, _ = conv.build(str(source), "sf2e", "Starfinder Player Core", sf, {})
    pf_out, _ = conv.build(str(source), "sf2e", "Starfinder Player Core", pf, {})
    assert sf_out["feat"][0]["description"] == "You gain a +1 bonus."
    assert pf_out["feat"][0]["description"] == "You gain a +1 bonus. The Drift is vast."


# --- Foundry's own syntax ------------------------------------------------------------


@pytest.mark.parametrize("slug, name", [
    ("make-an-impression", "Make an Impression"),
    ("create-a-diversion", "Create a Diversion"),
    ("maneuver-in-flight", "Maneuver in Flight"),
    ("treat-wounds", "Treat Wounds"),
    ("subsist", "Subsist"),
])
def test_an_action_id_reads_as_the_actions_name(slug, name):
    assert conv.action_name(slug) == name
    assert conv.text(f"You can [[/act {slug}]].") == f"You can {name}."


def test_an_action_macro_keeps_its_label_and_drops_its_parameters():
    assert conv.text("[[/act treat-wounds]]{Treat Wounds}") == "Treat Wounds"
    assert conv.text("[[/act subsist variant=1 statistic=survival]]") == "Subsist"


def test_a_roll_macro_is_not_made_into_a_name():
    assert conv.text("Roll [[/r 1d20 #check]].") == "Roll 1d20."


@pytest.mark.parametrize("formula, words", [
    ("(@item.rank+1)d8", "(the spell's rank + 1)d8"),
    ("floor(@actor.level/2)d8", "(half your level, rounded down)d8"),
    ("ceil(@item.level/2)d6", "(half the spell's rank, rounded up)d6"),
    ("(@actor.level)d8", "(your level)d8"),
    ("3*@item.rank", "3 x the spell's rank"),
    ("max(@actor.level, 10)", "the higher of your level and 10"),
    ("ceil(@actor.level/2)", "(half your level, rounded up)"),
])
def test_a_foundry_formula_is_said_in_words(formula, words):
    assert conv._formula(formula, "spell") == words


def test_damage_with_a_formula_leaves_no_foundry_syntax():
    out = conv.text("takes @Damage[(floor(@actor.level/4)+1)d6[piercing]] damage, "
                    "and @Damage[(2d6+4)[fire]] and @Damage[@item.rank[bleed]]", "spell")
    assert not re.search(r"@|floor", out)
    assert "2d6+4 fire" in out
    assert "the spell's rank bleed" in out


def test_an_effect_item_link_is_not_text():
    assert conv.text("Cast it. @UUID[Compendium.pf2e.spell-effects.Item.Spell Effect: Bless]") == "Cast it."
    assert conv.text("Go. @UUID[Compendium.sf2e.feat-effects.Item.Effect: Take Cover]") == "Go."
    # but an ordinary item link keeps its name
    assert conv.text("@UUID[Compendium.pf2e.equipment-srd.Item.Healing Potion]") == "Healing Potion"
    # and a link with a label of its own is the label's words
    assert conv.text("is then @UUID[Compendium.pf2e.feat-effects.Item.Effect: Immunity]{immune} to it") == "is then immune to it"


@pytest.mark.parametrize("check, words", [
    ("@Check[reflex|against:soldier|basic|options:area-effect] save", "basic Reflex save"),
    ("@Check[fortitude|dc:20|basic] save", "DC 20 basic Fortitude save"),
    ("@Check[type:will|basic:true] save", "basic Will save"),
    ("@Check[reflex] save", "Reflex save"),
    # the text says "basic" and so does the check
    ("a basic @Check[fortitude|against:spell|basic] save", "a basic Fortitude save"),
])
def test_a_basic_check_keeps_its_save(check, words):
    assert conv.text(check) == words


def test_a_link_reads_as_its_label_or_its_name():
    journal = "@UUID[Compendium.pf2e.journals.JournalEntry.k.JournalEntryPage.w#arcane-schools]"
    # a rules-page link with a label of its own is words in the sentence
    assert conv.text(f"you choose your {journal}{{arcane school}}, which") == "you choose your arcane school, which"
    # but one without a label, or alone in its paragraph, points at the book
    assert conv.text(f"Read it. {journal}") == "Read it."
    assert conv.text(f"<p>You gain it.</p><p>{journal}{{Druid}}</p>") == "You gain it."
    # a bare link to a creature reads as its name
    assert conv.text("piloting a @UUID[Compendium.sf2e.rulebook-bestiaries.Actor.Hoverboard], you") == \
        "piloting a Hoverboard, you"


def test_an_ancestry_without_a_flaw_says_none():
    system = {"hp": 8, "size": "med", "speed": 25, "boosts": {"0": {"value": []}, "1": {"value": []}},
              "flaws": {"0": {"value": []}}, "languages": {"value": ["common"]}}
    assert "flaw" not in conv.ancestry_rules(system, conv.Reserved(conv.SYSTEMS["pf2e"]["terms"]))


# --- the converted packs --------------------------------------------------------------

PACKS = ("pf2e-player-core", "sf2e-player-core", "sf2e-tech-core")


def pack_entries(pack: str):
    for path in sorted((REPO / "content-packs" / pack).glob("*.json")):
        if path.name != "_meta.json":
            for entry in json.loads(path.read_text()):
                yield path.stem, entry


@pytest.mark.parametrize("pack", PACKS)
def test_no_converted_text_carries_foundry_syntax(pack):
    for kind, entry in pack_entries(pack):
        description = entry.get("description") or ""
        assert not re.search(r"@(?:actor|item)\.|\b(?:floor|ceil)\(|Effect: |basic Basic|\b(?:a|an|the|your|for) [,.]",
                             description), (kind, entry["name"])
        for slug_ in ("make-an-impression", "gather-information", "treat-wounds", "recall-knowledge",
                      "take-cover", "tumble-through", "high-jump", "long-jump", "identify-magic"):
            assert slug_ not in description, (kind, entry["name"], slug_)


@pytest.mark.parametrize("pack", PACKS)
def test_every_entry_carries_a_description(pack):
    for kind, entry in pack_entries(pack):
        if "description" in entry:
            assert entry["description"].strip(), (kind, entry["name"])


@pytest.mark.parametrize("pack", ["sf2e-player-core", "sf2e-tech-core"])
def test_the_starfinder_packs_name_no_reserved_term(pack, sf2e):
    for kind, entry in pack_entries(pack):
        for field, value in entry.items():
            if isinstance(value, str):
                assert not sf2e.search(value), (kind, entry["name"], field)


def test_the_two_starfinder_packs_do_not_reuse_each_others_ids():
    ids = [{e["_id"] for _, e in pack_entries(p)} for p in ("sf2e-player-core", "sf2e-tech-core")]
    assert not ids[0] & ids[1]


# --- build_index.py: an id may repeat across packs and types ---------------------------


def test_the_same_id_in_two_packs_or_two_types_is_valid(tmp_path, monkeypatch):
    build_index = load_module("build_index", "scripts/build_index.py")
    packs = tmp_path / "content-packs"
    meta = json.loads((REPO / "content-packs" / "sf2e-tech-core" / "_meta.json").read_text())
    for pack_id in ("one", "two"):
        directory = packs / pack_id
        directory.mkdir(parents=True)
        (directory / "_meta.json").write_text(json.dumps({**meta, "pack_id": pack_id,
                                                          "schema_id": "elsewhere", "content_types": {
                                                              "spell": {}, "feat": {}}}))
        (directory / "spell.json").write_text(json.dumps([{"_id": "fireball", "name": "Fireball"}]))
        (directory / "feat.json").write_text(json.dumps([{"_id": "fireball", "name": "Fireball"}]))
    shutil.copytree(REPO / "schema", tmp_path / "schema")
    monkeypatch.setattr(build_index, "ROOT", tmp_path)
    monkeypatch.setattr(build_index, "PACK_DIR", packs)
    monkeypatch.setattr(build_index, "SHEET_DIR", tmp_path / "character-sheets")
    _, errors = build_index.build_content_packs()
    assert not [e for e in errors if "also in" in e], errors


def test_an_id_repeated_inside_one_file_is_still_an_error(tmp_path, monkeypatch):
    build_index = load_module("build_index", "scripts/build_index.py")
    packs = tmp_path / "content-packs" / "one"
    packs.mkdir(parents=True)
    meta = json.loads((REPO / "content-packs" / "sf2e-tech-core" / "_meta.json").read_text())
    (packs / "_meta.json").write_text(json.dumps({**meta, "pack_id": "one", "schema_id": "elsewhere"}))
    (packs / "spell.json").write_text(json.dumps([{"_id": "a", "name": "A"}, {"_id": "a", "name": "B"}]))
    shutil.copytree(REPO / "schema", tmp_path / "schema")
    monkeypatch.setattr(build_index, "ROOT", tmp_path)
    monkeypatch.setattr(build_index, "PACK_DIR", tmp_path / "content-packs")
    monkeypatch.setattr(build_index, "SHEET_DIR", tmp_path / "character-sheets")
    _, errors = build_index.build_content_packs()
    assert any("twice" in e for e in errors), errors


# --- the Hellknight opening phrase ---------------------------------------------------


@pytest.mark.parametrize("sentence", [
    "A creature within 30 feet of the Swarm, the target takes 2d6 fire damage.",
    "An ally who worships Pharasma, the target gains a +1 status bonus.",
])
def test_an_opening_phrase_that_scopes_a_rule_is_kept(sf2e, sentence):
    with pytest.raises(conv.RuleLost):
        sf2e.scrub("A first sentence.\n" + sentence)


# --- formulas said in words ----------------------------------------------------------


def test_a_proficiency_ternary_gives_its_base_amount():
    out = conv.text("<p>takes @Damage[ternary(gte(@actor.system.skills.intimidation.rank,4),3,"
                    "ternary(gte(@actor.system.skills.intimidation.rank,3),2,1))d4[mental]] damage</p>")
    assert out == "takes 1d4 mental damage"


def test_a_damage_amount_with_no_type_is_said_in_words():
    assert conv.text("<p>takes @Damage[5*@item.level] damage</p>", "spell") == \
        "takes 5 x the spell's rank damage"


def test_a_damage_type_the_actor_chooses_is_left_to_its_rule():
    out = conv.text("<p>dealing @Damage[(@actor.level)d6[@actor.flags.system.barbarian.instinct"
                    ".dragon.damageType]|options:area-damage] damage</p>")
    assert out == "dealing (your level)d6 damage"


def test_an_inline_roll_names_the_ability_modifier():
    assert conv.text("<p>([[/r 10+(5*@actor.abilities.str.mod)]] feet)</p>") == \
        "(10 + (5 x your Strength modifier) feet)"


def test_a_plain_inline_roll_is_left_as_written():
    assert conv.text("<p>Roll [[/r 1d4+1]] on the table</p>") == "Roll 1d4+1 on the table"


# --- class traditions -----------------------------------------------------------------


def spellcasting_line(name: str) -> str:
    cfg = {**conv.SYSTEMS["pf2e"], "reserved": conv.Reserved(conv.SYSTEMS["pf2e"]["terms"])}
    text = conv.class_rules(name, {"spellcasting": 1, "hp": 6}, cfg)
    return next(line for line in text.split("\n\n") if line.startswith("Spellcasting"))


def test_a_witch_still_reads_your_patrons():
    assert spellcasting_line("Witch") == (
        "Spellcasting: Trained in your patron's spell attack modifier and spell DC.")


# --- language-file text ---------------------------------------------------------------


@pytest.fixture
def lang(monkeypatch):
    monkeypatch.setattr(conv, "LANG", [
        {"PF2E": {"Rule": {"PartOne": "You learn <strong>two</strong> spells.",
                           "Nested": "See @Localize[PF2E.Rule.PartOne]"}}},
        {"PF2E": {"Rule": {"PartOne": "the later file loses"}}},
    ])


def test_a_localize_key_reads_as_its_language_file_text(lang):
    assert conv.text("<p>@Localize[PF2E.Rule.PartOne]</p>") == "You learn two spells."


def test_a_localize_key_inside_language_text_is_read_too(lang):
    assert conv.text("<p>@Localize[PF2E.Rule.Nested]</p>") == "See You learn two spells."


def test_a_localize_label_wins_over_the_language_file(lang):
    assert conv.text("<p>@Localize[PF2E.Rule.PartOne]{Own words}</p>") == "Own words"


def test_a_localize_key_no_file_holds_reads_as_its_words(lang):
    assert conv.text("<p>@Localize[PF2E.Rule.SpellSwapping]</p>") == "Spell Swapping"


def test_a_bold_name_before_language_text_stands_as_its_own_paragraph(lang):
    # Spell Repertoire: "<strong>Bard</strong> @Localize[...]" read "Bard You learn ...".
    assert conv.text("<p><strong>Bard</strong> @Localize[PF2E.Rule.PartOne]</p>") == \
        "Bard\n\nYou learn two spells."


def test_without_language_files_a_key_reads_as_its_words(monkeypatch):
    monkeypatch.setattr(conv, "LANG", [])
    assert conv.text("<p>@Localize[PF2E.Rule.PartOne]</p>") == "Part One"


# --- a run's required inputs ----------------------------------------------------------


def write_pf2e_source(source: Path) -> None:
    """What a `pf2e` run needs besides its books: the directories it must find,
    and the language files it reads `@Localize` text from."""
    for name in conv.SYSTEMS["pf2e"]["required_directories"]:
        (source / "packs" / "pf2e" / name).mkdir(parents=True, exist_ok=True)
    lang = source / "static" / "lang"
    lang.mkdir(parents=True, exist_ok=True)
    (lang / "en.json").write_text(json.dumps({}))
    (lang / "re-en.json").write_text(json.dumps({}))


def test_missing_language_files_fail_naming_the_directory(tmp_path, monkeypatch, capsys):
    for name in conv.SYSTEMS["pf2e"]["required_directories"]:
        (tmp_path / "packs" / "pf2e" / name).mkdir(parents=True, exist_ok=True)
    out = tmp_path / "repo"
    monkeypatch.setattr(conv, "ROOT", out)
    with pytest.raises(SystemExit) as stop:
        conv.run([str(tmp_path)])
    assert stop.value.code != 0
    assert "static/lang" in capsys.readouterr().err
    assert not (out / "content-packs").exists()


@pytest.mark.parametrize("system", ["pf2e", "sf2e"])
def test_a_missing_equipment_directory_fails_naming_it(tmp_path, monkeypatch, capsys, system):
    (tmp_path / "packs" / system).mkdir(parents=True)
    out = tmp_path / "repo"
    monkeypatch.setattr(conv, "ROOT", out)
    with pytest.raises(SystemExit) as stop:
        conv.run([str(tmp_path), "--system", system])
    assert stop.value.code != 0
    assert f"packs/{system}/equipment" in capsys.readouterr().err
    assert not (out / "content-packs").exists()


def test_book_warns_that_its_ids_may_differ(tmp_path, capsys):
    # The book has no items in this empty checkout, so the run stops after warning.
    write_pf2e_source(tmp_path)
    with pytest.raises(SystemExit):
        conv.run([str(tmp_path), "--book", "Pathfinder Player Core"])
    err = capsys.readouterr().err
    assert "warning: --book" in err and "do not commit" in err


# --- equipment ------------------------------------------------------------------------


@pytest.mark.parametrize("price, text", [
    ({"per": 10, "value": {"sp": 1}}, "1 sp per 10"),         # Arrows (10)
    ({"per": 5, "value": {"cp": 1}}, "1 cp per 5"),
    ({"per": 1000, "value": {"gp": 2, "sp": 5}}, "2 gp, 5 sp per 1,000"),
    ({"per": 1, "value": {"gp": 3, "sp": 2}}, "3 gp, 2 sp"),
    ({"value": {"gp": 3}}, "3 gp"),
    ({"per": 10, "value": {}}, ""),
    (None, ""),
])
def test_a_price_set_for_a_bundle_names_the_count(price, text):
    assert conv.price_text(price) == text


@pytest.mark.parametrize("price, text", [
    ({"value": {"sp": 30}}, "30 credits"),                     # Laser Pistol
    ({"value": {"sp": 64500}}, "64,500 credits"),
    ({"value": {"sp": 1}}, "1 credit"),
    ({"value": {"gp": 3}}, "30 credits"),                      # Foundry's sheet: 1 gp is 10 credits
    ({"per": 10, "value": {"sp": 2}}, "2 credits per 10"),
    ({"value": {}}, ""),
])
def test_a_starfinder_price_is_in_credits(price, text):
    assert conv.price_text(price, "sf2e") == text


@pytest.mark.parametrize("value, text", [(0, "—"), (0.1, "L"), (1, "1"), (2.0, "2"), (None, "")])
def test_bulk_reads_as_the_book_prints_it(value, text):
    assert conv.bulk_text(value) == text


def test_an_abbreviated_usage_id_is_spelled_out():
    assert conv.usage_text("etched-onto-lm-nonmetal-armor") == \
        "Etched onto light or medium nonmetal armor"
    assert conv.usage_text("etched-onto-med-heavy-armor") == "Etched onto medium or heavy armor"
    # Foundry's ids are backwards: the Holy rune has `wo-holy-rune` and needs a
    # weapon that is not unholy.
    assert conv.usage_text("etched-onto-weapon-wo-holy-rune") == \
        "Etched onto a weapon without an unholy rune"
    assert conv.usage_text("etched-onto-weapon-wo-unholy-rune") == \
        "Etched onto a weapon without a holy rune"
    assert conv.usage_text("held-in-one-plus-hands") == "Held in one or more hands"


@pytest.mark.parametrize("usage, text", [
    ("held-in-one-hand", "Held in one hand"),
    ("installed-on-a-weapon-without-a-silencer", "Installed on a weapon without a silencer"),
    ("worngloves", "Worn gloves"),
    ("installed-in-two-handed-weapon", "Installed in a two-handed weapon"),
    ("installed-in-one-handed-weapon-grip", "Installed in a one-handed weapon grip"),
    ("installed-in-ranged-weapon-without-a-loudener", "Installed in a ranged weapon without a loudener"),
    ("other", ""),
])
def test_usage_capitalizes_only_its_first_word(usage, text):
    assert conv.usage_text(usage) == text


def foundry_gear(name: str, book: str) -> dict:
    return {"name": name, "type": "equipment", "system": {
        "publication": {"title": book, "license": "ORC"},
        "description": {"value": "<p>You hold it.</p>"}, "level": {"value": 0},
        "price": {"value": {"gp": 1}}, "bulk": {"value": 1},
        "traits": {"value": [], "rarity": "common"}, "usage": {"value": "held-in-one-hand"}}}


def test_player_core_gear_is_built_but_not_written(tmp_path, monkeypatch):
    feats = tmp_path / "packs" / "pf2e" / "feats"
    feats.mkdir(parents=True)
    feat = foundry_feat("Steady Hands", "<p>You gain a +1 status bonus to Will saves.</p>")
    feat["system"]["publication"]["title"] = "Pathfinder Player Core"
    (feats / "steady-hands.json").write_text(json.dumps(feat))
    gear = tmp_path / "packs" / "pf2e" / "equipment"
    gear.mkdir(parents=True)
    (gear / "rope.json").write_text(json.dumps(foundry_gear("Rope", "Pathfinder Player Core")))
    write_pf2e_source(tmp_path)
    out = tmp_path / "repo"
    monkeypatch.setattr(conv, "ROOT", out)
    conv.run([str(tmp_path)])
    pack = out / "content-packs" / "pf2e-player-core"
    assert (pack / "feat.json").exists()
    assert not (pack / "item.json").exists()


@pytest.mark.parametrize("pack", ("sf2e-player-core", "sf2e-tech-core"))
def test_starfinder_gear_carries_its_price_bulk_and_usage(pack):
    rows = [entry for kind, entry in pack_entries(pack) if kind == "item"]
    assert rows
    for entry in rows:
        assert set(entry) >= {"_id", "name", "level", "price", "bulk", "traits", "rarity",
                              "usage", "category", "description"}, entry["name"]
        assert entry["description"].strip(), entry["name"]


# --- a weapon's, armor's or shield's stats --------------------------------------------


def test_a_weapons_stats_read_as_the_book_prints_them():
    pistol = {"name": "Laser Pistol", "type": "weapon", "system": {
        "category": "simple", "group": "laser", "grade": "commercial", "range": 40,
        "damage": {"dice": 1, "die": "d6", "damageType": "fire"}, "reload": {"value": "1"},
        "usage": {"value": "held-in-one-hand"}, "ammo": {"capacity": 1}, "expend": 2}}
    assert conv.item_stats(pistol, grade=True) == {
        "weapon_category": "Simple", "weapon_group": "Laser", "damage": "1d6 fire",
        "damage_type": "Fire", "hands": "1", "range": 40, "reload": "1", "capacity": 1,
        "expend": 2, "grade": "Commercial"}
    pistol["system"]["reload"]["value"] = "-"
    assert conv.item_stats(pistol, grade=True)["reload"] == "—"


@pytest.mark.parametrize("strength, stat", [(3, {"strength_req": 3}), (0, {}), (None, {})])
def test_armor_that_needs_no_strength_says_nothing_of_it(strength, stat):
    armor = {"name": "Vest", "type": "armor", "system": {
        "acBonus": 1, "dexCap": 4, "checkPenalty": 0, "speedPenalty": 0, "strength": strength,
        "category": "light", "group": "cloth"}}
    assert conv.item_stats(armor, grade=True) == {
        "ac_bonus": 1, "dex_cap": 4, "check_penalty": 0, "speed_penalty": 0,
        "armor_category": "Light", "armor_group": "Cloth", **stat}


# --- the source is public foundryvtt/pf2e ---------------------------------------------

PUBLIC = "https://github.com/foundryvtt/pf2e.git"
FEAT = "packs/pf2e/feats/toughness.json"


def git_repo(path: Path, origin: str = PUBLIC, fetched: bool = True) -> Path:
    """A one-commit checkout; `fetched` puts its commit on a branch of origin."""
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)
    for name in (FEAT, "static/lang/en.json"):
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text("{}")
    (path / ".gitignore").write_text("ignored.json\n")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "x")
    git("remote", "add", "origin", origin)
    if fetched:
        git("update-ref", "refs/remotes/origin/v14-dev", "HEAD")
    return path


def refusal(source: Path, capsys) -> str:
    with pytest.raises(SystemExit):
        check_source(str(source))
    return capsys.readouterr().err


def test_a_clean_public_checkout_is_accepted(tmp_path):
    repo = git_repo(tmp_path / "pf2e")
    (repo / "notes.txt").write_text("not read by the converter")
    assert re.fullmatch(r"[0-9a-f]{40}", check_source(str(repo)))


def test_a_source_that_is_not_a_git_checkout_stops_the_run(tmp_path, capsys):
    assert "not a git checkout" in refusal(tmp_path, capsys)


def test_a_fork_of_foundry_stops_the_run(tmp_path, capsys):
    repo = git_repo(tmp_path / "pf2e", "ssh://git@git.example.com:2222/me/foundry-pf2e.git")
    assert "not https://github.com/foundryvtt/pf2e" in refusal(repo, capsys)


def test_a_commit_only_in_the_local_checkout_stops_the_run(tmp_path, capsys):
    repo = git_repo(tmp_path / "pf2e", fetched=False)
    assert "is not on any branch of foundryvtt/pf2e" in refusal(repo, capsys)


@pytest.mark.parametrize("name", [FEAT, "static/lang/en.json", "packs/pf2e/feats/new.json",
                                  "packs/pf2e/feats/ignored.json"])
def test_a_file_that_differs_from_the_commit_stops_the_run(tmp_path, capsys, name):
    repo = git_repo(tmp_path / "pf2e")
    (repo / name).write_text('{"name": "Edited"}')
    error = refusal(repo, capsys)
    assert "1 file(s) differ" in error and name in error


def test_a_deleted_file_stops_the_run(tmp_path, capsys):
    repo = git_repo(tmp_path / "pf2e")
    (repo / FEAT).unlink()
    assert FEAT in refusal(repo, capsys)


def test_a_machine_without_git_gets_an_error_not_a_traceback(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert "git: not found" in refusal(tmp_path, capsys)


def test_a_run_checks_its_source_before_writing(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(conv, "check_source", check_source)
    out = tmp_path / "repo"
    monkeypatch.setattr(conv, "ROOT", out)
    with pytest.raises(SystemExit):
        conv.run([str(git_repo(tmp_path / "pf2e", fetched=False))])
    assert "is not on any branch" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize("url, public", [
    (PUBLIC, True),
    ("https://github.com/foundryvtt/pf2e", True),
    ("https://github.com/FoundryVTT/pf2e.git", True),
    ("git@github.com:foundryvtt/pf2e.git", True),
    ("ssh://git@github.com/foundryvtt/pf2e.git", True),
    ("https://notgithub.com/foundryvtt/pf2e", False),
    ("https://example.com/github.com/foundryvtt/pf2e", False),
    ("https://github.com/foundryvtt/pf2e-extra", False),
    ("https://github.com/me/pf2e.git", False),
])
def test_only_the_public_repository_is_recognised(url, public):
    assert bool(conv.PUBLIC_REPO.search(url)) is public
