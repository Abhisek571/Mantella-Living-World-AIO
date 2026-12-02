"""The home digest: a few lines about the NPC's own town in the cached part of the prompt, gated by their village
level, with the Jarl the war left in place."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from lw_knowledge import home_digest as D  # noqa: E402
from lw_knowledge import hookup as H  # noqa: E402
from lw_knowledge import knowledge as K  # noqa: E402
from lw_knowledge import lore as L  # noqa: E402

HAS_DB = os.path.exists(L.default_db_path())
NO_DB = "data/lore.sqlite not built (tools/build_lore.py)"
WAR = {"Whiterun Hold": {"ruler": "Vignar Gray-Mane", "was": "Balgruuf the Greater"}}


def village(level):
    return {"areas": {"village": level}, "topics": {}}


def tokens(lines):
    return sum((len(l) + 3) // 4 for l in lines)


@unittest.skipUnless(HAS_DB, NO_DB)
class Digest(unittest.TestCase):
    def setUp(self):
        D.reset()

    def test_village_digest(self):
        lines = D.digest_lines(K.profile_for("Camilla Valerius"))
        self.assertEqual(lines[0], "Riverwood is in Whiterun Hold, ruled by Jarl Balgruuf the Greater from Whiterun.")
        self.assertIn("Inn: Sleeping Giant Inn (Delphine, Orgnar).", lines)
        self.assertIn("Folk avoid Bleak Falls Barrow, west of Riverwood.", lines)  # a rumour only
        self.assertLessEqual(tokens(lines), D.DIGEST_BUDGET)

    def test_city_digest(self):
        lines = D.digest_lines(K.profile_for("Hulda"))
        self.assertEqual(lines[0], "Jarl Balgruuf the Greater rules Whiterun Hold from Dragonsreach.")
        for wanted in ("Inn: The Bannered Mare", "Temple: Temple of Kynareth.", "Smith: Warmaiden's", "Steward: Proventus Avenicci."):
            self.assertTrue(any(l.startswith(wanted) for l in lines), (wanted, lines))
        self.assertLessEqual(tokens(lines), D.DIGEST_BUDGET)

    def test_every_sample_city_within_budget(self):
        for name in ("Elda Early-Dawn", "Corpulus Vinius", "Kleppr", "Thoring", "Brynjolf", "Lydia"):
            lines = D.digest_lines(K.profile_for(name))
            self.assertTrue(lines, name)
            self.assertLessEqual(tokens(lines), D.DIGEST_BUDGET, name)

    def test_never_an_outdated_jarl(self):
        lines = D.digest_lines(K.profile_for("Ysolda"), rulers=WAR)
        self.assertEqual(lines[0], "Jarl Vignar Gray-Mane rules Whiterun Hold from Dragonsreach, in place of Balgruuf the Greater.")
        self.assertFalse(any(l.startswith("Steward") for l in lines))  # a new Jarl brings their own steward

    def test_a_dead_jarl_is_not_named(self):
        lines = D.digest_lines(K.profile_for("Ysolda"), dead={"013BBD"})
        self.assertFalse(any("Balgruuf" in l for l in lines), lines)

    def test_village_level_gates_the_lines(self):
        hulda = K.profile_for("Hulda")
        low = D.digest_lines(hulda, village(1))
        self.assertEqual([l.split(":")[0] for l in low][1:], ["Inn", "Temple"])
        self.assertFalse(any(l.startswith(("Smith", "Steward", "Folk avoid")) for l in low))
        self.assertFalse(any(l.startswith("Steward") for l in D.digest_lines(hulda, village(2))))
        self.assertTrue(any(l.startswith("Steward") for l in D.digest_lines(hulda, village(3))))

    def test_no_known_home_no_digest(self):
        self.assertEqual(D.digest_lines({"name": "Wanderer"}), [])
        self.assertEqual(D.digest_lines({"name": "X", "home": "Nowhere Known"}), [])
        self.assertEqual(D.digest_lines({"name": "X", "home": "Bleak Falls Barrow"}), [])  # not a town
        self.assertEqual(D.digest_lines(K.profile_for("Serana")), [])  # another age
        self.assertEqual(D.digest_lines(None), [])

    def test_a_home_inside_a_town_counts_as_the_town(self):
        self.assertEqual(D.home_town({"home": "The Bannered Mare"}), "Whiterun")
        self.assertTrue(D.digest_lines({"name": "X", "home": "The Bannered Mare", "source": K.GAME_SOURCE}))

    def test_hideouts_are_never_the_towns_shop(self):
        lines = " ".join(D.digest_lines(K.profile_for("Brynjolf")))
        self.assertNotIn("Ragged Flagon", lines)
        self.assertIn("Scorched Hammer", lines)
        self.assertTrue(D.is_hideout("the ragged flagon"))
        self.assertFalse(D.is_hideout("the winking skeever"))

    def test_without_the_lore_database_nothing(self):
        with mock.patch.object(L, "get_db", return_value=None):
            self.assertEqual(D.digest_lines(K.profile_for("Hulda")), [])

    def test_block_groups_npcs_with_the_same_lines(self):
        camilla, faendal = K.profile_for("Camilla Valerius"), K.profile_for("Faendal")
        same = D.digest_lines(camilla)
        text = D.digest_block([("Camilla Valerius", camilla, same), ("Faendal", faendal, same)])
        self.assertTrue(text.startswith("What Camilla Valerius and Faendal know of Riverwood: "), text)
        self.assertEqual(text.count("Sleeping Giant"), 1)
        self.assertEqual(D.digest_block([("Camilla Valerius", camilla, [])]), "")


@unittest.skipUnless(HAS_DB, NO_DB)
class InThePrompt(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        H.CHANNEL_DIR = self.tmp.name
        H.reset()
        D.reset()
        os.makedirs(os.path.join(self.tmp.name, "npc"))
        with open(os.path.join(self.tmp.name, "npc", "01347B.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"name": "Camilla Valerius", "ref_id": "0001347B"}, "int": {}}, f)
        with open(os.path.join(self.tmp.name, "conversation.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"player": "Player"}, "stringList": {"speakers": ["01347B"]}}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def test_digest_goes_in_the_cached_identity_part(self):
        parts = H.system_parts({"background": "Bio."}, {})
        self.assertIn("What Camilla Valerius knows of Riverwood: Riverwood is in Whiterun Hold", parts["identity"])

    def test_digest_follows_the_ruler_checks(self):
        with open(os.path.join(self.tmp.name, "knowledge_checked.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"player": "Player", "ruler:Whiterun Hold": "Vignar Gray-Mane",
                                  "ruler_was:Whiterun Hold": "Balgruuf the Greater"}, "int": {"day": 3}}, f)
        identity = H.system_parts({"background": "Bio."}, {})["identity"]
        self.assertIn("ruled by Jarl Vignar Gray-Mane from Whiterun, in place of Balgruuf the Greater.", identity)
        self.assertNotIn("ruled by Jarl Balgruuf", identity)


def tearDownModule():
    L.reset()


if __name__ == "__main__":
    unittest.main()
