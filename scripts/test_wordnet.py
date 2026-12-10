import hashlib
import io
from pathlib import Path
import sqlite3
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wordnet


class WordNetTest(unittest.TestCase):
    def test_preserve_lexical_slots_and_limit_starter_to_direct_neighbors(self):
        files = {
            "index.sense": (
                "dark%3:00:00:: 00002400 1 0\n"
                "heavy%3:00:00:: 00002400 1 0\n"
                "light%3:00:00:: 00001000 1 0\n"
                "luminosity%1:07:00:: 00001700 1 0\n"
                "luminous%3:00:00:: 00001000 1 0\n"
            ),
            "data.adj": (
                "00001000 00 a 03 light(a) 0 unkeyed 0 luminous(p) 0 002 "
                "! 00002400 a 0102 + 00001700 n 0301 | giving off light\n"
                "00002400 00 a 02 heavy 0 dark 0 000 | lacking light\n"
            ),
            "data.noun": "00001700 07 n 01 luminosity 0 000 | a measure of light\n",
            "adj.exc": "lit light\n",
            "noun.exc": "lit light\n",
        }
        with TemporaryDirectory() as temp:
            path = Path(temp) / wordnet.ARCHIVE
            with tarfile.open(path, "w:gz") as archive:
                for part in wordnet.DATA_PARTS:
                    files.setdefault(f"data.{part}", "")
                    files.setdefault(f"{part}.exc", "")
                for name, text in files.items():
                    content = text.encode("ascii")
                    header = tarfile.TarInfo(f"dict/{name}")
                    header.size = len(content)
                    archive.addfile(header, io.BytesIO(content))
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            with patch.object(wordnet, "SHA256", checksum):
                for wanted in ({"lit"}, None):
                    with sqlite3.connect(":memory:") as db:
                        db.execute("PRAGMA foreign_keys = ON")
                        db.execute("CREATE TABLE senses (target, reference, search, headword, reading, gloss, source, entry, rank)")
                        tags = {}
                        wordnet.write(db, path, wanted, lambda _, entry, values: tags.setdefault(entry, values))
                        self.assertEqual(db.execute("SELECT * FROM wordnet_aliases").fetchall(), [
                            ("lit", "light", "adjective"),
                        ])
                        expected = {"dark", "light", "luminous"}
                        if wanted is None:
                            expected.update(("heavy", "luminosity"))
                        self.assertEqual({row[0] for row in db.execute("SELECT headword FROM senses")}, expected)
                        self.assertEqual(tags["light%3:00:00::"], [
                            {"axis": "partOfSpeech", "value": "adjective", "sourceTag": "a"},
                        ])
                        self.assertEqual(db.execute(
                            "SELECT kind, target_entry, locator FROM wordnet_links WHERE entry = ? ORDER BY kind",
                            ("light%3:00:00::",),
                        ).fetchall(), [
                            ("antonym", "dark%3:00:00::", "data.adj 00001000 pointer 1"),
                            ("synonym", "luminous%3:00:00::", "data.adj 00001000 word 3"),
                        ])
                        self.assertEqual(db.execute(
                            "SELECT target_entry FROM wordnet_links WHERE entry = ? AND kind = 'derivation'",
                            ("luminous%3:00:00::",),
                        ).fetchall(), [] if wanted else [("luminosity%1:07:00::",)])
