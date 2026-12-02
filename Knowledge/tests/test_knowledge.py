import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from lw_knowledge import knowledge as K  # noqa: E402

BARROW = {"name": "Bleak Falls Barrow", "hold": "Falkreath Hold", "kind": "dungeon"}
RIVERWOOD = {"name": "Riverwood", "hold": "Whiterun Hold", "kind": "town"}
WHITERUN = {"name": "Whiterun", "hold": "Whiterun Hold", "kind": "city"}
DAWNSTAR = {"name": "Dawnstar", "hold": "The Pale", "kind": "city"}
WINDHELM = {"name": "Windhelm", "hold": "Eastmarch", "kind": "city"}
MARKARTH = {"name": "Markarth", "hold": "The Reach", "kind": "city"}
FORT = {"name": "Fort Greymoor", "hold": "Whiterun Hold", "kind": "fort"}
CYRODIIL = {"name": "Cyrodiil", "province": "Cyrodiil", "kind": "province"}
DIMHOLLOW = {"name": "Dimhollow Crypt", "hold": "The Pale", "kind": "dungeon"}


def profile(**kw):
    p = {"home": None, "hold": None, "origin_province": "Skyrim", "profession": "commoner",
         "standing": "common", "travel": "home", "era": "current", "ties": [],
         "observation": 2, "education": 2}
    p.update(kw)
    return p


CAMILLA = profile(home="Riverwood", hold="Whiterun Hold", origin_province="Cyrodiil",
                  profession="merchant", ties=[
                      {"place": "Riverwood Trader", "level": 5, "inside": True},
                      {"place": "Bleak Falls Barrow", "level": 4, "inside": False}])
GUARD = profile(home="Whiterun", hold="Whiterun Hold", profession="guard")
FARENGAR = profile(home="Whiterun", hold="Whiterun Hold", profession="court_wizard", education=5,
                   ties=[{"topic": "dragonstone", "level": 5, "inside": True}])
COURIER = profile(home="Whiterun", hold="Whiterun Hold", profession="courier", travel="province")
SERANA = profile(home=None, hold=None, profession="vampire", era="ancient", education=4,
                 ties=[{"place": "Castle Volkihar", "level": 5, "inside": True},
                       {"place": "Dimhollow Crypt", "level": 5, "inside": True}])


class PlaceLevels(unittest.TestCase):
    def test_camilla_barrow_4_outside(self):
        self.assertEqual(K.place_level(CAMILLA, BARROW), 4)

    def test_camilla_barrow_never_5_without_inside(self):
        p = profile(home="Riverwood", hold="Whiterun Hold",
                    ties=[{"place": "Bleak Falls Barrow", "level": 5, "inside": False}])
        self.assertEqual(K.place_level(p, BARROW), 4)

    def test_camilla_workplace_5_inside(self):
        self.assertEqual(K.place_level(CAMILLA, "Riverwood Trader"), 5)

    def test_guard_barrow_2(self):
        self.assertEqual(K.place_level(GUARD, BARROW), 2)

    def test_own_town_4(self):
        self.assertEqual(K.place_level(CAMILLA, RIVERWOOD), 4)

    def test_own_hold_3(self):
        p = profile(home="Riverwood", hold="Whiterun Hold", profession="farmer")
        self.assertEqual(K.place_level(p, WHITERUN), 3)

    def test_neighbour_2_far_1(self):
        p = profile(home="Riverwood", hold="Whiterun Hold", profession="farmer")
        self.assertEqual(K.place_level(p, DAWNSTAR), 2)
        p2 = profile(home="Markarth", hold="The Reach", profession="farmer")
        self.assertEqual(K.place_level(p2, WINDHELM), 1)

    def test_merchant_bonus_on_trade_towns(self):
        p = profile(home="Markarth", hold="The Reach", profession="merchant")
        self.assertEqual(K.place_level(p, WINDHELM), 2)

    def test_soldier_bonus_on_forts(self):
        p = profile(home="Whiterun", hold="Whiterun Hold", profession="soldier")
        self.assertEqual(K.place_level(p, FORT), 4)

    def test_origin_province_3(self):
        self.assertEqual(K.place_level(CAMILLA, CYRODIIL), 3)
        self.assertEqual(K.place_level(GUARD, CYRODIIL), 1)

    def test_traveller_plus_one_on_routes(self):
        p = profile(home="Markarth", hold="The Reach", profession="farmer", travel="province")
        self.assertEqual(K.place_level(p, WINDHELM), 2)
        p2 = profile(home="Markarth", hold="The Reach", profession="farmer", travel="regional")
        self.assertEqual(K.place_level(p2, WHITERUN), 3)

    def test_courier_settlements_3_everywhere(self):
        self.assertEqual(K.place_level(COURIER, MARKARTH), 3)
        self.assertEqual(K.place_level(COURIER, DAWNSTAR), 3)

    def test_level_capped_at_4_without_tie(self):
        p = profile(home="Whiterun", hold="Whiterun Hold", profession="merchant", travel="province")
        self.assertEqual(K.place_level(p, WHITERUN), 4)

    def test_ancient_capped_2_except_ties(self):
        self.assertEqual(K.place_level(SERANA, DIMHOLLOW), 5)
        self.assertLessEqual(K.place_level(SERANA, WHITERUN), 2)

    def test_unknown_place_string_level_1(self):
        self.assertEqual(K.place_level(GUARD, "Nowhere In Particular"), 1)

    def test_bad_profile_never_raises(self):
        self.assertEqual(K.place_level({}, BARROW), 1)
        self.assertEqual(K.place_level(None, None), 1)


