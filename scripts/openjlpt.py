"""Compile source-linked OpenJLPT word levels for installed dictionary forms."""

import csv
import hashlib
import re

COMMIT = "0d1d3410bec90bd4098a7c72de820543cb4f707c"
EDITION = f"OpenJLPT {COMMIT[:12]}"
BASE = f"https://raw.githubusercontent.com/evanclan/OpenJLPT/{COMMIT}"
LEVELS = ("n1", "n2", "n3", "n4", "n5")
URLS = {
    **{f"openjlpt/vocab-{level}.csv": f"{BASE}/data/csv/vocab-{level}.csv" for level in LEVELS},
    "openjlpt/LICENSE": f"{BASE}/LICENSE",
}
HASHES = {
    "openjlpt/vocab-n1.csv": "6eff6ba068a3951c29f9296a50016dee6c39060d43a13ad33a1e136f2928d35b",
    "openjlpt/vocab-n2.csv": "898840fe7f7c5c9e8975a0738380a1b86d762d038403b724dc2ece09d737fd30",
    "openjlpt/vocab-n3.csv": "46ba72fbc08c193f207648e4eea9a7879afb3b2638d74c4f5edd773c867892ba",
    "openjlpt/vocab-n4.csv": "2e8fe87d271afec8626a4083b268dd9289b5a4be0f5e243a630710ef84d27916",
    "openjlpt/vocab-n5.csv": "ea82df093658fa35f24fd53073ce9a0a07765f50314bce04debf45b278ebfcd3",
    "openjlpt/LICENSE": "28a9529c7d0bb4dc51f4bf5c116a3d16ef247a052f7591466768ddf563fd1cf5",
}


def verify_inputs(root):
    for relative, checksum in HASHES.items():
        with (root / relative).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
                raise ValueError(f"SHA-256 mismatch for {relative}")


def terms(root):
    for level in LEVELS:
        with (root / f"openjlpt/vocab-{level}.csv").open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                entry, identity = row["jmdict_id"], row["id"]
                if row["level"].lower() != level or re.fullmatch(r"[a-f0-9]{10}", identity) is None:
                    raise ValueError(f"invalid OpenJLPT row {identity} in {level}")
                if not entry:
                    continue
                if re.fullmatch(r"[0-9]{1,12}", entry) is None:
                    raise ValueError(f"invalid JMdict reference for OpenJLPT row {identity}")
                for form in dict.fromkeys([row["word"], *row["other_forms"].split("; ")]):
                    if form and row["reading"]:
                        yield (entry, form, row["reading"], level, identity)


def write_terms(db, root):
    db.executemany("""
        INSERT INTO jlpt_exam_terms
        SELECT ?1, ?2, ?3, ?4, ?5
        WHERE EXISTS (
            SELECT 1 FROM senses AS sense
            LEFT JOIN japanese_sense_readings AS variant USING (source, entry, headword)
            WHERE sense.target = 'ja' AND sense.reference = 'en' AND sense.search = ?2
              AND sense.source = 'jmdict' AND sense.headword = ?2
              AND substr(sense.entry, 1, instr(sense.entry, ':') - 1) = ?1
              AND (sense.reading = ?3 OR ?3 IN (SELECT value FROM json_each(variant.alternates)))
        )
        ON CONFLICT (entry, headword, reading, level)
        DO UPDATE SET source_entry = min(source_entry, excluded.source_entry)
        """, terms(root))
