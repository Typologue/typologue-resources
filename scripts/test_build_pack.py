import unittest
from pathlib import Path

import build_pack


class PerLanguagePackStructureTest(unittest.TestCase):
    def test_pack_ids_are_separated_by_language_and_kind(self):
        self.assertEqual(build_pack.pack_id_for("ja", "language"), "typologue-lang-ja")
        self.assertEqual(build_pack.pack_id_for("ja", "corpus"), "typologue-corpus-ja")
        self.assertEqual(build_pack.pack_id_for("en", "language"), "typologue-lang-en")
        self.assertEqual(build_pack.pack_id_for("en", "corpus"), "typologue-corpus-en")
        self.assertEqual(build_pack.pack_id_for("ko", "language"), "typologue-lang-ko")
        self.assertEqual(build_pack.pack_id_for("ko", "corpus"), "typologue-corpus-ko")

    def test_no_starter_curriculum_remains(self):
        self.assertFalse((build_pack.DEFS / "shared/curriculum/starter.json").exists())
        for lang in build_pack.SUPPORTED_LANGUAGES:
            curriculum = build_pack.load_language_curriculum(lang)
            self.assertTrue(curriculum["tracks"])
            self.assertTrue(curriculum["lessons"])
            for track in curriculum["tracks"]:
                self.assertEqual(track["target"], lang)
            for lesson in curriculum["lessons"]:
                self.assertEqual(lesson["target"], lang)

    def test_collect_sources_resolves_discover_group_transitively(self):
        sources = build_pack.read_json(build_pack.DEFS / "shared/curriculum/sources.json")
        subset = build_pack.collect_sources(sources, ["voa-lesson-2"])
        self.assertIn("voa-lesson-2", subset)
        self.assertIn("voa-lesson-1", subset)
        self.assertNotIn("jmdict", subset)


if __name__ == "__main__":
    unittest.main()
