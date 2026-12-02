"""Knowledge levels as a filter (server/lw_knowledge/levels.py): tags, the rule, lore depth, common knowledge, packs,
the shipped data's tags and the tagging tool. The Integration Hub's awareness module is stood in for."""
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "server"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lw_knowledge import hookup as H  # noqa: E402
from lw_knowledge import levels as LV  # noqa: E402
from lw_knowledge import lore as L  # noqa: E402
from lw_knowledge import world_knowledge as WK  # noqa: E402
import tag_knowledge as T  # noqa: E402
from test_lore import CAMILLA  # noqa: E402
from test_lore_build import build_fixture_db  # noqa: E402

PACKS = os.path.join(ROOT, "SKSE", "Plugins", "MantellaSoftware", "data", "living_world", "knowledge_packs")
NO_GAME = {'stages': {}, 'done': {}, 'globals': {}, 'factions': {}}


def levels(area=3, topic=3, source='auto', **named):
    """Levels with every area and topic at the given numbers, single ones changed by name."""
    out = {'template': 'default', 'source': source, 'areas': {a: area for a in LV.AREAS},
           'topics': {t: topic for t in LV.TOPICS}}
    for name, value in named.items():
        out['areas' if name in LV.AREAS else 'topics'][name] = value
    return out


class Tags(unittest.TestCase):
    def test_valid_tags(self):
        self.assertEqual(LV.tags('Skyrim', 'ANCIENT', 4), {'area': 'skyrim', 'topic': 'ancient', 'depth': 4})
        self.assertEqual(LV.tags(None, 'magic', 1), {'area': None, 'topic': 'magic', 'depth': 1})

    def test_unusable_tags_are_none(self):
        for args in (('skyrim', 'magic', None), ('skyrim', 'magic', 0), ('skyrim', 'magic', 6),
                     ('skyrim', 'magic', True), ('skyrim', 'magic', '3'), ('mars', 'cooking', 2), (None, None, 2)):
            self.assertIsNone(LV.tags(*args), args)

    def test_unknown_word_dropped_known_kept(self):
        self.assertEqual(LV.tags('mars', 'magic', 2), {'area': None, 'topic': 'magic', 'depth': 2})

    def test_line_tag_round_trip(self):
        for found in ({'area': 'skyrim', 'topic': 'politics', 'depth': 2}, {'area': 'hold', 'topic': None, 'depth': 1},
                      {'area': None, 'topic': 'ancient', 'depth': 5}):
            self.assertEqual(LV.split_line(LV.line_tag(found) + 'Text here.'), (found, 'Text here.'))

    def test_untagged_line_unchanged(self):
        for line in ('Plain line.', '[not a tag] text', '# header', ''):
            self.assertEqual(LV.split_line(line), (None, line))


class Rule(unittest.TestCase):
    def test_above_level_dropped_at_or_below_kept(self):
        tag = LV.tags('skyrim', 'ancient', 3)
        self.assertFalse(LV.fits(tag, levels(ancient=2)))
        self.assertTrue(LV.fits(tag, levels(ancient=3)))
        self.assertTrue(LV.fits(tag, levels(ancient=5)))

    def test_area_and_topic_both_needed(self):
        tag = LV.tags('tamriel', 'politics', 3)
        self.assertFalse(LV.fits(tag, levels(tamriel=1, politics=5)))
        self.assertFalse(LV.fits(tag, levels(tamriel=5, politics=1)))
        self.assertTrue(LV.fits(tag, levels(tamriel=3, politics=3)))

    def test_local_news_goes_by_village_not_tamriel(self):
        tag = LV.tags('village', None, 3)
        self.assertTrue(LV.fits(tag, levels(village=3, tamriel=1)))
        self.assertFalse(LV.fits(tag, levels(village=2, tamriel=5)))

    def test_untagged_or_no_levels_kept(self):
        self.assertTrue(LV.fits(None, levels(1, 1)))
        self.assertTrue(LV.fits(LV.tags('skyrim', 'magic', 5), None))
        self.assertTrue(LV.fits_anyone(LV.tags('skyrim', 'magic', 5), []))
        self.assertTrue(LV.fits_anyone(LV.tags('skyrim', 'magic', 5), [None]))

    def test_shared_prompt_keeps_what_anyone_knows(self):
        tag = LV.tags('skyrim', 'magic', 4)
        self.assertFalse(LV.fits_anyone(tag, [levels(4, magic=1), levels(4, magic=2)]))
        self.assertTrue(LV.fits_anyone(tag, [levels(4, magic=1), levels(4, magic=4)]))


