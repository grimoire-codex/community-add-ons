"""Tests that run the hephaistos-2e importer through Grimoire's own engine.

Grimoire's `test_bundled_importers.py`, which the grimoire-contract job
already runs, loads every importer and checks its fields exist on the sheet.
It cannot check the decision this importer rests on: that `detect` accepts a
Starfinder export because of its Computers and Piloting skills and rejects a
Pathfinder one without them, or that the mapping lands the values the export
carries. This runs Grimoire's `detects` and `map_document` over a hand-built
fixture, kept in this repository's own shape of a Hephaistos 2E export, for
exactly that.

The decision has two halves: hephaistos-2e claims the Starfinder files, and
pathbuilder-2e - which reads the same Pathbuilder-format JSON - must not. The
tests at the end of this module run both manifests' ``detect`` over a
Pathfinder export and the Starfinder exports, so exactly one importer claims
each file.

Grimoire is not a dependency of this repository, so the module skips with a
reason when its backend cannot be imported. The `grimoire-contract` CI job
sets `GRIMOIRE_PATH` to its Grimoire checkout and `REQUIRE_GRIMOIRE=true`, so
there a missing engine fails the run instead of skipping it.
"""
import copy
import json
import os
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "hephaistos-2e" / "character.json"
MANIFEST = REPO / "importers" / "hephaistos-2e" / "hephaistos-2e.yml"
SHEET = REPO / "character-sheets" / "starfinder-2e" / "starfinder-2e.json"

grimoire_path = os.environ.get("GRIMOIRE_PATH")
if grimoire_path:
    sys.path.insert(0, grimoire_path)
try:
    from backend.addons import importer
    from backend.addons.manifest import AddonManifest
except ImportError:
    if os.environ.get("REQUIRE_GRIMOIRE", "").lower() == "true":
        raise
    pytest.skip(
        "needs Grimoire's importer engine: set GRIMOIRE_PATH to a Grimoire"
        " checkout and have its requirements installed (the grimoire-contract"
        " job does both)",
        allow_module_level=True,
    )

manifest = AddonManifest.model_validate(yaml.safe_load(MANIFEST.read_text(encoding="utf-8")))
spec = importer.spec_of(manifest)
fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
sheet_fields = json.loads(SHEET.read_text(encoding="utf-8"))["fields"]

# proficiencies keys the fixture sets that are saves or weapon groups, after
# the mapping's titlecase; only real skill options may reach the sheet.
NOT_SKILLS = {"Perception", "Fortitude", "Reflex", "Will", "Classdc",
              "Martial", "Heavy", "Unarmored"}

# Fields the starfinder-2e sheet computes itself, or grants from the class
# pick, so the importer must not set them.
LEFT_TO_SHEET = ["hp_max", "ac_prof", "ac_item_bonus", "ac_dex_cap", "speed",
                 "weapon_proficiencies", "armor_proficiencies", "features",
                 "credits", "copper", "silver", "gold", "platinum"]


def build():
    """A fresh copy of the fixture; variants are edited in memory only."""
    return copy.deepcopy(fixture)


def mapping(doc):
    return importer.map_document(manifest, doc)["fields"]


def landed(fields, name):
    """What a skills_* field keeps: the mapping reads every proficiencies
    key of the rank, and Grimoire keeps only the sheet's own options."""
    options = set(sheet_fields[name]["options"])
    return [value for value in fields.get(name, []) if value in options]


def test_detect_accepts_the_fixture():
    assert importer.detects(spec, build())


def test_detect_accepts_a_character_untrained_in_both_starfinder_skills():
    doc = build()
    doc["build"]["proficiencies"]["computers"] = 0
    doc["build"]["proficiencies"]["piloting"] = 0
    assert importer.detects(spec, doc)


def test_detect_rejects_a_pathfinder_export():
    doc = build()
    del doc["build"]["proficiencies"]["computers"]
    del doc["build"]["proficiencies"]["piloting"]
    assert not importer.detects(spec, doc)


def test_identity_and_abilities_land_as_the_fixture_built_them():
    fields = mapping(build())
    assert fields["hero_name"] == ["Meridia Voss"]
    # Scores become modifiers; 8 gives the negative one.
    assert [str(v) for v in fields["dexterity"]] == ["4"]
    assert [str(v) for v in fields["strength"]] == ["-1"]
    assert fields["key_ability"] == ["dexterity"]
    assert not any(str(v) for v in fields.get("deity", []))


def test_the_rest_of_the_mapping_lands_as_the_fixture_built_it():
    """Every other field the importer fills, so a key Hephaistos renames in a
    later export fails here rather than quietly importing nothing."""
    fields = mapping(build())
    expected = {
        "level": "6",
        "xp": "1800",
        "klass": "Operative",
        "ancestry": "Lashunta",
        "heritage": "Guarded Lashunta",
        "background": "Outlaw Investigator",
        "size": "Medium",
        "perception_prof": "4",
        "fortitude_prof": "2",
        "reflex_prof": "4",
        "will_prof": "2",
        "class_dc_prof": "4",
        "lore_1_name": "Black Market",
        "lore_1_prof": "2",
        "lore_2_name": "Xenobestiary",
        "lore_2_prof": "6",
        "languages": "Common, Akitonian, Ilvomi",
    }
    for name, value in expected.items():
        assert [str(v) for v in fields.get(name, [])] == [value], name
    assert "Athletics" in landed(fields, "skills_master")
    assert "Survival" in landed(fields, "skills_legendary")
    equipment = [(row["name"], str(row["qty"])) for row in fields["equipment"]]
    assert equipment == [("Rigid Skin", "1"), ("Medkit", "2")]


