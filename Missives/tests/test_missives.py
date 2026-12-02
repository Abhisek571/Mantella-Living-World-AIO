"""Offline checks of the Missives module: the job data file (tools/make_job_data.py) and the job script's rules that the
compiler cannot see. Run: python tests/test_missives.py"""
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import make_job_data as M  # noqa: E402

JOBS = os.path.join(ROOT, 'SKSE', 'Plugins', 'StorageUtilData', 'MantellaLivingWorld', 'missives_jobs.json')
SCRIPT = os.path.join(ROOT, 'Source', 'Scripts', 'MLWM_Jobs.psc')
NO_PAY = {'_ME_QuestWhiterunKillPests'}  # pays through its own script; vampire hunts pay an item
COURIER_YAML = """FormKey: 00BA9E:Missives.esp
EditorID: _M_QuestWhiterunCourierLetterLow
VirtualMachineAdapter:
  Scripts:
  - Name: _M_QuestCourierScript
    Properties:
    - MutagenObjectType: ScriptObjectProperty
      Name: GoldReward
      Object: 00BAA4:Missives.esp
"""
GATHER_YAML = """FormKey: 000915:MissivesExpansion.esp
EditorID: _ME_QuestWhiterunGatherSteelSwords
VirtualMachineAdapter:
  Scripts:
  - Name: _M_QuestGatherScript
    Properties:
    - MutagenObjectType: ScriptObjectProperty
      Name: GoldReward
      Object: 0010AB:Missives.esp
    - MutagenObjectType: ScriptObjectProperty
      Name: ItemTotal
      Object: 00092A:MissivesExpansion.esp
"""


def script_text():
    with open(SCRIPT, encoding='utf-8') as f:
        return f.read()


def function_body(text, name):
    match = re.search(r'^[\w\[\] ]*Function ' + name + r'\(.*?^EndFunction', text, re.M | re.S)
    if not match:
        raise AssertionError(f'function {name} not found')
    return match.group(0)