class TopicLevels(unittest.TestCase):
    def test_farengar_dragonstone_topic_5(self):
        self.assertEqual(K.topic_level(FARENGAR, "dragonstone"), 5)

    def test_topic_tie_5_needs_inside(self):
        p = profile(ties=[{"topic": "dragonstone", "level": 5, "inside": False}])
        self.assertEqual(K.topic_level(p, "dragonstone"), 4)

    def test_courier_roads_3(self):
        self.assertEqual(K.topic_level(COURIER, "roads"), 3)

    def test_guard_local_crime_bonus(self):
        self.assertGreater(K.topic_level(GUARD, "local_crime"), K.topic_level(CAMILLA, "local_crime"))

    def test_scholar_magic_bonus(self):
        self.assertGreaterEqual(K.topic_level(FARENGAR, "magic"), 3)

    def test_serana_recent_events_capped(self):
        self.assertEqual(K.topic_level(SERANA, "civil_war"), 1)
        self.assertEqual(K.topic_level(SERANA, "dragons_return"), 1)
        self.assertGreaterEqual(K.topic_level(SERANA, "vampires"), 3)

    def test_unknown_topic_level_1(self):
        self.assertEqual(K.topic_level(GUARD, "some_unheard_topic"), 1)

    def test_levels_in_range(self):
        for p in (CAMILLA, GUARD, FARENGAR, COURIER, SERANA, {}):
            for t in ("roads", "trade", "magic", "civil_war", "dragonstone", "x"):
                self.assertIn(K.topic_level(p, t), range(1, 6))


class ProfileMatching(unittest.TestCase):
    TABLE = {
        "Camilla Valerius|Imperial|01347B": {"name": "Camilla Valerius", "base_id": "01347B"},
        "Jarl Ulfric Stormcloak|Nord|01414D": {"name": "Jarl Ulfric Stormcloak", "base_id": "01414D"},
        "Astrid|Nord|01BDB4": {"name": "Astrid", "base_id": "01BDB4"},
        "Guard|Nord|0A1B2C": {"name": "Guard", "base_id": "0A1B2C"},
        "Guard|Nord|0A1B2D": {"name": "Guard", "base_id": "0A1B2D"},
    }

    def find(self, *args):
        with mock.patch.object(K, "profiles", return_value=self.TABLE):
            found = K.profile_for(*args)
        return found and found["base_id"]

    def test_exact_key_name_and_base_id(self):
        self.assertEqual(self.find("Camilla Valerius", "Imperial", "0001347B"), "01347B")
        self.assertEqual(self.find("camilla valerius"), "01347B")
        self.assertEqual(self.find("Camilla Valerius", "", "47B"), "01347B")  # a masked light-plugin id: last 3 digits

    def test_title_and_namesakes(self):
        self.assertEqual(self.find("Ulfric Stormcloak"), "01414D")  # asked for without the title
        self.assertIsNone(self.find("Astrid", "", "FE001234"))  # another plugin's Astrid
        self.assertIsNone(self.find("Guard"))  # two guards and no base id: neither
        self.assertEqual(self.find("Guard", "", "0A1B2D"), "0A1B2D")
        self.assertIsNone(self.find("Nobody"))
        self.assertIsNone(self.find(None))

    def test_a_new_table_is_indexed_again(self):
        self.assertEqual(self.find("Astrid"), "01BDB4")
        other = {"Astrid|Nord|0ABCDE": {"name": "Astrid", "base_id": "0ABCDE"}}
        with mock.patch.object(K, "profiles", return_value=other):
            self.assertEqual(K.profile_for("Astrid")["base_id"], "0ABCDE")

    def test_returns_a_copy(self):
        with mock.patch.object(K, "profiles", return_value=self.TABLE):
            K.profile_for("Astrid")["home"] = "changed"
        self.assertNotIn("home", self.TABLE["Astrid|Nord|01BDB4"])