def test_skills_land_in_their_rank_lists_without_the_non_skills():
    fields = mapping(build())
    assert "Piloting" in landed(fields, "skills_expert")
    assert "Computers" in landed(fields, "skills_trained")
    # The mapping alone does keep the saves and weapon groups, so the next
    # check is the sheet's options doing the filtering, not a missing value.
    assert "Martial" in fields.get("skills_expert", [])
    for name in ("skills_trained", "skills_expert", "skills_master", "skills_legendary"):
        assert not NOT_SKILLS & set(landed(fields, name))


def test_the_heritage_feat_is_left_out_and_awarded_feats_kept():
    feats = mapping(build()).get("feats", [])
    assert "Keen Eyes" not in feats
    assert "Debt of the Patron" in feats


def test_a_weapon_becomes_a_strike_without_its_grade():
    strikes = mapping(build())["strikes"]
    assert len(strikes) == 1
    row = strikes[0]
    assert row["name"] == "Arc Welder"
    assert str(row["bonus"]) == "+11"
    assert row["damage"] == "2d6 S"
    assert "grade" not in row


def test_the_values_left_to_the_sheet_are_not_set():
    fields = mapping(build())
    for name in LEFT_TO_SHEET:
        assert not fields.get(name), name


def test_every_mapped_field_exists_on_the_sheet():
    assert set(mapping(build())) <= set(sheet_fields)


# A real export from Pathbuilder 2e's Starfinder mode (Export JSON). It is the
# same format Hephaistos writes, so the same importer must read it.
PATHBUILDER_FIXTURE = (REPO / "scripts" / "tests" / "fixtures"
                       / "pathbuilder-2e-starfinder" / "character.json")
pathbuilder = json.loads(PATHBUILDER_FIXTURE.read_text(encoding="utf-8"))


def test_a_pathbuilder_starfinder_export_is_detected():
    # Computers is 0 here, which Grimoire reads as absent; Piloting is 2.
    assert pathbuilder["build"]["proficiencies"]["computers"] == 0
    assert importer.detects(spec, copy.deepcopy(pathbuilder))


def test_a_pathbuilder_starfinder_export_lands_on_the_sheet():
    fields = mapping(copy.deepcopy(pathbuilder))
    expected = {
        "hero_name": "Lars Dulan",
        "level": "5",
        "klass": "Soldier",
        "ancestry": "Human",
        "heritage": "Skilled Human",
        "background": "Bounty Hunter",
        "constitution": "3",
        "key_ability": "constitution",
        "class_dc_prof": "2",
        "lore_1_name": "Underworld",
        "lore_1_prof": "2",
    }
    for name, value in expected.items():
        assert [str(v) for v in fields.get(name, [])] == [value], name
    assert "Piloting" in landed(fields, "skills_trained")
    assert "Survival" in landed(fields, "skills_expert")
    assert "Skilled Human" not in fields["feats"]
    assert "Untrained Improvisation" in fields["feats"]
    assert [row["name"] for row in fields["strikes"]] == [
        "Commercial Laser Rifle", "Commercial Talon"]
    assert set(fields) <= set(sheet_fields)


# --- one importer claims each file -------------------------------------------

# Both importers read the same Pathbuilder-format JSON: hephaistos-2e claims
# the Starfinder files in it, pathbuilder-2e the Pathfinder ones. Each case
# below must leave exactly one importer detecting the file, including a
# Starfinder export with both skills at rank 0, which Grimoire reads as
# absent.
PATHBUILDER_MANIFEST = REPO / "importers" / "pathbuilder-2e" / "pathbuilder-2e.yml"
PATHFINDER_FIXTURE = (REPO / "scripts" / "tests" / "fixtures"
                      / "pathbuilder-2e-pathfinder" / "character.json")
pathbuilder_manifest = AddonManifest.model_validate(
    yaml.safe_load(PATHBUILDER_MANIFEST.read_text(encoding="utf-8")))
pathbuilder_spec = importer.spec_of(pathbuilder_manifest)
pathfinder = json.loads(PATHFINDER_FIXTURE.read_text(encoding="utf-8"))


def test_both_manifests_validate_against_the_addon_schema():
    import jsonschema

    schema = json.loads((REPO / "schema" / "addon.schema.json")
                        .read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    for manifest_path in (MANIFEST, PATHBUILDER_MANIFEST):
        data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
        assert not errors, (manifest_path.name, [e.message for e in errors])


def test_a_pathfinder_export_is_detected_by_pathbuilder_only():
    assert importer.detects(pathbuilder_spec, copy.deepcopy(pathfinder))
    assert not importer.detects(spec, copy.deepcopy(pathfinder))


def test_a_hephaistos_starfinder_export_is_detected_by_hephaistos_only():
    assert importer.detects(spec, build())
    assert not importer.detects(pathbuilder_spec, build())


def test_a_pathbuilder_starfinder_export_is_detected_by_hephaistos_only():
    assert importer.detects(spec, copy.deepcopy(pathbuilder))
    assert not importer.detects(pathbuilder_spec, copy.deepcopy(pathbuilder))


def test_starfinder_skills_at_rank_zero_leave_the_file_to_hephaistos():
    doc = build()
    doc["build"]["proficiencies"]["computers"] = 0
    doc["build"]["proficiencies"]["piloting"] = 0
    assert importer.detects(spec, doc)
    assert not importer.detects(pathbuilder_spec, doc)
