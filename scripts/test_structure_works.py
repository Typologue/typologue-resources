import unittest
from collections import Counter

from structure_works import Sentence, Token, apply_reviewed_readings, compile_sentence, crossing_reading


class CrossingRubyTest(unittest.TestCase):
    def test_recover_uncovered_han_without_replacing_authored_ruby(self):
        # Aozora Bunko, The Cat Office.
        mark = Token(0, 1, "\u3055")
        sentence = Sentence("\u5c04\u3057\u8fbc\u3093\u3067", [mark], False)
        token = Token(0, 4, "\u30b5\u30b7\u30b3\u30f3")
        recovered = crossing_reading(sentence, token, sentence.ruby)
        self.assertEqual(recovered, Token(1, 4, "\u3057\u3053\u3093"))

        original = compile_sentence(sentence, [token], Counter())
        corrected = compile_sentence(sentence, [token, recovered], Counter())
        self.assertEqual(original["text"], corrected["text"])
        self.assertEqual(original["units"][0], corrected["units"][0])
        self.assertEqual(original["units"][2], {"text": "\u8fbc", "keys": []})
        self.assertEqual(corrected["units"][1]["keys"], ["shikonn"])

    def test_recover_han_before_authored_ruby(self):
        # Aozora Bunko, I Am a Cat.
        mark = Token(2, 3, "\u3053\u3082")
        sentence = Sentence("\u7acb\u3066\u7c60\u308b", [mark], False)
        token = Token(0, 4, "\u30bf\u30c6\u30b3\u30e2\u30eb")
        self.assertEqual(crossing_reading(sentence, token, sentence.ruby),
                         Token(0, 2, "\u305f\u3066"))

    def test_require_matching_kana_and_reject_bare_han_fragments(self):
        mark = Token(0, 1, "\u3055")
        sentence = Sentence("\u5c04\u3057\u8fbc\u3093\u3067", [mark], False)
        for wrong in ("\u30a4\u30b7\u30b3\u30f3", "\u30b5\u30c8\u30b3\u30f3",
                      "\u30b5\u30b7\u30e3\u30f3"):
            self.assertIsNone(crossing_reading(sentence, Token(0, 4, wrong), sentence.ruby))

        # The tokenizer treats this fragment from I Am a Cat as a name.
        now = Token(1, 2, "\u3044\u307e")
        sentence = Sentence("\u4e0a\u4eca", [now], False)
        token = Token(0, 2, "\u30ab\u30df\u30a4\u30de")
        self.assertIsNone(crossing_reading(sentence, token, sentence.ruby))


class ReviewedReadingTest(unittest.TestCase):
    def test_supply_missing_reading_in_a_new_revision(self):
        # I Am a Cat has authored ruby on the following character.
        mark = Token(3, 4, "\u3044\u307e")
        sentence = Sentence("\u305d\u306e\u4e0a\u4eca\u307e\u3067", [mark], False)
        original = compile_sentence(sentence, [], Counter())
        correction = {"sentence": 0, "start": 2, "text": "\u4e0a", "reading": "\u3046\u3048"}
        revised, = apply_reviewed_readings([original], [sentence], [correction])

        self.assertEqual(original["text"], revised["text"])
        self.assertEqual(original["units"][1]["keys"], [])
        self.assertEqual(revised["units"][1]["keys"], ["ue"])
        self.assertEqual(original["units"][2:], revised["units"][2:])

        with self.assertRaisesRegex(ValueError, "whole source units"):
            apply_reviewed_readings([original], [sentence], [{**correction, "start": 1}])
        with self.assertRaisesRegex(ValueError, "overlaps source ruby"):
            apply_reviewed_readings([original], [sentence], [{**correction, "text": "\u4e0a\u4eca"}])


if __name__ == "__main__":
    unittest.main()