WINTERHOLD = {"name": "Winterhold", "hold": "Winterhold", "kind": "city"}


def hub_npc(**kw):
    """A game npc file as the Integration Hub writes it (flattened): every who field present, empty when unknown."""
    npc = {"name": "Hroki", "hold": "", "home": "", "home_town": "", "race": "", "work": "", "guard": 0,
           "follower": 0, "minor": 0, "groups": []}
    npc.update(kw)
    return npc


class GameProfiles(unittest.TestCase):
    """Rule-only profiles for NPCs profiles.json does not cover, from the game's npc file."""

    def build(self, **kw):
        return K.game_profile("Hroki", "FE0012AB", hub_npc(**kw))

    def test_modded_blacksmith_knows_home_best_and_far_holds_least(self):
        p = self.build(hold="Whiterun", home="Riverwood", home_town="Riverwood", race="Nord", work="blacksmith")
        self.assertEqual((p["home"], p["hold"], p["profession"], p["origin_province"]),
                         ("Riverwood", "Whiterun Hold", "blacksmith", "Skyrim"))
        self.assertEqual(K.place_level(p, RIVERWOOD), 4)
        self.assertEqual(K.place_level(p, WHITERUN), 3)
        self.assertEqual(K.place_level(p, DAWNSTAR), 2)  # The Pale borders Whiterun Hold
        self.assertEqual(K.place_level(p, WINTERHOLD), 1)
        self.assertEqual(K.topic_level(p, "smithing"), 2)  # the profession bonus

    def test_rule_only_no_ties_and_marked_as_game_built(self):
        p = self.build(hold="Whiterun", home_town="Riverwood")
        self.assertEqual(p["ties"], [])
        self.assertTrue(K.is_game_built(p))
        self.assertEqual(p["base_id"], "0012AB")
        self.assertEqual(K.own_name(p), "")
        self.assertEqual(K.own_name({"name": "Camilla Valerius"}), "Camilla Valerius")
        self.assertFalse(K.is_game_built(CAMILLA))

    def test_home_in_places_gives_its_town(self):
        # a spouse moved into Breezehome lives in Whiterun, not their old editor town
        p = self.build(hold="Whiterun", home="Breezehome", home_town="Riverwood")
        self.assertEqual(p["home"], "Whiterun")

    def test_editor_town_before_unknown_home_name(self):
        p = self.build(hold="Rift", home="Hroki's Shack", home_town="Shor's Stone")
        self.assertEqual((p["home"], p["hold"]), ("Shor's Stone", "The Rift"))
        self.assertEqual(self.build(home="Hroki's Shack")["home"], "Hroki's Shack")

    def test_solstheim_hold_from_the_town(self):
        # the game's hold list has no Solstheim: Raven Rock gives it
        self.assertEqual(self.build(home_town="Raven Rock")["hold"], "Solstheim")

    def test_no_home_no_hold_knows_skyrim_only_by_name(self):
        p = self.build(race="Wood Elf")
        self.assertEqual((p["home"], p["hold"], p["origin_province"]), (None, None, "Valenwood"))
        self.assertEqual(K.place_level(p, WHITERUN), 1)
        self.assertEqual(K.place_level(p, {"name": "Valenwood", "province": "Valenwood", "kind": "province"}), 3)

    def test_professions_from_work_guard_minor_and_groups(self):
        cases = [({"work": "jarl"}, "court", "ruler"), ({"work": "steward"}, "court", "high"),
                 ({"work": "apothecary"}, "alchemist", "common"), ({"work": "guard captain", "guard": 1}, "guard", "common"),
                 ({"guard": 1}, "guard", "common"), ({"minor": 1, "guard": 1}, "child", "common"),
                 ({"groups": ["Legion", "College of Winterhold"]}, "mage", "common"),
                 ({"groups": ["Companions"]}, "mercenary", "common"), ({}, "commoner", "common")]
        for fields, profession, standing in cases:
            p = self.build(**fields)
            self.assertEqual((p["profession"], p["standing"]), (profession, standing), fields)
        self.assertEqual(self.build(groups=["College of Winterhold"])["education"], 4)

    def test_travel_follows_the_job_and_followers_get_around(self):
        self.assertEqual(self.build()["travel"], "home")
        self.assertEqual(self.build(follower=1)["travel"], "regional")
        self.assertEqual(self.build(groups=["Legion"])["travel"], "regional")  # soldiers, as in profiles.json

    def test_custom_race_has_no_origin(self):
        self.assertIsNone(self.build(race="Snow Elf Lich")["origin_province"])
        self.assertEqual(self.build(race="Dark Elf")["origin_province"], "Morrowind")

    def test_no_profile_without_name_or_who_fields(self):
        self.assertIsNone(K.game_profile("", "0012AB", hub_npc()))
        self.assertIsNone(K.game_profile("Hroki", "0012AB", {"name": "Hroki", "ref_id": "FE0012AB"}))  # older Hub
        self.assertIsNone(K.game_profile("Hroki", "0012AB", None))

    def test_bad_values_never_raise(self):
        p = K.game_profile("Hroki", None, hub_npc(groups=5, hold=7, race=None, work=["x"]))
        self.assertEqual((p["profession"], p["hold"], p["base_id"]), ("commoner", None, ""))


