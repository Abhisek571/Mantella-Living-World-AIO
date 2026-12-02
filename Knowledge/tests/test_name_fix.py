"""Misheard names fixed before the lore lookup: the speech recognizer's near misses become the lore name, while known
names and ordinary words are never changed; the model is told what the player most likely said."""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from lw_knowledge import hookup as H  # noqa: E402
from lw_knowledge import lore as L  # noqa: E402
from lw_knowledge import mic_names as MN  # noqa: E402
from lw_knowledge import name_fix as NF  # noqa: E402

HAS_DB = os.path.exists(L.default_db_path())
SMALL = NF.NameIndex(["dwemer", "markarth", "ondolemar", "thalmor", "bannered mare", "riverwood", "brynjolf",
                      "seren", "serana", "tilma", "mount anthor"] + list(MN.CORE_NAMES), MN.CORE_NAMES)

# heard by the recognizer -> fixed (from live tests and likely misses)
MISSES = [
    ("What do you know about Twema Ruins?", "What do you know about Dwemer Ruins?"),
    ("And who rules Marketh?", "And who rules Markarth?"),
    ("Have you heard of a man called on Dolma?", "Have you heard of a man called Ondolemar?"),
    ("What do you know about the Thalmo in Skirim?", "What do you know about the Thalmor in Skyrim?"),
    ("I spoke with Brinjolf in Riften.", "I spoke with Brynjolf in Riften."),
    ("Have you met Serena?", "Have you met Serana?"),
]
LEFT_ALONE = [
    "Who runs the in here, then?", "Tell me about Markarth and Solitude.", "I met Lydia at the Bannered Mare.",
    "Thanks, I will see you in Riverwood.", "My name is Kevin.", "We fought a Dragon near the Mountain.",
    "I need Some Help with a Big Problem.", "Twema is what I said.", "", "Can you help me, Sir?",
    "What is Ulfric's plan?",
    "Have you ever been to Marcus?",
]


class SkeletonTests(unittest.TestCase):
    def test_sounds(self):
        self.assertEqual(NF.skeleton("Dwemer"), NF.skeleton("Twema"))
        self.assertEqual(NF.skeleton("Ondolemar"), NF.skeleton("ondolma"))
        self.assertEqual(NF.skeleton("Skyrim"), NF.skeleton("Skirim"))
        self.assertEqual(NF.skeleton(""), "")


class FixTests(unittest.TestCase):
    def test_misses_are_fixed(self):
        for heard, meant in MISSES:
            with self.subTest(heard=heard):
                self.assertEqual(NF.fix(heard, SMALL)[0], meant)

    def test_known_names_and_ordinary_words_stay(self):
        for line in LEFT_ALONE:
            with self.subTest(line=line):
                self.assertEqual(NF.fix(line, SMALL), (line, []))

    def test_everyday_name_only_becomes_a_well_known_name(self):
        index = NF.NameIndex(["markus", "serana"], ["serana"])  # Markus: an obscure lore name; Serana: well known
        self.assertEqual(NF.fix("Have you ever been to Marcus?", index), ("Have you ever been to Marcus?", []))
        self.assertEqual(NF.fix("Have you met Serena?", index)[0], "Have you met Serana?")
        self.assertEqual(NF.fix("Have you met Markos?", index)[0], "Have you met Markus?")  # not an everyday name

    def test_no_index(self):
        self.assertEqual(NF.fix("And who rules Marketh?", None), ("And who rules Marketh?", []))

    def test_a_tie_between_two_unknown_names_fixes_nothing(self):
        tied = NF.NameIndex(["karl", "kerl"])
        self.assertIsNone(tied.best("Kirl"))

    def test_note(self):
        self.assertEqual(NF.note([]), "")
        self.assertEqual(NF.note([("Marketh", "Markarth")]), '(The player said Markarth (written "Marketh"); the transcript misspelled it. Answer as if you heard it clearly.)')


class HookupTests(unittest.TestCase):
    def test_heard_right_never_raises(self):
        with mock.patch.object(H, "name_index", side_effect=RuntimeError("broken")):
            self.assertEqual(H.heard_right("And who rules Marketh?"), ("And who rules Marketh?", ""))

    @unittest.skipUnless(HAS_DB, "data/lore.sqlite not built (tools/build_lore.py)")
    def test_real_lore_names(self):
        for heard, meant in MISSES:
            with self.subTest(heard=heard):
                self.assertEqual(H.heard_right(heard)[0], meant)
        for line in LEFT_ALONE:
            with self.subTest(line=line):
                self.assertEqual(H.heard_right(line), (line, ""))


if __name__ == "__main__":
    unittest.main()
