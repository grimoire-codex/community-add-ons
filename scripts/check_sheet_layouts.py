#!/usr/bin/env python3
"""Check a character sheet's layouts against its own fields.

Grimoire's import checks that a layout parses and its CSS is scoped, but not
that the names it draws exist, or that a phone layout reaches what the desktop
layout shows. This does both, with the standard library only:

1. Every field, computed value, list or row column a layout names resolves in
   the sheet's JSON.
2. Every name the desktop layout (`<id>.html`) places also appears in the phone
   layout (`<id>.mobile.html`), so no value is reachable on a phone only
   through All values.

Usage: python3 scripts/check_sheet_layouts.py character-sheets/<id> [...]
Exits non-zero on any problem.
"""
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

# Attributes that name a field, a computed value or a list, by tag.
NAME_ATTRS = {
    "g-field": ("name",),
    "g-computed": ("name",),
    "g-value": ("name",),
    "g-label": ("name",),
    "g-option": ("field",),
    "g-tier": ("fields",),  # space-separated
    "g-pips": ("value", "count"),  # count may also be a plain number
    "g-repeat": ("over",),
}


class Names(HTMLParser):
    """Collects (name, list) pairs: list is the enclosing g-repeat, or None."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found = []
        self.repeats = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        inside = self.repeats[-1] if self.repeats else None
        for attr in NAME_ATTRS.get(tag, ()):
            for name in (attrs.get(attr) or "").split():
                if not name.isdigit():
                    self.found.append((name, None if tag == "g-repeat" else inside))
        if tag == "g-repeat":
            self.repeats.append(attrs.get("over"))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag == "g-repeat":
            self.repeats.pop()

    def handle_endtag(self, tag):
        if tag == "g-repeat" and self.repeats:
            self.repeats.pop()


def names_in(path):
    parser = Names()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser.found


def check(folder):
    folder = Path(folder)
    sheet_id = folder.name
    sheet = json.loads((folder / f"{sheet_id}.json").read_text(encoding="utf-8"))
    fields, computed = sheet.get("fields", {}), sheet.get("computed", {})
    problems = []

    layouts = {}
    for kind, name in (("desktop", f"{sheet_id}.html"), ("phone", f"{sheet_id}.mobile.html")):
        if (folder / name).is_file():
            layouts[kind] = names_in(folder / name)

    for kind, found in layouts.items():
        for name, inside in found:
            if inside is None:
                ok = name in fields or name in computed
            else:
                columns = (fields.get(inside) or {}).get("columns") or []
                ok = any(c.get("key") == name for c in columns) or name in fields or name in computed
            if not ok:
                where = f" (in g-repeat over {inside})" if inside else ""
                problems.append(f"{kind}: '{name}' is not a field or computed value{where}")

    if "desktop" in layouts and "phone" in layouts:
        missing = {n for n, _ in layouts["desktop"]} - {n for n, _ in layouts["phone"]}
        for name in sorted(missing):
            problems.append(f"phone: '{name}' is on the desktop layout but not the phone layout")

    return problems


def main(argv):
    if not argv:
        print(__doc__.strip().splitlines()[-2])
        return 2
    failed = False
    for folder in argv:
        problems = check(folder)
        print(f"{folder}: {'OK' if not problems else f'{len(problems)} problem(s)'}")
        for problem in problems:
            print(f"  {problem}")
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