class PlacesBeenWithYou(unittest.TestCase):
    """Places an NPC has been to with the player count as first-hand ties."""

    def test_a_new_place_becomes_level_5_inside(self):
        p = K.with_visits(GUARD, ["Bleak Falls Barrow"])
        self.assertEqual(K.place_level(GUARD, BARROW), 2)
        self.assertEqual(K.place_level(p, BARROW), 5)
        self.assertEqual(GUARD["ties"], [])  # the shared profile is never changed

    def test_a_never_inside_tie_is_opened_and_ready_lines_dropped(self):
        p = K.with_visits(dict(CAMILLA, lines="Identity: ...\nCamilla has never been inside Bleak Falls Barrow."),
                          ["bleak falls barrow"])
        tie = next(t for t in p["ties"] if t["place"] == "Bleak Falls Barrow")
        self.assertEqual((tie["level"], tie["inside"]), (5, True))
        self.assertIsNone(p["lines"])
        self.assertFalse(CAMILLA["ties"][1]["inside"])

    def test_a_place_already_known_inside_keeps_the_ready_lines(self):
        p = K.with_visits(dict(CAMILLA, lines="Identity: ready."), ["Riverwood Trader", "Whiterun"])
        self.assertEqual(p["lines"], "Identity: ready.")
        self.assertEqual(len(p["ties"]), 3)

    def test_nothing_visited_or_bad_input_changes_nothing(self):
        self.assertIs(K.with_visits(CAMILLA, []), CAMILLA)
        self.assertIs(K.with_visits(CAMILLA, None), CAMILLA)
        self.assertIs(K.with_visits(CAMILLA, [5, "  "]), CAMILLA)
        self.assertIsNone(K.with_visits(None, ["Whiterun"]))


class PeopleNamed(unittest.TestCase):
    """Who a knowledge line names, for dropping lines about people who are dead (shipped profiles.json)."""

    def names(self, text, speaker=""):
        return [name for name, _ in K.people_named(text, speaker)]

    def test_full_and_unique_first_names(self):
        self.assertEqual(self.names("Saadia serves drinks and Nazeem visits the Cloud District."), ["Saadia", "Nazeem"])
        self.assertEqual(K.people_named("Ask Saadia.")[0][1], "013BA2")

    def test_places_generic_names_hyphen_words_and_the_speaker_are_no_people(self):
        self.assertEqual(self.names("Whiterun and Solitude Guard patrols near the Snow-Shod farm."), [])
        self.assertEqual(self.names("Hulda runs the inn with Saadia.", "Hulda"), ["Saadia"])

    def test_a_line_about_a_death_stays(self):
        dead = {"013BA2"}
        self.assertTrue(K.names_the_dead("Saadia will fetch more mead.", dead))
        self.assertFalse(K.names_the_dead("Saadia was killed last week.", dead))
        self.assertFalse(K.names_the_dead("Saadia will fetch more mead.", {"013BBF"}))
        self.assertFalse(K.names_the_dead("Saadia will fetch more mead.", set()))
        self.assertFalse(K.names_the_dead(None, dead))

    def test_only_the_late_marks_a_death(self):
        dead = {"013BA2"}
        self.assertFalse(K.names_the_dead("The late Saadia kept this inn.", dead))
        self.assertTrue(K.names_the_dead("It's late, Saadia is closing up.", dead))
        self.assertTrue(K.names_the_dead("Saadia stays up late.", dead))


if __name__ == "__main__":
    unittest.main()
