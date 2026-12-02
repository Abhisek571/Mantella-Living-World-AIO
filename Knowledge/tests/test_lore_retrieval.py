"""Lore retrieval beyond names in the player's line: the place the talk is in ("who rules this town?", "where's the
inn?"), follow-up lines ("tell me more", "who are they?") with the NPC's last reply, Jarls the war replaced, "only heard
the name" lines and how sure the NPC is ("Has heard", "Rumour says"). Every path must keep every filter."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from lw_knowledge import hookup as H  # noqa: E402
from lw_knowledge import knowledge as K  # noqa: E402
from lw_knowledge import lore as L  # noqa: E402

HAS_DB = os.path.exists(L.default_db_path())
NO_DB = "data/lore.sqlite not built (tools/build_lore.py)"
QUESTS = {"quests": {}}
WAR = {"Whiterun Hold": {"ruler": "Vignar Gray-Mane", "was": "Balgruuf the Greater"}}


def npc(name):
    return K.profile_for(name)


def look(text, who, place=None, sent=None, recent=None, reply="", rulers=None, budget=150, levels=None):
    return L.lookup(text, npc(who) if isinstance(who, str) else who, budget, world=QUESTS, sent=sent, place=place,
                    recent=recent, reply=reply, rulers=rulers, npc_levels=levels)


def joined(lines):
    return " ".join(lines)


@unittest.skipUnless(HAS_DB, NO_DB)
class PlaceWords(unittest.TestCase):
    def test_the_jarl_of_the_place_the_talk_is_in(self):
        self.assertIn("Balgruuf the Greater rules Whiterun Hold", joined(look("Who runs this town?", "Hulda", "The Bannered Mare")))
        self.assertIn("Balgruuf", joined(look("Who's the Jarl around here?", "Camilla Valerius", "Riverwood")))  # a village
        self.assertIn("Elisif", joined(look("Who rules this city?", "Lydia", "Solitude")))
        self.assertIn("Ulfric", joined(look("Who's the Jarl in this city?", "Elda Early-Dawn", "Candlehearth Hall")))

    def test_a_named_place_wins_over_where_the_talk_is(self):
        lines = look("Who is the Jarl of Riften?", "Lydia", "Whiterun")
        self.assertTrue(lines[0].startswith("Laila Law-Giver rules The Rift"), lines)  # the Jarl before the city's facts

    def test_inn_temple_and_keep_of_the_town(self):
        self.assertIn("Sleeping Giant Inn", joined(look("Where's the inn?", "Lydia", "Riverwood")))
        self.assertIn("Temple of Kynareth", joined(look("Where's the temple?", "Lydia", "Whiterun")))
        keep = look("What can you tell me about the keep?", "Severio Pelagia", "Whiterun")
        self.assertIn("Dragonsreach", joined(keep))
        self.assertNotIn("Dungeon", joined(keep))  # the keep, not its dungeon

    def test_this_town_and_this_place(self):
        self.assertIn("capital of Eastmarch", joined(look("Tell me about this city.", "Lydia", "Windhelm")))
        self.assertIn("Winking Skeever", joined(look("What is this place?", "Lydia", "The Winking Skeever")))  # standing in it

    def test_place_words_need_a_question(self):
        for line in ("I like this town.", "I'll meet you at the inn later.", "Can I rent a room for the night?",
                     "Do you sell mead here?", "Wait here."):
            self.assertEqual(look(line, "Hulda", "The Bannered Mare"), [], line)

    def test_unknown_or_missing_place_adds_nothing(self):
        self.assertEqual(look("Who's the Jarl here?", "Lydia", "Somewhere Nobody Mapped"), [])
        self.assertEqual(look("Who's the Jarl here?", "Lydia", None), [])
        self.assertEqual(look("What is this place?", "Lydia", ""), [])

    def test_place_path_keeps_every_filter(self):
        barrow = joined(look("What is this place?", "Lydia", "Bleak Falls Barrow"))
        self.assertIn("Bleak Falls Barrow", barrow)
        for leak in ("pillar", "claw", "word wall", "Arvel", "draugr overlord", "Unrelenting Force"):
            self.assertNotIn(leak, barrow)
        # a secret place the talk happens to be in: no lore, not even "only heard the name"
        self.assertEqual(look("What is this place?", "Camilla Valerius", "Forgotten Vale"), [])
        inn = joined(look("Tell me about this place.", "Severio Pelagia", "The Bannered Mare"))
        for leak in ("Maven", "fire pit", "cupboard"):
            self.assertNotIn(leak, inn)

    def test_where_is(self):
        db = L.get_db()
        self.assertEqual(L.where_is(db, "The Bannered Mare"), {"name": "The Bannered Mare", "town": "Whiterun",
                                                                 "hold": "Whiterun Hold"})
        self.assertEqual(L.where_is(db, "Riverwood")["hold"], "Whiterun Hold")
        self.assertEqual(L.where_is(db, "The Reach")["hold"], "The Reach")
        self.assertEqual(L.where_is(db, ""), {})


@unittest.skipUnless(HAS_DB, NO_DB)
class FollowUps(unittest.TestCase):
    def test_tell_me_more_goes_on_with_the_last_name_without_repeating(self):
        sent, recent = set(), []
        first = look("Tell me about Windhelm.", "Lydia", "Whiterun", sent, recent)
        more = look("Tell me more about it.", "Lydia", "Whiterun", sent, recent)
        self.assertTrue(first and more)
        self.assertFalse(set(first) & set(more))
        self.assertEqual(recent, [L.get_db().names["windhelm"]])

    def test_who_rules_there_points_at_the_place_just_named(self):
        sent, recent = set(), []
        look("Have you been to Markarth?", "Lydia", "Whiterun", sent, recent)
        self.assertIn("Igmund", joined(look("Who rules there?", "Lydia", "Whiterun", sent, recent)))

    def test_no_follow_up_word_no_lore(self):
        sent, recent = set(), []
        look("Tell me about Windhelm.", "Lydia", "Whiterun", sent, recent)
        self.assertEqual(look("Thanks, goodbye.", "Lydia", "Whiterun", sent, recent), [])

    def test_a_new_name_wins_over_the_earlier_one(self):
        sent, recent = set(), []
        look("Tell me about the Thalmor.", "Lydia", "Whiterun", sent, recent)
        lines = joined(look("And what about Riften?", "Lydia", "Whiterun", sent, recent))
        self.assertIn("Riften", lines)
        self.assertNotIn("Aldmeri", lines)

    def test_names_in_the_npcs_last_reply(self):
        self.assertIn("Aldmeri Dominion", joined(look("Who are they?", "Hulda", "The Bannered Mare",
                                                      reply="The Thalmor have been asking questions around town.")))
        barrow = joined(look("Why, what's up there?", "Camilla Valerius", "Riverwood",
                             reply="Bleak Falls Barrow? Nobody sensible goes up there."))
        self.assertIn("dead do not rest", barrow)
        self.assertNotIn("word wall", barrow)  # the reply path keeps the filters too

    def test_reply_names_only_for_a_line_that_names_nothing(self):
        lines = joined(look("Tell me about Markarth instead.", "Lydia", "Whiterun", reply="I grew up near Riften."))
        self.assertNotIn("Riften is", lines)
        self.assertEqual(look("I see.", "Lydia", "Whiterun", reply="Ulfric Stormcloak started this war."), [])

    def test_remember_keeps_the_newest_two(self):
        recent = [1, 2]
        L.remember(recent, [3])
        self.assertEqual(recent, [3, 1])
        L.remember(recent, [1, 4, 5])
        self.assertEqual(recent, [1, 4])
        L.remember(None, [1])  # no list: nothing to keep
        L.remember(recent, [])
        self.assertEqual(recent, [1, 4])


@unittest.skipUnless(HAS_DB, NO_DB)
class Rulers(unittest.TestCase):
    def test_current_ruler(self):
        self.assertEqual(L.current_ruler("Whiterun Hold"), ("Balgruuf the Greater", ""))
        self.assertEqual(L.current_ruler("whiterun", WAR), ("Vignar Gray-Mane", "Balgruuf the Greater"))
        self.assertEqual(L.current_ruler("Nowhere"), ("", ""))

    def test_people_lines_after_the_war(self):
        lydia = npc("Lydia")
        self.assertEqual(L.people_line("Vignar Gray-Mane", lydia, WAR),
                         "Vignar Gray-Mane rules Whiterun Hold now, in place of Balgruuf the Greater.")
        self.assertEqual(L.people_line("Balgruuf the Greater", lydia, WAR),
                         "Balgruuf the Greater no longer rules Whiterun Hold; Vignar Gray-Mane does now.")
        # a deposed Jarl the game did not name as replaced is still not called the ruler
        self.assertEqual(L.people_line("Balgruuf the Greater", lydia, {"Whiterun Hold": {"ruler": "Vignar Gray-Mane"}}),
                         "Balgruuf the Greater no longer rules Whiterun Hold; Vignar Gray-Mane does now.")
        self.assertEqual(L.people_line("Balgruuf the Greater", lydia), "Balgruuf the Greater rules Whiterun Hold from Whiterun.")

    def test_the_jarl_here_after_the_war(self):
        lines = joined(look("Who rules this city now?", "Ysolda", "Whiterun", rulers=WAR))
        self.assertIn("Vignar Gray-Mane rules Whiterun Hold now", lines)
        self.assertNotIn("Balgruuf the Greater rules", lines)


@unittest.skipUnless(HAS_DB, NO_DB)
class OnlyTheName(unittest.TestCase):
    def test_a_name_with_every_fact_blocked(self):
        sent = set()
        self.assertEqual(look("Have you met Kleppr?", "Camilla Valerius", sent=sent),
                         ["Camilla Valerius has only heard the name Kleppr, nothing more."])
        self.assertEqual(look("Kleppr, though?", "Camilla Valerius", sent=sent), [])  # once a talk

    def test_not_for_names_already_told(self):
        sent = set()
        self.assertTrue(look("Who is Ulfric Stormcloak?", "Lydia", sent=sent))
        self.assertEqual(look("Who is Ulfric Stormcloak?", "Lydia", sent=sent), [])

    def test_never_for_secrets_or_hidden_people(self):
        self.assertEqual(look("Who are the Black Hand?", "Camilla Valerius"), [])
        self.assertEqual(look("Have you heard of the Forgotten Vale?", "Camilla Valerius"), [])

    def test_not_for_places_the_player_did_not_name(self):
        # "the inn" of a far town: the player never said its name, so nobody claims to have heard it
        far = dict(npc("Camilla Valerius"), hold="The Reach", home="Markarth")
        self.assertNotIn("only heard", joined(look("Where's the inn?", far, "Riverwood")))

    def test_retrieve_keeps_the_kinds_apart(self):
        found = L.retrieve("Have you met Kleppr?", npc("Camilla Valerius"), 150, world=QUESTS)
        self.assertEqual(found["facts"], [])
        self.assertEqual(len(found["unknown"]), 1)
        self.assertEqual(found["articles"], [L.get_db().names["kleppr"]])
        self.assertEqual(L.retrieve("", npc("Camilla Valerius")), {"facts": [], "unknown": [], "articles": []})


@unittest.skipUnless(HAS_DB, NO_DB)
class Confidence(unittest.TestCase):
    def art(self, title):
        db = L.get_db()
        return db.articles[db.names[title.lower()]]

    def test_levels_of_sureness(self):
        camilla = npc("Camilla Valerius")  # Riverwood, Whiterun Hold
        self.assertEqual(L.confidence(self.art("Whiterun"), 3, 3, camilla), "first_hand")  # own hold
        self.assertEqual(L.confidence(self.art("Solitude"), 1, 1, camilla), "rumour")  # far hold
        self.assertEqual(L.confidence(self.art("Dawnstar"), 2, 2, camilla), "heard")  # neighbouring hold
        self.assertEqual(L.confidence(self.art("Dawnstar"), 1, 3, camilla), "first_hand")  # well within
        thalmor = self.art("Thalmor")
        self.assertEqual(L.confidence(thalmor, 2, 2, camilla), "heard")
        low = {"areas": {}, "topics": {"politics": 1}}
        self.assertEqual(L.confidence(thalmor, 1, 1, camilla, low), "rumour")

    def test_prefixes_in_the_lines(self):
        solitude = look("Have you heard of Solitude?", "Camilla Valerius")
        self.assertTrue(solitude and all(l.startswith("Rumour says: ") for l in solitude), solitude)
        own = look("What do you know about Whiterun?", "Camilla Valerius")
        self.assertFalse(any(l.startswith(("Rumour says", "Has heard")) for l in own), own)
        # generated who-and-where lines and rumours carry no prefix
        self.assertEqual(look("Who is Ulfric Stormcloak?", "Lydia"), ["Ulfric Stormcloak rules Eastmarch from Windhelm."])

    def test_without_confidence(self):
        self.assertEqual(L.without_confidence("Has heard: X is a city."), "X is a city.")
        self.assertEqual(L.without_confidence("Rumour says: X."), "X.")
        self.assertEqual(L.without_confidence("X is a city."), "X is a city.")

    def test_budget_counts_the_prefix(self):
        lines = look("Have you heard of Solitude?", "Camilla Valerius", budget=40)
        self.assertLessEqual(sum((len(l) + 3) // 4 for l in lines), 40 + len(lines))


class Selection(unittest.TestCase):
    def test_list_entries_are_fragments(self):
        self.assertTrue(L.is_fragment("Alding – A Pirate of the Blood Horkers."))
        self.assertTrue(L.is_fragment("Arnleif and Sons Trading Company – General goods"))
        self.assertFalse(L.is_fragment("Riverwood is a lumber milling town in southern Whiterun Hold."))

    def test_the_same_lead_twice_is_sent_once(self):
        cands = [(0, 1, 0.0, "1", 1, 10, "Riften is a city. It is old."), (0, 1, 0.0, "2", 2, 20, "Riften is a city. Big."),
                 (0, 2, 0.0, "3", 3, 10, "Has heard: Riften is a city. Again.")]
        sent = set()
        lines, used = L._within_budget(cands, 100, sent)
        self.assertEqual(lines, ["Riften is a city. It is old."])
        self.assertEqual(used, 10)
        self.assertEqual(sent, {1, 2, 3})  # the repeats never come back as "new"

    def test_two_names_take_turns(self):
        cands = [(0, 1, 0.0, "a1", "a1", 5, "A one."), (0, 2, 0.0, "a2", "a2", 5, "A two."),
                 (1, 1, 0.0, "b1", "b1", 5, "B one.")]
        self.assertEqual([c[6] for c in L._turns(cands)], ["A one.", "B one.", "A two."])


@unittest.skipUnless(HAS_DB, NO_DB)
class Hookup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        H.CHANNEL_DIR = self.tmp.name
        H.reset()
        os.makedirs(os.path.join(self.tmp.name, "npc"))
        self.speak("Camilla Valerius", "01347B")

    def tearDown(self):
        self.tmp.cleanup()

    def speak(self, name, base, location=None):
        npc_file = {"string": {"name": name, "ref_id": "00" + base}, "int": {}}
        if location:
            npc_file["string"]["location"] = location
        with open(os.path.join(self.tmp.name, "npc", base + ".json"), "w", encoding="utf-8") as f:
            json.dump(npc_file, f)
        with open(os.path.join(self.tmp.name, "conversation.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"player": "Player"}, "stringList": {"speakers": [base]}}, f)

    def ctx(self, *lines, place="Riverwood", wording="You are now in {}."):
        system = "# Background\nBio.\n\n# Current Scene\n" + (wording.format(place) if place else "It is noon.") + \
                 " The time is 12 in the afternoon.\n\n# Rules\nStay in character."
        messages = [{"role": "system", "content": system}]
        for i, line in enumerate(lines):
            messages.append({"role": "user" if i % 2 == 0 else "assistant", "content": line})
        return {"messages": messages}

    def test_talk_place_from_the_scene(self):
        self.assertEqual(H.talk_place(self.ctx("Hi")), "Riverwood")
        self.assertEqual(H.talk_place(self.ctx("Hi", place="The Bannered Mare", wording="The location is now {}.")),
                         "The Bannered Mare")

    def test_talk_place_falls_back_to_the_npc_file(self):
        self.assertEqual(H.talk_place(self.ctx("Hi", place=None)), "")
        self.speak("Camilla Valerius", "01347B", location="Riverwood Trader")
        self.assertEqual(H.talk_place(self.ctx("Hi", place=None)), "Riverwood Trader")

    def test_last_reply(self):
        self.assertEqual(H._last_reply(self.ctx("Hi")), "")
        self.assertEqual(H._last_reply(self.ctx("Hi", "Bleak Falls Barrow is cursed.", "Why?")), "Bleak Falls Barrow is cursed.")

    def test_jarl_here_through_the_hook(self):
        self.assertIn("Balgruuf", H.extra_user_text(self.ctx("Who's the Jarl around here?")))

    def test_follow_up_through_the_hook_and_a_new_talk_forgets(self):
        text = H.extra_user_text(self.ctx("Hi", "Bleak Falls Barrow? Nobody sensible goes up there.", "Why, what's up there?"))
        self.assertIn("dead do not rest", text)
        self.assertTrue(H._state["recent"])
        self.speak("Faendal", "01A684")  # someone else: a new talk, nothing remembered
        H.extra_user_text(self.ctx("Hello."))
        self.assertEqual(H._state["recent"], {})

    def test_only_the_name_line_through_the_hook(self):
        self.assertEqual(H.extra_user_text(self.ctx("Have you met Kleppr?")),
                         "(Camilla Valerius has only heard the name Kleppr, nothing more.)")

    def test_current_rulers(self):
        checked = {"ruler:whiterun": "Vignar Gray-Mane", "ruler_was:whiterun": "Balgruuf the Greater", "ruler:x": " ",
                   "dead:013BBD": 1}
        self.assertEqual(H.current_rulers(checked), {"Whiterun Hold": {"ruler": "Vignar Gray-Mane",
                                                                       "was": "Balgruuf the Greater"}})
        self.assertEqual(H.current_rulers({}), {})


def tearDownModule():
    L.reset()


if __name__ == "__main__":
    unittest.main()
