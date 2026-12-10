"""Index exact kanji characters from a pinned KANJIDIC2 export."""

import hashlib
import json
import tarfile

ARCHIVE = "kanjidic2.tgz"
RELEASE = "3.6.2%2B20261201004531"
URL = f"https://github.com/scriptin/jmdict-simplified/releases/download/{RELEASE}/kanjidic2-all-{RELEASE}.json.tgz"
SHA256 = "dd6f3b8094d48b3e05823923149ee184233b4824d15e8bc3217ee89038683c91"
SOURCE = "kanjidic2"
EDITION = "2026-334"


def read_dictionary(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise ValueError(f"SHA-256 mismatch for {path.name}")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as archive:
            with archive.extractfile("kanjidic2-all-3.6.2.json") as member:
                dictionary = json.load(member)
    if dictionary["databaseVersion"] != EDITION:
        raise ValueError(f"unexpected KANJIDIC2 edition {dictionary['databaseVersion']}")
    return dictionary


def rows(dictionary):
    for character in dictionary["characters"]:
        reading_meaning = character["readingMeaning"]
        groups = reading_meaning["groups"] if reading_meaning is not None else ()
        # KANJIDIC2 lists the accepted count first, followed by miscounts.
        data = {
            "strokeCount": character["misc"]["strokeCounts"][0],
            "onReadings": [reading["value"] for group in groups for reading in group["readings"]
                           if reading["type"] == "ja_on"],
            "kunReadings": [reading["value"] for group in groups for reading in group["readings"]
                            if reading["type"] == "ja_kun"],
            "nameReadings": reading_meaning["nanori"] if reading_meaning is not None else [],
            "meanings": [meaning["value"] for group in groups for meaning in group["meanings"]
                         if meaning["lang"] == "en"],
        }
        yield character["literal"], json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def write_characters(db, root):
    db.executemany("INSERT INTO kanjidic_characters VALUES (?, ?)", rows(read_dictionary(root / ARCHIVE)))