class MakeJobData(unittest.TestCase):
    def test_reads_pay_and_total_globals(self):
        self.assertEqual(M.quest_properties(GATHER_YAML),
                         {'GoldReward': (0x10AB, 'Missives.esp'), 'ItemTotal': (0x92A, 'MissivesExpansion.esp')})

    def test_ignores_other_properties(self):
        self.assertEqual(M.quest_properties("Name: Gold001\n      Object: 00000F:Skyrim.esm\n"), {})

    def test_job_data_keys_lower_case_and_missing_listed(self):
        quests = {'_M_QuestWhiterunCourierLetterLow': M.quest_properties(COURIER_YAML)}
        ints, strings, missing = M.job_data(['_M_QuestWhiterunCourierLetterLow', '_M_QuestGone'], quests)
        self.assertEqual(ints, {'reward:_m_questwhiteruncourierletterlow': 0xBAA4})
        self.assertEqual(strings, {'reward:_m_questwhiteruncourierletterlow': 'Missives.esp'})
        self.assertEqual(missing, ['_M_QuestGone'])

    def test_read_quests_from_spriggit_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            quest_dir = os.path.join(tmp, 'Quests')
            os.makedirs(os.path.join(quest_dir, 'a folder.yaml'))  # a record folder, skipped
            for name, text in (('c.yaml', COURIER_YAML), ('g.yaml', GATHER_YAML), ('notes.txt', 'EditorID: X\n')):
                with open(os.path.join(quest_dir, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            quests = M.read_quests([tmp])
        self.assertEqual(sorted(quests), ['_ME_QuestWhiterunGatherSteelSwords', '_M_QuestWhiterunCourierLetterLow'])

    def test_usage_without_arguments(self):
        self.assertEqual(M.main(['make_job_data.py']), 2)


class JobDataFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(JOBS, 'rb') as f:
            cls.raw = f.read()
        cls.data = json.loads(cls.raw.decode('utf-8'))

    def test_crlf_kept(self):
        self.assertNotIn(b'\n', self.raw.replace(b'\r\n', b''))

    def test_quest_list_unchanged_size(self):
        self.assertEqual(len(self.data['stringList']['quests']), 284)

    def test_every_paid_job_has_a_pay_global(self):
        for quest in self.data['stringList']['quests']:
            if quest in NO_PAY or quest.endswith('TrackVampire'):
                continue
            self.assertIn(f'reward:{quest}'.lower(), self.data['int'], quest)

    def test_int_and_string_maps_match(self):
        self.assertEqual(set(self.data['int']), set(self.data['string']))
        for key, plugin in self.data['string'].items():
            self.assertEqual(key, key.lower())
            self.assertIn(plugin, ('Missives.esp', 'MissivesExpansion.esp'), key)
            self.assertGreater(self.data['int'][key], 0, key)

    def test_gather_jobs_have_a_wanted_count(self):
        gathers = [q for q in self.data['stringList']['quests'] if 'GatherOre' in q or 'GatherSteelSwords' in q]
        self.assertTrue(gathers)
        for quest in gathers:
            self.assertIn(f'total:{quest}'.lower(), self.data['int'], quest)

    def test_no_wanted_count_for_couriers(self):
        self.assertFalse([k for k in self.data['int'] if k.startswith('total:') and 'courier' in k])


class PlacesAndAction(unittest.TestCase):
    def test_place_markers_skip_prefixed_and_dlc(self):
        markers = {'int': {'bleak falls barrow': 1, 'hold:bleak falls barrow': 0, 'gate:x': 5, 'tel mithryn': 7,
                           'Halted Stream Camp': 9},
                   'string': {'bleak falls barrow': 'Skyrim.esm', 'hold:bleak falls barrow': 'Whiterun',
                              'gate:x': 'Q', 'tel mithryn': 'Dragonborn.esm', 'Halted Stream Camp': 'Skyrim.esm'}}
        self.assertEqual(M.place_markers(markers), {'int': {'bleak falls barrow': 1, 'halted stream camp': 9},
                                                    'string': {'bleak falls barrow': 'Skyrim.esm',
                                                               'halted stream camp': 'Skyrim.esm'}})

    def test_place_marker_without_id_skipped(self):
        self.assertEqual(M.place_markers({'string': {'nowhere': 'Skyrim.esm'}}), {'int': {}, 'string': {}})

    def test_places_file(self):
        with open(os.path.join(os.path.dirname(JOBS), 'missives_places.json'), 'rb') as f:
            raw = f.read()
        self.assertNotIn(b'\n', raw.replace(b'\r\n', b''))
        data = json.loads(raw.decode('utf-8'))
        self.assertEqual(set(data['int']), set(data['string']))
        self.assertGreater(len(data['int']), 300)
        self.assertEqual(set(data['string'].values()), {'Skyrim.esm'})
        self.assertIn('bleak falls barrow', data['int'])

    def test_action_file(self):
        path = os.path.join(ROOT, 'SKSE', 'Plugins', 'MantellaSoftware', 'data', 'actions', 'mantella_mlwm_mark_job_place.json')
        with open(path, encoding='utf-8') as f:
            action = json.load(f)
        self.assertEqual(action['identifier'], 'mantella_mlwm_mark_job_place')
        self.assertIn('MARK_ACTION = "mantella_mlwm_mark_job_place"', script_text())
        self.assertEqual(action['lw_gate'], 'mlwm_place=1')
        self.assertFalse(action['requires_response'])
        self.assertIn('{key}', action['prompt'])


class JobScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = script_text()

    def test_crlf(self):
        with open(SCRIPT, 'rb') as f:
            raw = f.read()
        self.assertNotIn(b'\n', raw.replace(b'\r\n', b''))

    def test_offers_compare_without_daily_details(self):
        # pay, notice age and goods carried change; an offer compared with them would be made again and again
        for name in ('OfferIsStale', 'OfferJob'):
            body = function_body(self.text, name)
            self.assertIn('OfferLine(', body, name)
            self.assertNotIn('JobLine(', body, name)
        self.assertNotIn('JobDetails', function_body(self.text, 'OfferLine'))

    def test_offer_line_text_unchanged(self):
        # walk-up offers saved before this version compare against these exact words
        body = function_body(self.text, 'GiverCore')
        self.assertIn('" took " + who + "\'s notice from the job board and is on it."', body)
        self.assertIn('" posted a notice on the job board, and whoever wants the work takes it from there."', body)

    def test_outcome_stages_match_missives(self):
        body = function_body(self.text, 'OutcomeText')
        self.assertEqual(re.findall(r'IsStageDone\((\d+)\)', body), ['100', '103', '105'])

    def test_taken_job_read_before_forgotten(self):
        body = function_body(self.text, 'TrackTaken')
        self.assertLess(body.index('"MLWM_TakenJob"'), body.index('ForgetTaken('))
        self.assertLess(body.index('"MLWM_TakenHold"'), body.index('ForgetTaken('))

    def test_only_done_jobs_count_for_the_hold(self):
        body = function_body(self.text, 'RecordOutcome')
        self.assertIn('IsStageDone(100)', body)
        self.assertIn('AdjustIntValue(hold, "MLWM_JobsDone", 1)', body)

    def test_bounty_target_must_be_unique(self):
        self.assertIn('IsUnique()', function_body(self.text, 'RoleOf'))

    def test_carry_check_uses_the_item_reference(self):
        body = function_body(self.text, 'CarryText')
        self.assertIn('PlayerRef.GetItemCount(item)', body)  # retrieve and thief: that very item
        self.assertIn('PlayerRef.GetItemCount(item.GetBaseObject())', body)  # gather: any of the wanted kind

    def test_switches_documented_and_default_on(self):
        self.assertIn('JsonUtil.GetIntValue(SETTINGS, asKey, 1)', function_body(self.text, 'SettingOn'))
        for switch in re.findall(r'SettingOn\("(\w+)"\)', self.text):
            self.assertIn(f'"{switch}"', self.text.split('}', 1)[0], switch)

    def test_line_arrays_match_the_cap(self):
        self.assertIn('MAX_JOB_LINES = 2', self.text)
        self.assertIn('string[] lines = new string[2]', function_body(self.text, 'JobsOf'))

    def test_household_needs_same_home_and_friendship(self):
        body = function_body(self.text, 'AddHouseholdJobs')
        self.assertIn('"MLWM_Home") == home', body)
        self.assertIn('GetRelationshipRank(giver) >= 1', body)

    def test_followers_only_get_taken_jobs(self):
        body = function_body(self.text, 'FollowerJobs')
        self.assertIn('GetStage() >= 20 && jobQuest.GetStage() < 100', body)
        self.assertIn('MAX_FOLLOWER_JOBS', body)

    def test_cache_cleared_keys_match_written_keys(self):
        clear = function_body(self.text, 'ClearCache')
        cache = function_body(self.text, 'CacheQuest')
        for key in re.findall(r'"(MLWM_\w+)"', cache):
            self.assertIn(f'"{key}"', clear, key)

    def test_map_mark_only_for_a_posted_job_of_the_giver(self):
        body = function_body(self.text, 'MarkableJob')
        self.assertIn('GetStage() == 0', body)  # a taken job has Missives' own quest marker
        self.assertIn('"MLWM_Marked") == 0', body)  # once per job
        self.assertIn('RoleOf(jobQuest, id, akNpc) == "giver"', body)

    def test_map_mark_without_fast_travel(self):
        self.assertIn('AddToMap(false)', function_body(self.text, 'MarkJobPlace'))

    def test_new_job_may_be_marked_again(self):
        self.assertIn('UnsetIntValue(akQuest, "MLWM_Marked")', function_body(self.text, 'TrackPosting'))

    def test_place_gate_written_only_when_changed(self):
        body = function_body(self.text, 'OnNpcAdded') if 'Function OnNpcAdded' in self.text else \
            re.search(r'Event OnNpcAdded.*?EndEvent', self.text, re.S).group(0)
        self.assertIn('JsonUtil.GetIntValue(path, "mlwm_place", 0) != markable', body)
        self.assertEqual(body.count('JsonUtil.Save(path)'), 1)

    def test_action_registered_both_ways(self):
        self.assertIn('"MantellaConversation_Advanced_Action_" + MARK_ACTION', self.text)
        self.assertIn('"MantellaConversation_Action_" + MARK_ACTION', self.text)

    def test_no_ai_mentions(self):
        for path in (SCRIPT, os.path.join(ROOT, 'tools', 'make_job_data.py'), os.path.join(ROOT, 'CHANGELOG.md')):
            with open(path, encoding='utf-8') as f:
                text = f.read()
            self.assertIsNone(re.search(r'\b(AI|Claude|LLM|GPT)\b', text), path)


if __name__ == '__main__':
    unittest.main(verbosity=1)
