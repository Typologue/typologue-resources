import sqlite3
import unittest

from build_pack import ecdict_forms, ecdict_tags
from lexical_relations import Relations, jmdict_form_readings, jmdict_reference, jmdict_targets


def word(identity, kanji, kana, senses):
    return {
        "id": identity,
        "kanji": [{"text": spelling} for spelling in kanji],
        "kana": [{"text": reading, "appliesToKanji": written} for reading, written in kana],
        "sense": [{"appliesToKanji": written, "appliesToKana": reading}
                  for written, reading in senses],
    }


class JmdictRelationsTest(unittest.TestCase):
    def test_index_each_spelling_with_its_allowed_readings(self):
        entry = word("10", ["First", "Second"], [
            ("both", ["*"]), ("first", ["First"]), ("second", ["Second"]), ("only-kana", []),
        ], [
            (["*"], ["*"]),
            (["Second"], ["first", "second", "only-kana"]),
        ])
        unrestricted, limited = entry["sense"]
        self.assertEqual(list(jmdict_form_readings(entry, unrestricted)), [
            ("First", ("first", "both"), "kanji", 1),
            ("Second", ("second", "both"), "kanji", 2),
            ("both", ("both",), "kana", 1),
            ("first", ("first",), "kana", 2),
            ("second", ("second",), "kana", 3),
            ("only-kana", ("only-kana",), "kana", 4),
        ])
        self.assertEqual(list(jmdict_form_readings(entry, limited)), [
            ("Second", ("second",), "kanji", 2),
            ("second", ("second",), "kana", 3),
        ])

    def test_source_reference_shapes(self):
        self.assertEqual(jmdict_reference(["Form"]), ("Form", None, None))
        self.assertEqual(jmdict_reference(["Form", 2]), ("Form", None, 2))
        self.assertEqual(jmdict_reference(["Form", "reading"]), ("Form", "reading", None))
        self.assertEqual(jmdict_reference(["Form", "reading", 2]), ("Form", "reading", 2))
        for bad in ("Form", [], [1], ["Form", 0], ["Form", True], [" Form"], ["Form", 1, 2]):
            self.assertIsNone(jmdict_reference(bad))

    def test_resolve_spellings_readings_and_sense_restrictions(self):
        words = [
            word("10", ["Form", "Other"], [("first", ["Form"]), ("second", ["Other"])],
                 [(["Form"], ["first"]), (["Other"], ["second"])]),
            word("11", ["Form"], [("third", ["*"])], [(["*"], ["*"])]),
            word("12", [], [("kana", ["*"])], [(["*"], ["*"])]),
            word("13", ["Multiple"], [("fourth", ["*"])], [(["*"], ["*"]), (["*"], ["*"])]),
        ]
        references = {
            ("Form", None, None), ("Form", "first", None), ("Form", "second", None),
            ("Form", "first", 2), ("Other", None, None), ("kana", None, None),
            ("Multiple", None, None), ("Multiple", None, 2),
        }
        self.assertEqual(jmdict_targets(words, references), {
            ("Form", None, None): None, ("Form", "first", None): "10:1",
            ("Other", None, None): "10:2", ("kana", None, None): "12:1",
            ("Multiple", None, None): None, ("Multiple", None, 2): "13:2",
        })

    def test_emit_only_installed_targets_and_keep_source_locators(self):
        words = [
            word("10", ["ABC"], [("first", ["*"]), ("alternate", ["*"])], [(["*"], ["*"])]),
            word("11", ["ABC"], [("second", ["*"])], [(["*"], ["*"])]),
            word("12", [], [("gone", ["*"])], [(["*"], ["*"])]),
        ]
        relations = Relations()
        relations.jmdict_references("90:1", {
            "related": [["ABC"], ["gone"], ["ABC", "first"], ["ABC", "first", 1], ["ABC", "alternate"]],
            "antonym": [["ABC", "first"]],
        })
        relations.jmdict_references("10:1", {"related": [["ABC", "first"]]})
        relations.jmdict_references("91:1", {"related": [["ABC", "second"]]})
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE senses(source, entry, reference, rank, search, headword)")
            db.executemany("INSERT INTO senses VALUES ('jmdict', ?, 'en', 0, ?, ?)", [
                ("10:1", "abc", "ABC"), ("11:1", "abc", "abc"),
            ])
            relations.resolve_jmdict(db, words)
            relations.write(db)
            self.assertEqual(db.execute(
                "SELECT * FROM lexical_sense_relations ORDER BY kind, ordinal"
            ).fetchall(), [
                ("jmdict", "90:1", "antonym", 1, "10:1", "ABC", "abc", "first"),
                ("jmdict", "90:1", "crossReference", 3, "10:1", "ABC", "abc", "first"),
                ("jmdict", "90:1", "crossReference", 5, "10:1", "ABC", "abc", "alternate"),
            ])


class EcdictRelationsTest(unittest.TestCase):
    def test_read_only_leading_labels_for_each_gloss(self):
        self.assertEqual(ecdict_tags("vt., vi. definition"), [
            {"axis": "partOfSpeech", "value": "verb", "sourceTag": "vt."},
            {"axis": "partOfSpeech", "value": "verb", "sourceTag": "vi."},
        ])
        self.assertEqual(ecdict_tags("abbr. expansion"), [
            {"axis": "lexical", "value": "abbreviation", "sourceTag": "abbr."},
        ])
        for gloss in ("[domain] n. definition", "plain definition", "na. unknown"):
            self.assertEqual(ecdict_tags(gloss), [])

    def test_keep_compatible_inflections_and_source_positions(self):
        exchange = "s:books/d:booked/p: booked/i:booking/p:Booked/0:book/1:p/3:books"
        self.assertEqual(ecdict_forms("book", exchange, {"noun"}), [
            {"kind": "alternateForm", "form": "book", "field": "word", "locator": "word"},
            {"kind": "inflection", "form": "books", "field": "exchange", "locator": "exchange[1]"},
        ])
        self.assertEqual(
            [(form["form"], form["locator"]) for form in ecdict_forms("book", exchange, {"verb"})],
            [("book", "word"), ("booked", "exchange[2]"), ("booking", "exchange[4]"), ("books", "exchange[8]")],
        )


if __name__ == "__main__":
    unittest.main()