class LoreLevel(unittest.TestCase):
    def test_topic_and_creature_tags(self):
        self.assertEqual(LV.lore_tags({'kind': 'creature', 'title': 'Alduin'}, {}), (None, 'ancient'))
        self.assertEqual(LV.lore_tags({'kind': 'creature', 'title': 'Dremora Lord'}, {}), (None, 'daedra'))
        self.assertEqual(LV.lore_tags({'kind': 'creature', 'title': 'Sabre Cat'}, {}), (None, 'wilds'))
        self.assertEqual(LV.lore_tags({'kind': 'topic', 'topic': 'thalmor'}, {}), (None, 'politics'))
        self.assertEqual(LV.lore_tags({'kind': 'npc', 'title': 'Hulda'}, {}), (None, None))

    def test_place_area_from_home_and_hold(self):
        me = {'home': 'Riverwood', 'hold': 'Whiterun Hold'}
        self.assertEqual(LV.lore_tags({'kind': 'place', 'title': 'Riverwood', 'hold': 'Whiterun Hold'}, me)[0], 'village')
        self.assertEqual(LV.lore_tags({'kind': 'place', 'title': 'Whiterun', 'hold': 'Whiterun Hold'}, me)[0], 'hold')
        self.assertEqual(LV.lore_tags({'kind': 'place', 'title': 'Markarth', 'hold': 'The Reach'}, me)[0], 'skyrim')

    def test_topic_goes_by_the_topic_level(self):
        dragon = {'kind': 'creature', 'title': 'Alduin'}
        self.assertEqual(LV.lore_level(2, dragon, {}, levels(ancient=1)), 1)
        self.assertEqual(LV.lore_level(2, dragon, {}, levels(ancient=5)), 5)
        self.assertEqual(LV.lore_level(2, dragon, {}, None), 2)

    def test_place_capped_and_user_never_opens_inside(self):
        place = {'kind': 'place', 'title': 'Markarth', 'hold': 'The Reach'}
        self.assertEqual(LV.lore_level(3, place, {}, levels(skyrim=1)), 1)
        self.assertEqual(LV.lore_level(2, place, {}, levels(skyrim=5)), 2)  # automatic levels only lower
        self.assertEqual(LV.lore_level(2, place, {}, levels(skyrim=5, source='user')), 4)
        self.assertEqual(LV.lore_level(5, place, {}, levels(skyrim=5, source='user')), 5)  # a first-hand tie


