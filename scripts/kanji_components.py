#!/usr/bin/env python3
"""Extract complete first-level visual decompositions from the pinned KanjiVG XML."""

import argparse
import gzip
import hashlib
import json
import unicodedata
from pathlib import Path
from xml.etree import ElementTree


SOURCE = "KanjiVG r20250816"
SHA256 = "b36579789775ea912d5e98356bf243f54fb953fa3b58a16c2d6995f252e2a3e2"
KVG = "{http://kanjivg.tagaini.net}"
OUTPUT = Path(__file__).resolve().parents[1] / "language-packs/definitions/ja/kanji/kanjivg-components.json"


def first_components(group):
    for child in group:
        if child.tag != "g":
            # A stroke outside any named group has no first-level element.
            yield None
        elif element := child.get(KVG + "element"):
            yield (element, child.get(KVG + "part"), child.get(KVG + "number"))
        else:
            yield from first_components(child)


def decomposition(character, group):
    components = []
    split_parts = {}
    for candidate in first_components(group):
        if candidate is None:
            return None
        element, part, number = candidate
        if len(element) != 1 or element == character:
            return None
        if part is not None:
            parts = split_parts.setdefault((element, number), [])
            parts.append(part)
            if len(parts) > 1:
                continue
        components.append(element)
    for parts in split_parts.values():
        if len(parts) < 2 or set(parts) != {str(index) for index in range(1, len(parts) + 1)}:
            return None
    return components if len(components) >= 2 else None


def extract(root):
    for entry in root.findall("kanji"):
        group = entry.find("g")
        character = group.get(KVG + "element", "")
        if len(character) != 1 or not unicodedata.name(character, "").startswith(
            ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
        ):
            continue
        if components := decomposition(character, group):
            yield character, components


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != SHA256:
        parser.error(f"Expected the official {SOURCE} XML archive")
    with gzip.open(args.archive, "rb") as source:
        entries = sorted(extract(ElementTree.parse(source).getroot()))
    rows = [f"    {json.dumps(key, ensure_ascii=False)}: {json.dumps(value, ensure_ascii=False)}"
            for key, value in entries]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        '{\n  "source": ' + json.dumps(SOURCE) + ',\n  "characters": {\n'
        + ",\n".join(rows) + "\n  }\n}\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main()
