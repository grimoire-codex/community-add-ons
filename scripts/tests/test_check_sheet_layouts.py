"""Tests for scripts/check_sheet_layouts.py, and the starfinder-2e layouts it guards.

Grimoire's contract tests (the grimoire-contract job) prove each sheet installs
and computes; these add what that job does not check: layout names resolve, the
phone layout reaches every desktop value, and the Spells tab is hidden for a
non-caster.
"""
import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SHEETS = REPO / "character-sheets"
SF2E = SHEETS / "starfinder-2e"

_spec = importlib.util.spec_from_file_location("check_sheet_layouts", REPO / "scripts" / "check_sheet_layouts.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def _sheet_dirs():
    return sorted(p for p in SHEETS.iterdir() if (p / f"{p.name}.json").is_file())


@pytest.mark.parametrize("folder", _sheet_dirs(), ids=lambda p: p.name)
def test_every_sheet_layout_resolves_and_reaches_the_phone(folder):
    assert checker.check(folder) == []


def _broken_copy(tmp_path, edit):
    copy = tmp_path / "starfinder-2e"
    shutil.copytree(SF2E, copy)
    edit(copy)
    return copy


def _replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not in {path.name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_an_unknown_name_is_reported(tmp_path):
    copy = _broken_copy(tmp_path, lambda c: _replace(
        c / "starfinder-2e.html", 'name="skill_piloting"', 'name="skill_pilotting"'))
    assert any("'skill_pilotting' is not a field" in p for p in checker.check(copy))


def test_a_value_missing_from_the_phone_is_reported(tmp_path):
    copy = _broken_copy(tmp_path, lambda c: _replace(
        c / "starfinder-2e.mobile.html", '<g-value name="key_ability_options" />', ""))
    assert any("'key_ability_options' is on the desktop layout but not the phone" in p
               for p in checker.check(copy))


@pytest.mark.parametrize("layout", ["starfinder-2e.html", "starfinder-2e.mobile.html"])
def test_the_spells_tab_shows_only_for_a_caster(layout):
    html = (SF2E / layout).read_text(encoding="utf-8")
    tabs = re.findall(r'<g-tab title="Spells"[^>]*>', html)
    assert tabs == ['<g-tab title="Spells" visible_if="is_caster">']
    sheet = json.loads((SF2E / "starfinder-2e.json").read_text(encoding="utf-8"))
    assert sheet["fields"]["is_caster"]["default_from"] == "ref(klass, 'spellcaster')"
