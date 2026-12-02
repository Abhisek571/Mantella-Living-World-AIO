"""The Knowledge extension's hooks into Mantella: system parts (common knowledge, identity, never-inside lines) and
per-reply lore lines, for the speakers in the game's conversation file."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

import lw_knowledge  # noqa: E402
from lw_knowledge import hookup as H  # noqa: E402
from lw_knowledge import knows as N  # noqa: E402
from lw_knowledge import lore as L  # noqa: E402

# data/lore.sqlite is a build output (tools/build_lore.py, git-ignored): the lore and secret tests need it
HAS_DB = os.path.exists(L.default_db_path())
NO_DB = "data/lore.sqlite not built (tools/build_lore.py)"


class FakeApi:
    def __init__(self):
        self.hooks = {}

    def on(self, hook, fn):
        self.hooks.setdefault(hook, []).append(fn)


def conversation(tmp, speakers):
    os.makedirs(os.path.join(tmp, "npc"), exist_ok=True)
    for name, base in speakers:
        with open(os.path.join(tmp, "npc", base + ".json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"name": name, "ref_id": "00" + base}, "int": {}}, f)
    with open(os.path.join(tmp, "conversation.json"), "w", encoding="utf-8") as f:
        json.dump({"string": {"player": "Player"}, "stringList": {"speakers": [b for _, b in speakers]}}, f)


def user(text):
    return {"messages": [{"role": "system", "content": "x"}, {"role": "user", "content": text}]}


class Hookup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        H.CHANNEL_DIR = self.tmp.name
        H.reset()

    def tearDown(self):
        self.tmp.cleanup()

    def test_register_adds_both_hooks(self):
        api = FakeApi()
        lw_knowledge.register(api)
        self.assertEqual(sorted(api.hooks), ["extra_user_text", "mic_prompt", "system_parts", "ui_page"])

    def test_with_the_hub_world_knowledge_is_a_page_of_its_living_world_tab(self):
        import types
        pages = []
        hub_tab = types.ModuleType("living_world.ui_tab")
        hub_tab.add_page = lambda name, build: pages.append((name, build))
        sys.modules["living_world.ui_tab"] = hub_tab
        try:
            api = FakeApi()
            lw_knowledge.register(api)
        finally:
            del sys.modules["living_world.ui_tab"]
        self.assertEqual([n for n, _ in pages], ["World Knowledge"])
        self.assertNotIn("ui_page", api.hooks)
        self.assertNotIn("ui_tab", api.hooks)

    def test_an_older_hub_without_pages_keeps_the_own_tab(self):
        import types
        sys.modules["living_world.ui_tab"] = types.ModuleType("living_world.ui_tab")
        try:
            api = FakeApi()
            lw_knowledge.register(api)
        finally:
            del sys.modules["living_world.ui_tab"]
        self.assertIn("ui_page", api.hooks)

    def test_system_parts_add_common_knowledge_and_identity(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        hub = {"prompt_rules": "r", "background": "Camilla is an Imperial.", "__order__": ["prompt_rules", "background"],
               "__breakpoints_after__": [["background", "identity", "knows"], "respond"]}
        parts = H.system_parts(dict(hub), {})
        self.assertIn("common_knowledge", parts)
        self.assertIn("identity", parts)
        # the Hub owns the order and the cache points; Knowledge only adds its parts
        self.assertEqual(parts["__order__"], hub["__order__"])
        self.assertEqual(parts["__breakpoints_after__"], hub["__breakpoints_after__"])
        self.assertNotIn("__breakpoint_after__", parts)
        self.assertIn("Camilla Valerius", parts["identity"])
        self.assertIn("never been inside Bleak Falls Barrow", parts["identity"])

    def test_secret_counts_the_live_speakers_and_first_reply_keeps_the_block(self):
        # conversation.json still names the last one-on-one talk; the exe already answers for two
        conversation(self.tmp.name, [("Camilla Valerius", "01347B"), ("Modded Stranger", "FE0811")])  # one profile only
        with open(os.path.join(self.tmp.name, "conversation.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"player": "Player"}, "stringList": {"speakers": ["01347B"]}}, f)
        seen = []
        def fake_block(name, base_id, states, db_path=None, speakers=1, dead=None):
            seen.append(speakers)
            return f"What {name} knows:\n- Thieves took the claw."
        old_block, old_exe = H.N.knows_block, H.exe_speaker_ids
        H.N.knows_block, H.exe_speaker_ids = fake_block, lambda: ["01347B", "FE0811"]
        try:
            H.system_parts({"background": "Bio."}, {})
            H.extra_user_text(user("Hello."))  # the talk's first reply
        finally:
            H.N.knows_block, H.exe_speaker_ids = old_block, old_exe
        self.assertEqual(seen, [2])
        self.assertIn("Thieves took the claw", H._state["knows"])

    def test_knows_part_uses_quest_state_from_world(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        with open(os.path.join(self.tmp.name, "world.json"), "w", encoding="utf-8") as f:
            json.dump({"quest_state": {"MS13": 1}, "quests": {"MS13": 10}}, f)
        seen = {}
        def fake_block(name, base_id, states, db_path=None, speakers=1, dead=None):
            seen.update(name=name, base_id=base_id, states=states)
            return f"What {name} knows:\n- Thieves took the claw."
        old = H.N.knows_block
        H.N.knows_block = fake_block
        try:
            parts = H.system_parts({"background": "Bio."}, {})
        finally:
            H.N.knows_block = old
        self.assertIn("Thieves took the claw", parts.get("knows", ""))
        self.assertEqual(seen["states"], {"MS13": 1})
        self.assertEqual(seen["base_id"], "01347B")

    def test_bio_quest_stage_lines_dropped_when_block_exists(self):
        bio = ("# Background\nCamilla is an Imperial.\nWhen flirting: “You’re a strapping young man!”\n"
               "If the golden claw has been returned: \"It means so much to us!\"\n"
               "After you finish The Golden Claw: \"Thanks.\"\nRegarding the bandits: \"Mad, hiding out there.\"")
        self.assertEqual(H.strip_stage_lines(bio),
                         "# Background\nCamilla is an Imperial.\nWhen flirting: “You’re a strapping young man!”\n"
                         "Regarding the bandits: \"Mad, hiding out there.\"")

    def test_ore_job_names_a_mine(self):
        conversation(self.tmp.name, [("Alvor", "013475")])
        path = os.path.join(self.tmp.name, "npc", "013475.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["string"]["job"] = "You need Iron Ore brought to you; you posted a notice on the job board for it."
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        parts = H.system_parts({"background": "Bio."}, {})
        self.assertIn("Iron Ore", parts["identity"])
        self.assertIn("knows where Iron Ore is mined", parts["identity"])

    def test_character_if_lines_kept(self):
        bio = "If asked about her past: \"I'd rather not.\"\nIf the golden claw has been returned: \"Thanks.\""
        self.assertEqual(H.strip_stage_lines(bio), "If asked about her past: \"I'd rather not.\"")

    def test_job_goes_to_its_own_speaker(self):
        # a mod NPC without a profile first in the group must not shift Alvor's job onto someone else
        conversation(self.tmp.name, [("Modded Stranger", "FE0811"), ("Alvor", "013475")])
        path = os.path.join(self.tmp.name, "npc", "013475.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["string"]["job"] = "You need Iron Ore brought to you."
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        hints = H.gather_hints(H.speaker_profiles())
        self.assertTrue(all(h.startswith("Alvor ") for h in hints) and hints, hints)

    def test_lore_sent_again_in_a_new_talk(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        first = H.extra_user_text(user("What do you know about Bleak Falls Barrow?"))
        H.extra_user_text({"messages": [{"role": "system", "content": "x"}, {"role": "user", "content": "Hello."},
                                        {"role": "assistant", "content": "Hi."}, {"role": "user", "content": "Bye."}]})
        again = H.extra_user_text(user("What do you know about Bleak Falls Barrow?"))  # a new talk: fewer messages
        self.assertEqual(first, again)

    def test_non_utf8_npc_file_read(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        with open(os.path.join(self.tmp.name, "npc", "01347B.json"), "wb") as f:
            f.write('{"string": {"name": "Camilla Valerius", "note": "café"}}'.encode("cp1252"))
        self.assertTrue(H.speaker_profiles())

    def test_knowledge_mode_off_and_profiles_only(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        settings = os.path.join(self.tmp.name, "settings.json")
        old = H.HUB_SETTINGS
        H.HUB_SETTINGS = settings
        try:
            with open(settings, "w", encoding="utf-8") as f:
                json.dump({"knowledge_mode": "off"}, f)
            self.assertEqual(H.system_parts({"background": "Bio."}, {}), {"background": "Bio."})
            self.assertEqual(H.extra_user_text(user("Tell me about Bleak Falls Barrow.")), "")
            with open(settings, "w", encoding="utf-8") as f:
                json.dump({"knowledge_mode": "profiles"}, f)
            self.assertIn("identity", H.system_parts({"background": "Bio."}, {}))
            self.assertEqual(H.extra_user_text(user("Tell me about Bleak Falls Barrow.")), "")
        finally:
            H.HUB_SETTINGS = old

    def test_no_world_means_no_quest_states(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        self.assertIsNone(H.quest_states())

    def test_identity_line_under_40_tokens(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        first = H.identity_lines([H.speaker_profiles()[0]]).splitlines()[0]
        self.assertLessEqual((len(first) + 3) // 4, 40, first)

    def test_never_inside_only_for_tied_places(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        text = H.identity_lines(H.speaker_profiles())
        made = H.identity_text(H.speaker_profiles()[0])
        self.assertEqual(H.identity_lines([dict(H.speaker_profiles()[0], lines=made)]), H.identity_lines([H.speaker_profiles()[0]]))
        self.assertEqual(H.identity_lines([{'name': 'X', 'lines': 'Identity: X is ready-made.'}]), 'Identity: X is ready-made.')
        self.assertNotIn("never been inside Riverwood Trader", text)

    def test_bio_fixes_for_speakers_only(self):
        wrong = 'Aventus Avenicci: Her father.'
        H._bio_fixes['list'] = [{'name': 'Adrianne Avenicci', 'find': wrong, 'replace': 'Proventus Avenicci: Her father.'},
                                {'name': 'Lydia', 'find': 'the player absorbed its soul.', 'replace': ''}]
        try:
            self.assertEqual(H.fix_bios(wrong, {'Adrianne Avenicci'}), 'Proventus Avenicci: Her father.')
            self.assertEqual(H.fix_bios(wrong, {'Lydia'}), wrong)
            self.assertEqual(H.fix_bios('Then the player absorbed its soul.', {'Lydia'}), 'Then ')
        finally:
            H._bio_fixes['list'] = None

    def test_shipped_bio_fixes_load(self):
        H._bio_fixes['list'] = None
        H.fix_bios('', set())
        self.assertGreaterEqual(len(H._bio_fixes['list']), 10)

    def test_no_speakers_changes_nothing(self):
        parts = {"mantella": "You are someone.", "__breakpoint_after__": "mantella"}
        self.assertEqual(H.system_parts(dict(parts), {}), parts)
        self.assertEqual(H.extra_user_text(user("Tell me about Bleak Falls Barrow.")), "")

    def test_npc_without_profile_still_hears_dragonborn_news(self):
        # the Hub leaves Dragonborn news to Knowledge when Knowledge is on
        conversation(self.tmp.name, [("Modded Wanderer Xyz", "ABC123")])
        self.assertEqual(H.speaker_profiles(), [])
        parts = {"background": "Bio."}
        self.assertEqual(H.system_parts(dict(parts), {}), parts)  # before Dragon Rising: nothing to tell
        with open(os.path.join(self.tmp.name, "world.json"), "w", encoding="utf-8") as f:
            json.dump({"quest_state": {"MQ104": 2, "MQ105": 1}}, f)
        out = H.system_parts(dict(parts), {})
        self.assertEqual(out["background"], "Bio.")
        self.assertIn("Greybeards' summons", out["identity"])
        self.assertNotIn("Player", out["identity"])  # far wording: nobody knows who

    def hub_who(self, base, ints=None, lists=None, **strings):
        """Adds what the Integration Hub writes about who the NPC is to their npc file (every field, empty when
        unknown)."""
        path = os.path.join(self.tmp.name, "npc", base + ".json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["string"].update({"hold": "", "home": "", "home_town": "", "race": "", "work": ""}, **strings)
        data["int"].update({"guard": 0, "follower": 0, "minor": 0}, **(ints or {}))
        data["stringList"] = {"groups": lists or []}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_modded_npc_gets_a_profile_from_game_data(self):
        conversation(self.tmp.name, [("Hroki Modded", "80F124")])
        self.hub_who("80F124", hold="Whiterun", home="Riverwood", home_town="Riverwood", race="Nord", work="blacksmith")
        [profile] = H.speaker_profiles()
        self.assertEqual((profile["home"], profile["hold"], profile["profession"]), ("Riverwood", "Whiterun Hold", "blacksmith"))
        out = H.system_parts({"background": "Bio."}, {})
        self.assertIn("Identity: Hroki Modded is a blacksmith in Riverwood, Whiterun Hold; rarely leaves Riverwood.",
                      out["identity"])
        self.assertIn("common_knowledge", out)
        self.assertNotIn("knows", out)

    def test_modded_npc_without_home_gets_no_identity_line(self):
        conversation(self.tmp.name, [("Far Lands Follower", "80F125")])
        self.hub_who("80F125", race="Wood Elf", ints={"follower": 1})
        self.assertEqual(len(H.speaker_profiles()), 1)
        out = H.system_parts({"background": "Bio."}, {})
        self.assertNotIn("Far Lands Follower", out.get("identity", ""))
        self.assertIn("common_knowledge", out)

    def test_older_hub_file_still_gives_no_profile(self):
        conversation(self.tmp.name, [("Hroki Modded", "80F124")])  # name and ref id only
        self.assertEqual(H.speaker_profiles(), [])

    def test_levels_get_the_npc_file_for_a_modded_npc(self):
        # a modded guard with no Knowledge profile: the Hub works their levels out from the npc file (class, guard flag)
        conversation(self.tmp.name, [("Modded Guard", "80F126")])
        self.hub_who("80F126", hold="Whiterun", race="Nord", ints={"guard": 1}, **{"class": "Guard"})
        with mock.patch.object(H.LV, "for_npc", return_value=None) as for_npc:
            H.speaker_levels("80F126", None, "Modded Guard")
        npc = for_npc.call_args.args[5]
        self.assertEqual((npc.get("class"), npc.get("guard"), npc.get("hold")), ("Guard", 1, "Whiterun"))

    @unittest.skipUnless(HAS_DB, NO_DB)
    def test_namesake_with_game_data_gets_no_knowledge_secret_or_wiki_self(self):
        # a mod's "Astrid" now gets a profile from her game data, but never vanilla Astrid's knows lines or secret
        conversation(self.tmp.name, [("Astrid", "80F123")])
        self.hub_who("80F123", hold="Falkreath", home_town="Falkreath", race="Nord")
        [profile] = H.speaker_profiles()
        self.assertTrue(lw_knowledge.knowledge.is_game_built(profile))
        parts = H.system_parts({"background": "Bio."}, {})
        self.assertNotIn("knows", parts)
        self.assertNotIn("Secret", parts.get("identity", ""))

    def write_visits(self, base, places, player="Player"):
        with open(os.path.join(self.tmp.name, "knowledge_checked.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"player": player}, "stringList": {"visited:" + base: places}}, f)

    def test_places_been_with_the_player_are_no_longer_never_been_inside(self):
        conversation(self.tmp.name, [("Abigail", "0AB806")])
        self.assertIn("never been inside Bleak Falls Barrow", H.system_parts({"background": "Bio."}, {})["identity"])
        self.write_visits("0AB806", ["Bleak Falls Barrow"])
        H.reset()
        out = H.system_parts({"background": "Bio."}, {})
        self.assertIn("Identity: Abigail", out["identity"])
        self.assertNotIn("never been inside", out["identity"])
        self.assertIn({"place": "Bleak Falls Barrow", "level": 5, "inside": True}, H.speaker_profiles()[0]["ties"])

    def test_visits_of_another_character_are_ignored(self):
        conversation(self.tmp.name, [("Abigail", "0AB806")])
        self.write_visits("0AB806", ["Bleak Falls Barrow"], player="Someone Else")
        self.assertEqual(H.visited("0AB806"), [])
        self.assertIn("never been inside Bleak Falls Barrow", H.system_parts({"background": "Bio."}, {})["identity"])

    def test_visits_reach_a_profile_built_from_game_data(self):
        conversation(self.tmp.name, [("Hroki Modded", "80F124")])
        self.hub_who("80F124", hold="Whiterun", home_town="Riverwood", race="Nord", ints={"follower": 1})
        self.write_visits("80F124", ["Bleak Falls Barrow"])
        [profile] = H.speaker_profiles()
        self.assertEqual(lw_knowledge.knowledge.place_level(profile, "Bleak Falls Barrow"), 5)

    def write_rulers(self, rulers, player="Player", today=40):
        data = {"string": {"player": player}, "int": {"day": today}}
        for hold, (ruler, was, day) in rulers.items():
            data["string"].update({"ruler:" + hold: ruler, "ruler_was:" + hold: was})
            data["int"]["ruler_day:" + hold] = day
        with open(os.path.join(self.tmp.name, "knowledge_checked.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_a_hold_that_changed_hands_names_its_new_jarl(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        self.write_rulers({"Whiterun Hold": ("Vignar Gray-Mane", "Balgruuf the Greater", 35),
                           "Eastmarch": ("Brunwulf Free-Winter", "Ulfric Stormcloak", -1)})
        text = H.system_parts({"background": "Bio."}, {})["common_knowledge"]
        self.assertIn("Jarl of Whiterun Hold now: Vignar Gray-Mane, in place of Balgruuf the Greater; the hold changed "
                      "hands 5 days ago.", text)
        self.assertIn("Jarl of Eastmarch now: Brunwulf Free-Winter, in place of Ulfric Stormcloak.", text)  # day unknown

    def test_no_ruler_lines_while_every_hold_has_its_jarl_or_for_another_character(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        self.assertNotIn("Jarl of", H.system_parts({"background": "Bio."}, {})["common_knowledge"])
        self.write_rulers({"Whiterun Hold": ("Vignar Gray-Mane", "Balgruuf the Greater", 35)}, player="Someone Else")
        self.assertNotIn("Jarl of", H.system_parts({"background": "Bio."}, {})["common_knowledge"])

    def test_high_king_or_queen_after_the_war(self):
        self.assertIn("High Queen", H.common_knowledge({"CWFinale": 2, "war_side": "Legion"}))
        self.assertIn("High King", H.common_knowledge({"CWFinale": 2, "war_side": "Stormcloaks"}))
        self.assertNotIn("High Queen at", H.common_knowledge(None))

    def test_skills_and_spells_line_for_the_speaker(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        with open(os.path.join(self.tmp.name, "knowledge_checked.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"player": "Player"},
                       "stringList": {"skills:01347B": ["Speech", "Alchemy"], "skills:0A1B2C": ["Sneak"]}}, f)
        identity = H.system_parts({"background": "Bio."}, {})["identity"]
        self.assertIn("Camilla Valerius is best at Speech and Alchemy, and knows no spells.", identity)
        self.assertNotIn("Sneak", identity)  # another NPC's list

    @unittest.skipUnless(HAS_DB, NO_DB)
    def test_lines_naming_someone_dead_are_left_out(self):
        conversation(self.tmp.name, [("Hulda", "013BA3")])
        self.assertIn("Saadia", H.system_parts({"background": "Bio."}, {}).get("knows", ""))
        with open(os.path.join(self.tmp.name, "knowledge_checked.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"player": "Player"}, "int": {"dead:013BA2": 1, "dead:01A670": 0}}, f)
        H.reset()
        knows = H.system_parts({"background": "Bio."}, {}).get("knows", "")
        self.assertNotIn("Saadia", knows)
        self.assertIn("Ysolda", knows)  # the other lines stay
        self.assertEqual(H.dead_people(), {"013ba2"})

    def write_world(self, data, day=None, player="Player"):
        with open(os.path.join(self.tmp.name, "world.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        path = os.path.join(self.tmp.name, "conversation.json")
        with open(path, encoding="utf-8") as f:
            conv = json.load(f)
        conv["string"]["player"] = player
        if day is not None:
            conv["int"] = {"day": day}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(conv, f)

    def test_stale_world_file_is_ignored(self):
        # SS-2: right after a load World still holds another character's or a later save's state
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        world = {"quest_state": {"MQ104": 2}, "player": "Player", "day": 10.6}
        self.write_world(world, day=10)
        self.assertEqual(H.quest_states(), {"MQ104": 2})
        self.write_world(dict(world, loading=1), day=10)
        self.assertIsNone(H.quest_states())
        self.write_world(dict(world, player="Other Hero"), day=10)
        self.assertIsNone(H.quest_states())
        self.write_world(world, day=9)
        self.assertIsNone(H.quest_states())
        self.assertEqual(H.world(), {})

    def test_war_side_and_war_end_in_common_knowledge(self):
        # FAC-4: the civil war line follows how the war ended
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        self.write_world({"quest_state": {"CWFinale": 1}, "war_side": "Legion", "player": "Player"})
        self.assertEqual(H.quest_states(), {"CWFinale": 1, "war_side": "Legion"})
        text = H.common_knowledge(H.quest_states())
        self.assertIn("fight the Empire's Legion", text)
        self.assertNotIn("War on:", text)
        self.assertNotIn("civil war is over", text)
        legion = H.common_knowledge({"CWFinale": 2, "war_side": "Legion"})
        self.assertIn("the Legion under General Tullius won", legion)
        self.assertNotIn("fight the Empire's Legion", legion)
        self.assertNotIn("rebels won", legion)
        rebels = H.common_knowledge({"CWFinale": 2, "war_side": "Stormcloaks"})
        self.assertIn("rebels won", rebels)
        self.assertNotIn("War over", rebels)
        self.assertIn("fight the Empire's Legion", H.common_knowledge(None))

    def test_lore_budget_capped(self):
        # SCH-13: lore is sent again on every reply
        settings = os.path.join(self.tmp.name, "settings.json")
        old = H.HUB_SETTINGS
        H.HUB_SETTINGS = settings
        try:
            for value, want in ((5000, H.MAX_LORE_BUDGET), (10, H.MIN_LORE_BUDGET), (200, 200), (0, H.DEFAULT_LORE_BUDGET),
                                (True, H.DEFAULT_LORE_BUDGET)):
                with open(settings, "w", encoding="utf-8") as f:
                    json.dump({"lore_budget": value}, f)
                self.assertEqual(H.lore_budget(), want, value)
        finally:
            H.HUB_SETTINGS = old

    @unittest.skipUnless(HAS_DB, NO_DB)
    def test_group_talk_marks_secrets(self):
        # FAC-6: with two NPCs in the talk, the secret says the others must not hear it
        conversation(self.tmp.name, [("Camilla Valerius", "01347B"), ("Serana", "002B6C")])
        parts = H.system_parts({"background": "Bio."}, {})
        self.assertIn("Secret only Serana knows; never said in front of the others here", parts.get("knows", ""))
        conversation(self.tmp.name, [("Serana", "002B6C")])
        parts = H.system_parts({"background": "Bio."}, {})
        self.assertIn("- Secret: ", parts.get("knows", ""))

    @unittest.skipUnless(HAS_DB, NO_DB)
    def test_lore_line_for_a_named_place(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        text = H.extra_user_text(user("What do you know about Bleak Falls Barrow?"))
        self.assertTrue(text.startswith("(What Camilla Valerius knows about this:"), text)
        self.assertLessEqual((len(text) + 3) // 4, H.lore_budget() + 30)

    def test_no_trigger_no_lore(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        self.assertEqual(H.extra_user_text(user("Nice weather today.")), "")

    @unittest.skipUnless(HAS_DB, NO_DB)
    def test_same_fact_not_repeated_in_one_talk(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        first = H.extra_user_text(user("What do you know about Bleak Falls Barrow?"))
        second = H.extra_user_text(user("And Bleak Falls Barrow again?"))
        self.assertTrue(first)
        self.assertNotEqual(first, second)

    def test_events_in_parentheses_ignored(self):
        conversation(self.tmp.name, [("Camilla Valerius", "01347B")])
        self.assertEqual(H.extra_user_text(user("(Player walked past Bleak Falls Barrow.) Hello.")), "")

    # production call shape: the Hub's 6-digit base id with the npc file's name, no race
    @unittest.skipUnless(HAS_DB, NO_DB)
    def test_namesake_mod_npc_gets_no_profile_or_secret(self):
        # KNOW-1: a mod's "Astrid" (another base record) never gets vanilla Astrid's profile, knowledge or secret
        conversation(self.tmp.name, [("Astrid", "80F123")])
        self.assertEqual(H.speaker_profiles(), [])
        parts = H.system_parts({"background": "Bio."}, {})
        self.assertNotIn("knows", parts)
        self.assertNotIn("Astrid", parts.get("identity", ""))
        H.reset()
        conversation(self.tmp.name, [("Astrid", "01BDB4")])
        self.assertIn("Secret", H.system_parts({"background": "Bio."}, {}).get("knows", ""))

    def test_light_plugin_profile_matches_the_hub_id(self):
        # KNOW-6: Mantella keeps 3 digits of a light plugin's id ("806"); the Hub sends 6 ("0AB806")
        conversation(self.tmp.name, [("Abigail", "0AB806")])
        self.assertEqual([p.get("base_id") for p in H.speaker_profiles()], ["806"])

    def test_leading_zero_id_matches(self):
        conversation(self.tmp.name, [("Agent Sanyon", "0978AA")])
        self.assertEqual([p.get("base_id") for p in H.speaker_profiles()], ["978AA"])
        self.assertTrue(H.K.same_base("1BDB4", "01BDB4"))
        self.assertTrue(H.K.same_base("806", "FE0AB806"))
        self.assertFalse(H.K.same_base("01BDB4", "80F123"))
        self.assertFalse(H.K.same_base("", "01BDB4"))

    @unittest.skipUnless(HAS_DB, NO_DB)
    def test_each_speaker_gets_their_own_lore(self):
        # KNOW-4: the second NPC is not left with the first one's leftovers
        conversation(self.tmp.name, [("Camilla Valerius", "01347B"), ("Alvor", "013475")])
        text = H.extra_user_text(user("What do you know about Bleak Falls Barrow?"))
        self.assertIn("What Camilla Valerius knows about this: Bleak Falls Barrow", text)
        self.assertIn("What Alvor knows about this: Bleak Falls Barrow", text)

    def test_game_keys_read_without_case(self):
        # Papyrus' string table can hand back "Name", "Player", "Speakers", "Day" (A04): read like the Hub does
        os.makedirs(os.path.join(self.tmp.name, "npc"), exist_ok=True)
        with open(os.path.join(self.tmp.name, "npc", "01347B.json"), "w", encoding="utf-8") as f:
            json.dump({"String": {"Name": "Camilla Valerius", "Job": "iron ore"}, "int": {}}, f)
        with open(os.path.join(self.tmp.name, "conversation.json"), "w", encoding="utf-8") as f:
            json.dump({"string": {"Player": "Hero"}, "int": {"Day": 3}, "stringList": {"Speakers": ["01347B"]}}, f)
        with open(os.path.join(self.tmp.name, "world.json"), "w", encoding="utf-8") as f:
            json.dump({"player": "Someone Else", "day": 2, "quest_state": {"MQ101": 1}}, f)
        self.assertEqual(H.speaker_ids(), ["01347B"])
        self.assertEqual([p.get("name") for p in H.speaker_profiles()], ["Camilla Valerius"])
        self.assertEqual(H.world(), {}, "another character's world.json must be left out even when the key reads 'Player'")
        with open(os.path.join(self.tmp.name, "world.json"), "w", encoding="utf-8") as f:
            json.dump({"player": "Hero", "day": 5, "quest_state": {"MQ101": 1}}, f)
        self.assertEqual(H.world(), {}, "a world.json from a later day ('Day' 3 today) must be left out")
        self.assertEqual([v["name"] for v in H.world_speakers()], ["Camilla Valerius"])
        parts = H.system_parts({"background": ""}, {})
        self.assertIn("Camilla Valerius", parts.get("identity", ""))


class Helpers(unittest.TestCase):
    def test_skills_text(self):
        cases = [(["Smithing", "Archery"], [], "Hroki is best at Smithing and Archery, and knows no spells."),
                 (["Destruction", "Alteration"], ["Fireball", "Ice Spike", "Flames"],
                  "Hroki is best at Destruction and Alteration, and casts Fireball, Ice Spike and Flames."),
                 (["Restoration"], [], "Hroki is best at Restoration."),  # leveled spells unread: never "no spells"
                 ([], ["Healing"], "Hroki casts Healing."),
                 ([], [], "Hroki knows no spells."),
                 (None, ["Healing"], "")]  # the game side has not looked
        for skills, spells, want in cases:
            self.assertEqual(H.skills_text("Hroki", skills, spells), want, (skills, spells))

    def test_days_ago(self):
        cases = {(40, 40): "today", (39, 40): "yesterday", (35, 40): "5 days ago", (5, 40): "", (-1, 40): "",
                 (41, 40): "", (None, 40): "", (35, None): "", (True, 40): ""}
        for (day, today), want in cases.items():
            self.assertEqual(H._days_ago(day, today), want, (day, today))

    def test_ruler_lines_skip_empty_and_other_keys(self):
        lines = H.ruler_lines({"ruler:the rift": "Maven Black-Briar", "ruler:the pale": " ", "ruler_was:the rift": "",
                               "factions:01347b": ["x"], "day": 3})
        self.assertEqual(lines, ["Jarl of The Rift now: Maven Black-Briar."])

    def test_base_ids(self):
        for good in ("01347B", "806", "FE000801", "abcdef"):
            self.assertTrue(H._is_base_id(good), good)
        for bad in ("", "01347G", "123456789", " 01347B", None, 1347, ["01347B"]):
            self.assertFalse(H._is_base_id(bad), bad)

    def test_read_gives_only_objects(self):
        with tempfile.TemporaryDirectory() as folder:
            def read(content):
                path = os.path.join(folder, "f.json")
                with open(path, "wb") as f:
                    f.write(content)
                return H._read(path)
            self.assertEqual(read(b'{"a": 1}'), {"a": 1})
            self.assertEqual(read(b'\xef\xbb\xbf{"a": 1}'), {"a": 1})  # a byte order mark
            self.assertEqual(read('{"n": "café"}'.encode("cp1252")), {"n": "café"})  # the game's codepage
            self.assertEqual(read(b"[1, 2]"), {})
            self.assertEqual(read(b"{broken"), {})
            self.assertEqual(read(b"[" * 100000), {})  # too deep to parse
            self.assertEqual(H._read(os.path.join(folder, "missing.json")), {})


def tearDownModule():
    # the hooks cache read-only connections to data/lore.sqlite for the whole server run; close them here
    L.reset()
    N.reset()


if __name__ == "__main__":
    unittest.main()
