"""Compile CMUdict pronunciations for exact English dictionary spellings."""

import hashlib
import re

COMMIT = "74790861f652b15e4ac49015a90074ad62a27690"
EDITION = f"CMUdict {COMMIT[:12]}"
BASE = f"https://raw.githubusercontent.com/cmusphinx/cmudict/{COMMIT}"
HASHES = {
    "cmudict/cmudict.dict": "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22",
    "cmudict/cmudict.symbols": "408ccaae803641c6d7b626b6299949320c2dbca96b2220fd3fb17887b023b027",
    "cmudict/LICENSE": "bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a",
}
URLS = {path: f"{BASE}/{path.split('/')[-1]}" for path in HASHES}
VARIANT = re.compile(r"\([0-9]+\)$")


def verify_inputs(root):
    for relative, checksum in HASHES.items():
        with (root / relative).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
                raise ValueError(f"SHA-256 mismatch for {relative}")


def pronunciations(root):
    inventory = set((root / "cmudict/cmudict.symbols").read_text(encoding="ascii").split())
    with (root / "cmudict/cmudict.dict").open(encoding="utf-8") as stream:
        for line, record in enumerate(stream, 1):
            fields = record.partition("#")[0].split()
            if not fields:
                continue
            entry, *phones = fields
            if not phones or not inventory.issuperset(phones):
                raise ValueError(f"invalid CMUdict pronunciation on line {line}")
            yield (VARIANT.sub("", entry), line, entry, " ".join(phones))


def write_pronunciations(db, root):
    db.executemany("""
        INSERT INTO cmudict_pronunciations
        SELECT ?1, ?2, ?3, ?4
        WHERE EXISTS (
            SELECT 1 FROM senses
            WHERE target = 'en' AND reference = 'zh-CN' AND search = ?1 AND source = 'ecdict'
        )
        """, pronunciations(root))
