#!/usr/bin/env python3
"""Build the Korean starter exchange directory from a verified starter pack."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"


def descriptor(path):
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def build(pack, output):
    starter = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
    if (starter.get("id"), starter.get("schemaVersion"), starter.get("revision")) != ("typologue-starter", 1, 17):
        raise ValueError("Expected compiled Typologue starter revision 17")
    payloads = {entry["path"]: entry for entry in starter["files"]}
    for name in ("dictionary.sqlite3", "lessons.json"):
        if any(payloads[name][key] != value for key, value in descriptor(pack / name).items()):
            raise ValueError(f"The starter manifest does not match {name}")

    lessons = json.loads((pack / "lessons.json").read_text(encoding="utf-8"))
    dialogue = [lesson for lesson in lessons if lesson["id"] == "korean-library-dialogue" and lesson["target"] == "ko"]
    tracks = [track for track in starter["tracks"] if track["target"] == "ko"]
    if len(dialogue) != 1 or not tracks:
        raise ValueError("The starter pack must contain the Korean dialogue and tracks")
    sources = {key: starter["sources"][key] for key in ("krdict", "typologue-ko-dialogue")}
    source = sources["krdict"]
    notice = "\n".join([
        "Korean Basic Dictionary extract",
        source["name"], source["url"], source["license"], source["terms"],
        "Dictionary rows are the Korean subset of the verified Typologue starter edition.",
        "Korean beginner dialogue: original Typologue practice material.",
        "",
    ])
    output.mkdir()
    try:
        (output / "lessons.json").write_bytes(encode(dialogue))
        (output / "notices").mkdir()
        (output / "notices/attribution.txt").write_bytes(notice.encode("utf-8"))
        dictionary = output / "dictionary.jsonl"
        database = (pack / "dictionary.sqlite3").resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(database, uri=True)) as db, dictionary.open("wb") as stream:
            rows = db.execute("""
                SELECT target, reference, search AS form, headword, reading, gloss, source, entry, rank
                FROM senses WHERE target = 'ko' AND source = 'krdict'
                ORDER BY reference, search, rank, entry
            """)
            columns = [column[0] for column in rows.description]
            count = 0
            for row in rows:
                sense = dict(zip(columns, row))
                sense["locator"] = "krdict-entry:" + sense["entry"]
                stream.write(encode(sense))
                count += 1
        if not count:
            raise ValueError("The starter pack has no Korean Basic Dictionary rows")
        files = [("lessons.json", "curriculum"), ("notices/attribution.txt", "notice")]
        manifest = {
            "format": "typologue-language-exchange",
            "exchangeVersion": 1,
            "id": "typologue-korean-starter-exchange",
            "revision": 1,
            "tracks": tracks,
            "sources": sources,
            "files": [{"path": path, "kind": kind, **descriptor(output / path)} for path, kind in files],
            "datasets": [{
                "id": "dictionary-senses",
                "path": "dictionary.jsonl",
                "schemaVersion": 1,
                "entryCount": count,
                **descriptor(dictionary),
            }],
        }
        (output / "manifest.json").write_bytes(encode(manifest))
    except (OSError, ValueError, KeyError, sqlite3.Error):
        shutil.rmtree(output)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("starter", type=Path, help="Compiled Typologue starter directory")
    parser.add_argument("output", type=Path, help="New Korean exchange directory")
    args = parser.parse_args()
    try:
        build(args.starter, args.output)
    except (OSError, ValueError, KeyError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
