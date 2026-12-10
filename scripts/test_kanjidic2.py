import json
import unittest

import kanjidic2


class KanjidicTest(unittest.TestCase):
    def test_rows_preserve_publisher_strokes_and_reading_notation(self):
        dictionary = {"characters": [
            {
                "literal": "\u9022",
                "misc": {"strokeCounts": [10, 9, 11]},
                "readingMeaning": {
                    "groups": [{
                        "readings": [
                            {"type": "ja_on", "value": "\u30db\u30a6"},
                            {"type": "pinyin", "value": "feng2"},
                            {"type": "ja_kun", "value": "\u3042.\u3046"},
                        ],
                        "meanings": [{"lang": "en", "value": "meeting"}, {"lang": "fr", "value": "rencontre"}],
                    }],
                    "nanori": ["\u3042\u3044"],
                },
            },
            {
                "literal": "\U00020b9f",
                "misc": {"strokeCounts": [5]},
                "readingMeaning": {
                    "groups": [{
                        "readings": [{"type": "ja_kun", "value": "\u3057\u304b.\u308b"}],
                        "meanings": [{"lang": "en", "value": "scold"}, {"lang": "en", "value": "reprove"}],
                    }],
                    "nanori": [],
                },
            },
            {"literal": "\u3402", "misc": {"strokeCounts": [6]}, "readingMeaning": None},
        ]}
        actual = [(character, json.loads(payload)) for character, payload in kanjidic2.rows(dictionary)]
        self.assertEqual(actual, [
            ("\u9022", {
                "strokeCount": 10,
                "onReadings": ["\u30db\u30a6"], "kunReadings": ["\u3042.\u3046"],
                "nameReadings": ["\u3042\u3044"], "meanings": ["meeting"],
            }),
            ("\U00020b9f", {
                "strokeCount": 5,
                "onReadings": [], "kunReadings": ["\u3057\u304b.\u308b"],
                "nameReadings": [], "meanings": ["scold", "reprove"],
            }),
            ("\u3402", {
                "strokeCount": 6,
                "onReadings": [], "kunReadings": [], "nameReadings": [], "meanings": [],
            }),
        ])