class LoreLookup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db, _ = build_fixture_db(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        L.reset()
        cls.tmp.cleanup()

    def look(self, text, profile, npc_levels):
        return " ".join(L.lookup(text, profile, 300, db_path=self.db, npc_levels=npc_levels))

    def test_dragon_lore_needs_ancient_level(self):
        self.assertIn("black dragon", self.look("Who is Alduin?", CAMILLA, None))
        # a name heard, nothing more: one line says so instead of the lore
        self.assertEqual(self.look("Who is Alduin?", CAMILLA, levels(ancient=1)),
                         "Camilla Valerius has only heard the name Alduin, nothing more.")
        self.assertIn("black dragon", self.look("Who is Alduin?", CAMILLA, levels(ancient=5, source='user')))

    def test_secrets_ignore_levels(self):
        esbern = dict(CAMILLA, name="Esbern")
        self.assertIn("raising", self.look("Who is Alduin?", esbern, levels(1, 1)))
        self.assertNotIn("raising", self.look("Who is Alduin?", CAMILLA, levels(5, 5, source='user')))


class CommonKnowledge(unittest.TestCase):
    def setUp(self):
        H._common['text'] = None

    def test_without_levels_every_line(self):
        plain = H.common_knowledge(None)
        self.assertEqual(plain, H.common_knowledge(None, []))
        self.assertIn("nine holds", plain)
        self.assertNotIn("[skyrim", plain)  # tags never reach the prompt

    def test_low_levels_drop_deeper_lines_only(self):
        child = H.common_knowledge(None, [levels(1, 1)])
        self.assertNotIn("nine holds", child)       # skyrim politics 2
        self.assertNotIn("Greybeards", child)       # skyrim 2
        self.assertIn("Civil war", child)           # skyrim politics 1
        self.assertIn("Money is the Septim", child)  # untagged
        self.assertLess(len(child), len(H.common_knowledge(None)))

    def test_group_keeps_a_line_one_speaker_knows(self):
        both = H.common_knowledge(None, [levels(1, 1), levels(3, 3)])
        self.assertEqual(both, H.common_knowledge(None))


class Packs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def pack(self, entries, source='player'):
        return WK.parse_pack({'id': 'p', 'source': source, 'entries': entries}, 'p')

    def test_entry_above_level_dropped_untagged_kept(self):
        pack = self.pack([{'id': 'deep', 'text': 'Alduin is the World-Eater of the old tales.', 'area': 'skyrim',
                           'topic': 'ancient', 'depth': 4},
                          {'id': 'plain', 'text': 'Bread is dear this winter.'}])
        state = WK.load_state(os.path.join(self.tmp.name, 'state.json'))
        farmer = WK.npc_view('1', {'name': 'Farmer'}, None, levels(2, 1))
        scholar = WK.npc_view('2', {'name': 'Scholar'}, None, levels(4, 5))
        chosen = WK.select([pack], state, [farmer], NO_GAME, 'always', 600)
        self.assertEqual([e['id'] for e, _ in chosen], ['plain'])
        chosen = WK.select([pack], state, [farmer, scholar], NO_GAME, 'always', 600)
        self.assertEqual({e['id']: names for e, names in chosen}, {'deep': ['Scholar'], 'plain': ['Farmer', 'Scholar']})

    def test_no_levels_today_behaviour(self):
        pack = self.pack([{'id': 'deep', 'text': 'Deep lore.', 'area': 'skyrim', 'topic': 'ancient', 'depth': 5}])
        state = WK.load_state(os.path.join(self.tmp.name, 'state.json'))
        chosen = WK.select([pack], state, [WK.npc_view('1', {'name': 'A'}, None)], NO_GAME, 'always', 600)
        self.assertEqual(len(chosen), 1)

    def test_tags_round_trip_and_survive_an_edit(self):
        pack = self.pack([{'id': 'e1', 'text': 'Old lore.', 'area': 'tamriel', 'topic': 'daedra', 'depth': 3}])
        data = WK.pack_data(pack)
        self.assertEqual({k: data['entries'][0][k] for k in ('area', 'topic', 'depth')},
                         {'area': 'tamriel', 'topic': 'daedra', 'depth': 3})
        self.assertEqual(WK.parse_pack(data, 'p')['entries'][0]['tags'], pack['entries'][0]['tags'])
        pack['file'] = 'p.json'
        WK.save_entry(pack, 'e1', 'Old lore, retold.', 'always', '', '', True, folder=self.tmp.name)
        saved = WK.load_packs(self.tmp.name)[0]['entries'][0]
        self.assertEqual(saved['text'], 'Old lore, retold.')
        self.assertEqual(saved['tags'], {'area': 'tamriel', 'topic': 'daedra', 'depth': 3})

    def test_bad_tags_never_drop_an_entry(self):
        pack = self.pack([{'id': 'e1', 'text': 'Text.', 'area': 'mars', 'depth': 9}])
        self.assertEqual(pack['entries'][0]['problems'], [])
        self.assertIsNone(pack['entries'][0]['tags'])


class Hub(unittest.TestCase):
    def setUp(self):
        self.calls = []
        hub = types.ModuleType("living_world.awareness")
        hub.key = lambda name, race='': f"{name.lower()}|{race.lower()}"
        hub.levels_for = lambda key, profile=None: self.calls.append((key, profile)) or levels(2, 2)
        sys.modules["living_world.awareness"] = hub
        self.addCleanup(sys.modules.pop, "living_world.awareness", None)

    def test_levels_from_the_hub_with_groups(self):
        found = LV.for_npc('Brynjolf', 'Nord', {'profession': 'thief'}, ['Thieves Guild'], {})
        self.assertEqual(found['areas']['skyrim'], 2)
        key, profile = self.calls[0]
        self.assertEqual(key, 'brynjolf|nord')
        self.assertEqual(profile['groups'], ['Thieves Guild'])

    def test_setting_off_or_no_hub_gives_none(self):
        self.assertIsNone(LV.for_npc('Brynjolf', 'Nord', {}, None, {LV.SETTING: False}))
        sys.modules.pop("living_world.awareness")
        self.assertIsNone(LV.for_npc('Brynjolf', 'Nord', {}, None, {}))

    def test_a_failing_hub_never_breaks_a_reply(self):
        sys.modules["living_world.awareness"].levels_for = mock.Mock(side_effect=RuntimeError('broken'))
        self.assertIsNone(LV.for_npc('Brynjolf', 'Nord', {}, None, {}))

    def test_the_npc_file_goes_to_the_hub(self):
        hub_calls = []
        sys.modules["living_world.awareness"].levels_for = (
            lambda key, profile=None, npc=None: hub_calls.append((key, profile, npc)) or levels(3, 3))
        npc = {'class': 'Guard', 'hold': 'Whiterun', 'guard': 1}
        found = LV.for_npc('Modguy', 'Nord', {}, None, {}, npc)
        self.assertEqual(found['areas']['skyrim'], 3)
        self.assertEqual(hub_calls[0], ('modguy|nord', None, npc))

    def test_an_older_hub_without_the_npc_file_still_answers(self):
        found = LV.for_npc('Modguy', 'Nord', {'profession': 'guard'}, None, {}, {'class': 'Guard'})
        self.assertEqual(found['areas']['skyrim'], 2)
        self.assertEqual(self.calls[0], ('modguy|nord', {'profession': 'guard'}))


class Prompt(unittest.TestCase):
    """system_parts with a stand-in Hub: a child alone loses the deeper common knowledge, a group keeps it."""

    def setUp(self):
        from test_hookup import conversation
        self.conversation = conversation
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old_dir = H.CHANNEL_DIR
        H.CHANNEL_DIR = self.tmp.name
        self.addCleanup(setattr, H, 'CHANNEL_DIR', old_dir)
        H.reset()
        H._common['text'] = None
        self.keys = []
        hub = types.ModuleType("living_world.awareness")
        hub.key = lambda name, race='': f"{name.lower()}|{race.lower()}"
        hub.levels_for = lambda key, profile=None: self.keys.append(key) or (
            levels(1, 1) if key.startswith('lars') else levels(3, 3))
        sys.modules["living_world.awareness"] = hub
        self.addCleanup(sys.modules.pop, "living_world.awareness", None)

    def test_child_alone_then_with_an_adult(self):
        self.conversation(self.tmp.name, [("Lars Battle-Born", "013BAF")])
        child = H.system_parts({"background": "Bio."}, {})["common_knowledge"]
        self.assertIn("lars battle-born|nord", self.keys)
        self.assertNotIn("nine holds", child)
        self.assertIn("Civil war", child)
        self.conversation(self.tmp.name, [("Lars Battle-Born", "013BAF"), ("Hulda", "013BA3")])
        group = H.system_parts({"background": "Bio."}, {})["common_knowledge"]
        self.assertIn("nine holds", group)


class ShippedTags(unittest.TestCase):
    """Every tag in the shipped data is one the filter understands."""

    def test_common_knowledge_tags_valid(self):
        with open(os.path.join(ROOT, "data", "common_knowledge.txt"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        tagged = 0
        for line in lines:
            if line.startswith('['):
                found, rest = LV.split_line(line)
                self.assertIsNotNone(found, line)
                self.assertEqual(LV.line_tag(found) + rest, line, line)  # no unknown word lost
                tagged += 1
        self.assertGreaterEqual(tagged, 9)

    def test_hand_checked_lines(self):
        with open(os.path.join(ROOT, "data", "common_knowledge.txt"), encoding="utf-8") as f:
            found = {LV.split_line(l)[1][:30]: LV.split_line(l)[0] for l in f.read().splitlines()}
        self.assertEqual(found['Skyrim has nine holds, each ru']['depth'], 2)
        self.assertEqual(found['After Helgen: Dragons were a t']['topic'], 'ancient')
        self.assertEqual(found['War over (Stormcloaks): The ci']['depth'], 1)

    def test_pack_tags_valid(self):
        for name in os.listdir(PACKS):
            with open(os.path.join(PACKS, name), encoding="utf-8") as f:
                data = json.load(f)
            for entry in data['entries']:
                if any(k in entry for k in ('area', 'topic', 'depth')):
                    self.assertIsNotNone(LV.entry_tags(entry), (name, entry['id']))
                    self.assertTrue(set(k for k in ('area', 'topic') if k in entry) <=
                                    {k for k, v in LV.entry_tags(entry).items() if v}, (name, entry['id']))

    def test_local_news_is_village_depth_1(self):
        with open(os.path.join(PACKS, "hold_news.json"), encoding="utf-8") as f:
            for entry in json.load(f)['entries']:
                self.assertEqual(LV.entry_tags(entry), {'area': 'village', 'topic': None, 'depth': 1}, entry['id'])


class Tool(unittest.TestCase):
    def test_shipped_data_already_tagged(self):
        self.assertEqual(T.tag_common(dry_run=True), 0)
        self.assertEqual(set(T.tag_packs(dry_run=True).values()), {0})

    def test_line_rules(self):
        self.assertEqual(T.tag_line("Dragons are back."), "[skyrim ancient 1] Dragons are back.")
        self.assertEqual(T.tag_line("[hold 3] Dragons are back."), "[hold 3] Dragons are back.")  # hand tags stay
        self.assertEqual(T.tag_line("Bread is dear."), "Bread is dear.")
        self.assertEqual(T.tag_line("# Dragons header"), "# Dragons header")

    def test_pack_text_keeps_layout(self):
        text = ('{\r\n "entries": [\r\n  {\r\n   "id": "a",\r\n   "text": "News.",\r\n   "keywords": ["x", "y"],\r\n'
                '   "conditions": "location: Riverwood",\r\n   "enabled": true\r\n  },\r\n  {\r\n   "id": "b",\r\n'
                '   "text": "Old.",\r\n   "conditions": "hold: The Rift",\r\n   "depth": 3,\r\n   "area": "hold"\r\n  }\r\n ]\r\n}\r\n')
        out, tagged = T.tag_pack_text(text)
        self.assertEqual(tagged, 1)
        self.assertIn('   "conditions": "location: Riverwood",\r\n   "area": "village",\r\n   "depth": 1,\r\n', out)
        self.assertIn('"keywords": ["x", "y"]', out)
        self.assertEqual(json.loads(out)['entries'][1], json.loads(text)['entries'][1])


if __name__ == "__main__":
    unittest.main()
