"""Skyrim names in the speech recognizer's hint (Direct AI Connect's mic_prompt hook): what this talk's lore was about
first, then the core list, never past the size cap, nothing when Knowledge is off."""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from lw_knowledge import hookup as H  # noqa: E402
from lw_knowledge import mic_names as MN  # noqa: E402

STOCK = "This is a conversation with Farengar Secret-Fire in Dragonsreach."


class HintTests(unittest.TestCase):
    def test_keeps_mantellas_hint_and_adds_names(self):
        said = MN.hint(STOCK)
        self.assertTrue(said.startswith(STOCK + MN.LEAD))
        for name in ("Markarth", "Dwemer", "Ondolemar", "Thalmor"):
            self.assertIn(name, said)

    def test_recent_lore_comes_first(self):
        said = MN.hint(STOCK, {"Farengar": ["Nchuand-Zel", "Calcelmo"]})
        names = said[len(STOCK + MN.LEAD):].rstrip(".").split(", ")
        self.assertEqual(names[:2], ["Calcelmo", "Nchuand-Zel"])

    def test_no_repeats_of_people_or_places_already_named(self):
        said = MN.hint("This is a conversation with Serana in Whiterun.", {"Serana": ["Markarth"]}, ["Serana"])
        tail = said.split(MN.LEAD)[1]
        self.assertNotIn("Serana", tail)
        self.assertNotIn("Whiterun", tail)
        self.assertEqual(tail.count("Markarth"), 1)

    def test_never_longer_than_the_cap(self):
        many = {"A": [f"Place number {i}" for i in range(60)]}
        self.assertLessEqual(len(MN.hint(STOCK, many)), MN.MAX_HINT_CHARS)
        self.assertLessEqual(len(MN.recent_names(many)), MN.MAX_RECENT)

    def test_a_hint_with_no_room_is_left_alone(self):
        long_hint = "x" * MN.MAX_HINT_CHARS
        self.assertEqual(MN.hint(long_hint), long_hint)

    def test_empty_or_odd_input(self):
        self.assertTrue(MN.hint("").startswith(MN.LEAD))
        self.assertEqual(MN.recent_names({"A": [None, "", "  "]}), [])


class HookTests(unittest.TestCase):
    def test_off_leaves_mantellas_hint(self):
        with mock.patch.object(H, "mode", return_value="off"):
            self.assertIsNone(H.mic_prompt(STOCK, {"names": ["Farengar Secret-Fire"]}))

    def test_on_uses_this_talks_lore(self):
        with mock.patch.object(H, "mode", return_value="full"), \
                mock.patch.object(H, "_recent_titles", return_value={"Farengar": ["Calcelmo"]}):
            said = H.mic_prompt(STOCK, {"names": ["Farengar Secret-Fire"]})
        self.assertIn(MN.LEAD + "Calcelmo, ", said)

    def test_registered_and_safe_on_an_older_exe(self):
        import lw_knowledge as K

        class OldApi:
            def __init__(self):
                self.hooks = []

            def on(self, hook, fn):
                if hook == "mic_prompt":
                    raise ValueError("unknown hook")
                self.hooks.append(hook)

        api = OldApi()
        with mock.patch.object(H, "write_checks"), mock.patch.object(K, "_hub_tab", return_value=None):
            K.register(api)  # must not raise: the rest of Knowledge still loads
        self.assertIn("system_parts", api.hooks)


if __name__ == "__main__":
    unittest.main()
