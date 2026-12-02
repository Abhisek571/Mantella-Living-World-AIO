"""Offline tests for the marriage facts MRB_MARAS writes into each NPC's file (fact_maras_band, _temperament,
_household, _rank_change, _income, _anniversary), the touch-scene scoring and the standing action.

Each rule is modelled here in Python, the model is checked against the design (success, failure and edge cases), and
the Papyrus source is checked to hold the same numbers, words and registrations, so a change on one side fails here.
The fact strings are run through the Integration Hub's own reader (lw_state.game_facts) when the Hub sits next to
this repository; that part is skipped when it does not.

usage: py -3 test/test_marriage_facts.py
"""
import json, os, re, sys, unittest

sys.dont_write_bytecode = True
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARAS = os.path.join(REPO, 'Source', 'Scripts', 'MRB_MARAS.psc')
HUB_SERVER = os.path.join(os.path.dirname(REPO), 'Integration Hub', 'server')


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def body(text, name):
    """The text of one Function or Event in a Papyrus script, from its first line to its End line."""
    found = re.search(r'^(?:\w+(?:\[\])?\s+)?(Function|Event)\s+' + re.escape(name) + r'\(.*?^End\1', text, re.M | re.S)
    if not found:
        raise AssertionError(f'{name} not found in MRB_MARAS.psc')
    return found.group(0)


def prop(text, name):
    found = re.search(r'^\w+\s+Property\s+' + re.escape(name) + r'\s*=\s*("?)([^"\r\n;]*)\1\s+AutoReadOnly', text, re.M)
    if not found:
        raise AssertionError(f'property {name} not found')
    return found.group(2).strip()


SOURCE = read(MARAS)

# ---- models (follow MRB_MARAS.psc) ----------------------------------------------------------------------------------

PARTNERS = ('Married', 'Engaged', 'Dating', 'Lover')
EXES = ('Divorced', 'Jilted', 'ExDating', 'ExLover')


def status_group(status):
    return 1 if status in PARTNERS else 2 if status in EXES else 0


def affection_band(score):
    return 0 if score < 25 else 1 if score < 50 else 2 if score < 75 else 3


def ordinal(n):
    if 11 <= n % 100 <= 13:
        return f'{n}th'
    return f'{n}' + {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')


def anniversary_years(day, today, per_year=365):
    days = today - day
    if day < 0 or days <= 0 or days % per_year:
        return 0
    return days // per_year


def income_gold(last, now, min_days=3):
    if last < 0:
        return 0
    days = int(now - last)
    return 0 if days < min_days else min(days * 100, 500)


WARM = ('smiling', 'melting', 'blissful', 'amused', 'warming up', 'relaxed')
COLD = ('annoyed', 'fuming', 'furious', 'had enough')
AWWWW_MOODS = ('annoyed', 'fuming', 'furious', 'had enough', 'curious', 'amused', 'warming up', 'relaxed', 'smiling',
               'melting', 'blissful', 'pouting')  # Awwww 2.2's mood= values


def touch_weight(mood):
    return 1.0 if mood in WARM else -1.0 if mood in COLD else 0.0


class Models(unittest.TestCase):
    def test_band_edges(self):
        self.assertEqual([affection_band(s) for s in (0, 24, 25, 49, 50, 74, 75, 100, 130)], [0, 0, 1, 1, 2, 2, 3, 3, 3])

    def test_band_only_for_partners_and_exes(self):
        self.assertEqual(status_group('Candidate'), 0)
        self.assertEqual(status_group(''), 0)
        self.assertTrue(all(status_group(s) == 1 for s in PARTNERS))
        self.assertTrue(all(status_group(s) == 2 for s in EXES))

    def test_ordinals(self):
        self.assertEqual([ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 101, 111)],
                         ['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '101st', '111th'])

    def test_anniversary_only_on_the_day(self):
        self.assertEqual(anniversary_years(10, 375), 1)
        self.assertEqual(anniversary_years(10, 740), 2)
        self.assertEqual(anniversary_years(10, 374), 0)  # the day before
        self.assertEqual(anniversary_years(10, 376), 0)  # the day after: no sulking
        self.assertEqual(anniversary_years(10, 10), 0)   # the wedding day itself is not an anniversary
        self.assertEqual(anniversary_years(-1, 364), 0)  # no wedding seen

    def test_income_threshold_and_cap(self):
        self.assertEqual(income_gold(-1.0, 50.0), 0)      # never collected: M.A.R.A.S pays one day only
        self.assertEqual(income_gold(10.0, 12.9), 0)      # under 3 days: not told
        self.assertEqual(income_gold(10.0, 13.0), 300)
        self.assertEqual(income_gold(10.0, 14.5), 400)
        self.assertEqual(income_gold(10.0, 40.0), 500)    # M.A.R.A.S's cap

    def test_touch_moods_cover_awwww(self):
        self.assertFalse(set(WARM) & set(COLD))
        self.assertTrue(set(WARM) | set(COLD) <= set(AWWWW_MOODS))
        self.assertEqual(touch_weight('curious'), 0.0)
        self.assertEqual(touch_weight('pouting'), 0.0)
        self.assertEqual(touch_weight('blissful'), 1.0)
        self.assertEqual(touch_weight('had enough'), -1.0)
        self.assertEqual(touch_weight(''), 0.0)


class Source(unittest.TestCase):
    """The Papyrus holds what the models above say."""

    def test_band_thresholds(self):
        b = body(SOURCE, 'AffectionBand')
        self.assertEqual(re.findall(r'aiScore < (\d+)', b), ['25', '50', '75'])

    def test_status_lists(self):
        b = body(SOURCE, 'StatusGroup')
        self.assertEqual(tuple(re.findall(r'partners\[\d\] = "(\w+)"', b)), PARTNERS)
        self.assertEqual(tuple(re.findall(r'exes\[\d\] = "(\w+)"', b)), EXES)

    def test_band_never_says_the_number(self):
        b = body(SOURCE, 'BandFact')
        self.assertNotIn('GetPermanentAffection(akNpc) +', b)
        self.assertNotIn('score', ' '.join(re.findall(r'"([^"]*)"', b)).lower())

    def test_touch_mood_lists(self):
        b = body(SOURCE, 'TouchMoodWeight')
        self.assertEqual(tuple(re.findall(r'warm\[\d\] = "([^"]+)"', b)), WARM)
        self.assertEqual(tuple(re.findall(r'cold\[\d\] = "([^"]+)"', b)), COLD)

    def test_touch_goes_through_the_capped_score_path(self):
        b = body(SOURCE, 'OnTouchSceneEnded')
        self.assertIn('ScoreFrom(npc, "care", weight)', b)
        self.assertIn('IsMinor(npc)', b)
        self.assertIn('TOUCH_ESP', b)  # left to the Touch module when it is installed
        self.assertIn('ScoreFrom(akNpc as Actor, asKind, afWeight)', body(SOURCE, 'OnScoreEvent'))

    def test_constants(self):
        self.assertEqual(prop(SOURCE, 'INCOME_MIN_DAYS'), '3')
        self.assertEqual(prop(SOURCE, 'DAYS_PER_YEAR'), '365')
        self.assertEqual(prop(SOURCE, 'FACT_PREFIX'), 'fact_maras_')
        self.assertIn('gold > 500', body(SOURCE, 'IncomeFact'))
        self.assertIn('days * 100', body(SOURCE, 'IncomeFact'))

    def test_registrations(self):
        reg = body(SOURCE, 'Register')
        for event, handler in (('Awww_SceneEnded', 'OnTouchSceneEnded'), ('maras_hierarchy_changed', 'OnHierarchyChanged')):
            self.assertIn(f'RegisterForModEvent("{event}", "{handler}")', reg)
        self.assertGreaterEqual(int(prop(SOURCE, 'REGISTER_VERSION')), 3)  # older saves register the new events

    def test_every_fact_is_written_snapshotted_and_cleared(self):
        names = re.findall(r'SetFact\(asPath, (FACT_\w+),', body(SOURCE, 'WriteMarasFacts'))
        self.assertGreaterEqual(len(names), 6)
        for part in ('FactSnapshot', 'HasAnyFact', 'ClearFacts'):
            text = body(SOURCE, part)
            for n in names:
                if n == 'FACT_OSTIM_LOVER' and part != 'FactSnapshot':
                    continue  # kept without M.A.R.A.S too: never cleared with the M.A.R.A.S facts
                self.assertIn(f'FACT_PREFIX + {n}', text, f'{part} misses {n}')
        self.assertIn('FactSnapshot(asPath)', body(SOURCE, 'GateSnapshot'))  # a change is saved
        self.assertIn('HasAnyFact(path)', body(SOURCE, 'OnNpcAdded'))       # M.A.R.A.S removed: cleared
        self.assertIn('ClearFacts(asPath)', body(SOURCE, 'WriteMarasFacts'))  # a generic NPC gets none

    def test_ostim_lovers_faction_counts_as_close(self):
        self.assertIn('0x03B3CF, "OStim Lovers.esp"', body(SOURCE, 'OStimLover'))
        self.assertIn('!IsMinor(akNpc)', body(SOURCE, 'OStimLover'))
        self.assertIn('OStimLover(akNpc)) as int', body(SOURCE, 'WriteGate'))
        self.assertIn('WriteOStimLoverOnly(npc, path)', body(SOURCE, 'OnNpcAdded'))  # without M.A.R.A.S too
        only = body(SOURCE, 'WriteOStimLoverOnly')
        self.assertIn('StorageUtil.UnsetIntValue(akNpc, "MRB_Close")', only)  # no lover: an old mark is dropped
        self.assertIn('MLW_RefreshNpc', only)
        self.assertIn('IsUnique()', body(SOURCE, 'OStimLoverFact'))
        self.assertIn('StatusGroup(asStatus) == 1', body(SOURCE, 'WriteMarasFacts'))  # no second line for a partner

    def test_anniversary_expires_the_same_day(self):
        b = body(SOURCE, 'AnniversaryFact')
        self.assertIn('Return "-1|" + today + "|3|" + line', b)


@unittest.skipUnless(os.path.isdir(os.path.join(HUB_SERVER, 'living_world')), 'Integration Hub not next to this repository')
class HubReadsTheFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, HUB_SERVER)
        from living_world import lw_state
        cls.lw_state = lw_state

    def test_owner_is_relationships(self):
        for name in re.findall(r'string Property FACT_\w+ = "(\w+)" AutoReadOnly  ; after FACT_PREFIX', SOURCE):
            self.assertEqual(self.lw_state.fact_owner('fact_maras_' + name), 'Relationships', name)

    def test_formats_parse(self):
        npc = {'fact_maras_band': '-1|-1|2|Ysolda is content in the marriage with the player.',
               'fact_maras_rank_change': '40|43|3|The player promoted Ysolda among the spouses',
               'fact_maras_anniversary': '-1|400|3|Today is the 1st wedding anniversary of Ysolda and the player.'}
        rows = self.lw_state.game_facts(npc, 42, installed={'Relationships'})
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]['priority'], 3)
        self.assertEqual(len(self.lw_state.game_facts(npc, 44, installed={'Relationships'})), 2)   # rank change gone
        self.assertEqual(len(self.lw_state.game_facts(npc, 401, installed={'Relationships'})), 1)  # anniversary gone too
        self.assertEqual(self.lw_state.game_facts(npc, 400, installed=set()), [])  # module removed: none

    def test_standing_fact_parses(self):
        npc = {'fact_maras_standing': '-1|-1|1|Ysolda has seen 3 good deeds and 1 offence from the player since their '
                                      'regard for the player last changed.'}
        self.assertEqual(len(self.lw_state.game_facts(npc, 10, installed={'Relationships'})), 1)

    def test_standing_gates_open_only_on_the_field(self):
        from living_world import action_filter
        for ident, field in (('raise', 'mrb_standing'), ('lower', 'mrb_standing_down')):
            gate = ACTIONS[ident]['lw_gate']
            self.assertTrue(action_filter.may_use({field: 1}, gate))
            self.assertFalse(action_filter.may_use({field: 0}, gate))
            self.assertFalse(action_filter.may_use({}, gate))  # file not written yet: not offered


# ---- Family, adoption, the one left behind, the wedding ------------------------------------------------------------

FAMILY = read(os.path.join(REPO, 'Source', 'Scripts', 'MRB_Family.psc'))


def kin_word(kind, sex):
    """MRB_Family.KinWord."""
    words = {'child': ('son', 'daughter'), 'parent': ('father', 'mother'), 'sibling': ('brother', 'sister')}
    if sex not in (0, 1) or kind not in words:
        return 'relative'
    return words[kind][sex]


def inverse(kind):
    return {'parent': 'child', 'child': 'parent'}.get(kind, '')


class FamilyFacts(unittest.TestCase):
    def test_kin_words(self):
        self.assertEqual(kin_word('child', 1), 'daughter')
        self.assertEqual(kin_word('parent', 0), 'father')
        self.assertEqual(kin_word('sibling', 1), 'sister')
        self.assertEqual(kin_word('', 0), 'relative')      # po3 could not tell parent from child
        self.assertEqual(kin_word('child', -1), 'relative')
        self.assertEqual(inverse('parent'), 'child')        # her mother is told of her daughter
        self.assertEqual(inverse(''), '')

    def test_kin_word_table_matches(self):
        b = body(FAMILY, 'KinWord')
        for kind, (male, female) in {'child': ('son', 'daughter'), 'parent': ('father', 'mother'),
                                     'sibling': ('brother', 'sister')}.items():
            for word in (kind, male, female):
                self.assertIn(f'"{word}"', b)

    def test_kin_news_only_for_the_four_changes(self):
        b = body(FAMILY, 'KinNews')
        self.assertEqual(re.findall(r'statuses\[\d\] = "(\w+)"', b), ['engaged', 'married', 'divorced', 'jilted'])
        e = body(FAMILY, 'OnMarasStatusChanged')
        self.assertIn('asStatus != MARAS.GetNpcStatusName(npc)', e)  # a tie between two other NPCs is not news
        self.assertIn('kin[i].IsUnique()', e)
        self.assertIn('"fact_maras_kin_" + MRB_Text.Id6(base.GetFormID())', e)  # one fact per partner, replaced
        self.assertIn('RegisterForModEvent("maras_status_changed", "OnMarasStatusChanged")', body(FAMILY, 'Register'))
        self.assertIn('registeredVersion != REGISTER_VERSION', body(FAMILY, 'OnNpcAdded'))

    def test_adoption_reads_hearthfire_quest(self):
        b = body(FAMILY, 'AdoptedFact')
        self.assertIn('0x0042B4, "HearthFires.esm"', b)
        for alias in ('Child1', 'Child2', 'Spouse', 'CurrentHomeHouse'):
            self.assertIn(f'"{alias}"', b)
        self.assertIn('!akSecond.IsDead()', body(FAMILY, 'SpouseLine'))
        self.assertIn('IsUnique()', body(FAMILY, 'WriteAdoptedFact'))
        self.assertIn('WriteAdoptedFact(npc)', body(FAMILY, 'OnNpcAdded'))

    def test_left_behind_once_and_softens(self):
        b = body(SOURCE, 'TellLeftBehind')
        self.assertIn('KEY_LEFT_TOLD', b)
        self.assertIn('(today + LEFT_BEHIND_DAYS)', b)  # expires: no reminder at every meeting forever
        self.assertIn('partners[i].IsUnique()', b)
        self.assertEqual(prop(SOURCE, 'LEFT_BEHIND_DAYS'), '30')
        self.assertIn('TellLeftBehind(npc, asStatus)', body(SOURCE, 'OnMarasStatusChanged'))

    def test_wedding_no_show(self):
        k = body(SOURCE, 'KeepHowItEnded')
        self.assertIn('wedding.GetStageDone(200) && theirs', k)  # the game cancels the wedding when the player is absent
        self.assertIn('0x07404E, "Skyrim.esm"', body(SOURCE, 'WeddingPlanFact'))
        self.assertIn('KEY_NO_SHOW', body(SOURCE, 'OnNpcAdded'))
        self.assertIn('asStatus != "Engaged"', body(SOURCE, 'WeddingPlanFact'))


# ---- Real standing (MRB_Standing.psc, two action files) ------------------------------------------------------------

STANDING = read(os.path.join(REPO, 'Source', 'Scripts', 'MRB_Standing.psc'))
ACTION_DIR = os.path.join(REPO, 'SKSE', 'Plugins', 'MantellaSoftware', 'data', 'actions')
ACTIONS = {kind: json.loads(read(os.path.join(ACTION_DIR, f'mantella_relationships_{kind}_standing.json')))
           for kind in ('raise', 'lower')}


def can_move(rank, step, down_on, changed_today=False, minor=False, maras=False, dead=False):
    """MRB_Standing.CanMove."""
    if step < 0 and not down_on:
        return False
    goal = rank + step
    if not (-1 <= rank <= 2 and -1 <= goal <= 2) or dead or minor or maras:
        return False
    return not changed_today


class Standing(unittest.TestCase):
    def test_up_by_default_down_only_with_setting(self):
        self.assertTrue(can_move(0, 1, down_on=False))
        self.assertFalse(can_move(1, -1, down_on=False))
        self.assertTrue(can_move(1, -1, down_on=True))

    def test_never_touches_ally_or_lover(self):
        self.assertFalse(can_move(2, 1, down_on=True))   # confidant is the top
        self.assertFalse(can_move(3, -1, down_on=True))  # ally (M.A.R.A.S fiance) left alone
        self.assertFalse(can_move(4, -1, down_on=True))
        self.assertFalse(can_move(-1, -1, down_on=True))  # rival is the bottom
        self.assertFalse(can_move(-2, 1, down_on=True))   # foe or worse: left alone

    def test_once_a_day_and_never_for_children_or_maras(self):
        self.assertFalse(can_move(0, 1, False, changed_today=True))
        self.assertFalse(can_move(0, 1, False, minor=True))
        self.assertFalse(can_move(0, 1, False, maras=True))
        self.assertFalse(can_move(0, 1, False, dead=True))

    def test_source_matches_model(self):
        self.assertEqual(prop(STANDING, 'LOWEST'), '-1')
        self.assertEqual(prop(STANDING, 'HIGHEST'), '2')
        b = body(STANDING, 'CanMove')
        for needed in ('aiStep < 0 && (!MRB_StandingDown || MRB_StandingDown.GetValueInt() != 1)', 'rank < LOWEST',
                       'rank > HIGHEST', 'goal < LOWEST', 'goal > HIGHEST', 'MRB_Text.IsMinor(akNpc)',
                       'HasMarasStatus(akNpc)', 'akNpc.IsDead()', 'KEY_DAY'):
            self.assertIn(needed, b)

    def test_move_checks_logs_and_closes(self):
        b = body(STANDING, 'Move')
        self.assertLess(b.index('CanMove(akNpc, aiStep)'), b.index('SetRelationshipRank'))
        self.assertIn('GetRelationshipRank(PlayerRef) != after', b)  # a refused change is not logged or counted
        for needed in ('LogChange(akNpc, before, after)', 'StorageUtil.SetIntValue(akNpc, KEY_DAY', 'WriteStanding(akNpc)'):
            self.assertIn(needed, b)
        self.assertIn('setrelationshiprank player " + aiBefore', body(STANDING, 'LogChange'))

    def test_no_completed_for_actions_without_response(self):
        for action in ACTIONS.values():
            self.assertFalse(action['requires_response'])
        self.assertNotIn('Mantella_ActionResponseCompleted', STANDING)

    def test_action_gates_are_the_fields_written(self):
        b = body(STANDING, 'WriteStanding')
        self.assertEqual(ACTIONS['raise']['lw_gate'], 'mrb_standing=1')
        self.assertEqual(ACTIONS['lower']['lw_gate'], 'mrb_standing_down=1')
        self.assertIn('JsonUtil.SetIntValue(path, "mrb_standing", up)', b)
        self.assertIn('JsonUtil.SetIntValue(path, "mrb_standing_down", down)', b)
        self.assertIn('IsUnique()', b)  # a generic NPC's shared file never opens them

    def test_registrations(self):
        reg = body(STANDING, 'Register')
        for handler in ('OnRaise', 'OnLower', 'OnScoreEvent', 'OnNpcAdded'):
            self.assertIn(f'"{handler}"', reg)
        for kind in ('raise', 'lower'):
            self.assertIn(ACTIONS[kind]['identifier'].replace('mantella_relationships_', ''), STANDING)

    def test_quest_and_setting_in_the_plugin_source(self):
        esp = os.path.join(REPO, 'esp')
        quest = read(os.path.join(esp, 'Quests', 'MRB_QuestStanding - 000807_Mantella Living World - Relationships.esp.yaml'))
        setting = read(os.path.join(esp, 'Globals', 'MRB_StandingDown - 000808_Mantella Living World - Relationships.esp.yaml'))
        self.assertIn('Name: MRB_Standing\n', quest)
        self.assertIn('000808:Mantella Living World - Relationships.esp', quest)
        self.assertIn('Data: 0', setting)  # lowering is off by default
        self.assertIn('- StartGameEnabled', quest)


# ---- MRB_Losses: the newer ways an NPC thinks less of the player, off by default ----------------------------------

TEXT = read(os.path.join(REPO, 'Source', 'Scripts', 'MRB_Text.psc'))


def touch_scored(mood, losses_on):
    """OnTouchSceneEnded: a warm mood always scores, an angry one only with MRB_Losses on."""
    weight = touch_weight(mood)
    return weight != 0 and (weight > 0 or losses_on)


def offence_counted(weight, losses_on):
    """MRB_Standing.OnScoreEvent: a good deed always counts, an offence only with MRB_Losses on."""
    return weight > 0 or (weight < 0 and losses_on)


class Losses(unittest.TestCase):
    def test_model(self):
        self.assertTrue(touch_scored('smiling', losses_on=False))
        self.assertFalse(touch_scored('furious', losses_on=False))
        self.assertTrue(touch_scored('furious', losses_on=True))
        self.assertFalse(touch_scored('curious', losses_on=True))  # no mood, no score either way
        self.assertTrue(offence_counted(1.0, False))
        self.assertFalse(offence_counted(-1.0, False))
        self.assertTrue(offence_counted(-1.0, True))
        self.assertFalse(offence_counted(0.0, True))

    def test_setting_in_the_plugin_source_off_by_default(self):
        setting = read(os.path.join(REPO, 'esp', 'Globals', 'MRB_Losses - 000803_Mantella Living World - Relationships.esp.yaml'))
        self.assertIn('EditorID: MRB_Losses', setting)
        self.assertIn('Data: 0', setting)
        b = body(TEXT, 'LossesOn')
        self.assertIn('0x000803, "Mantella Living World - Relationships.esp"', b)
        self.assertIn('GetValueInt() == 1', b)  # a missing form or 0 is off

    def test_every_new_loss_reads_the_setting(self):
        self.assertIn('weight < 0.0 && !MRB_Text.LossesOn()', body(SOURCE, 'OnTouchSceneEnded'))
        self.assertIn('group == 2 && band == 0 && !MRB_Text.LossesOn()', body(SOURCE, 'BandFact'))
        self.assertIn('!MRB_Text.LossesOn()', body(SOURCE, 'TellLeftBehind'))
        self.assertIn('KEY_NO_SHOW) == 1 && MRB_Text.LossesOn()', body(SOURCE, 'OnNpcAdded'))
        self.assertIn('afWeight < 0.0 && !MRB_Text.LossesOn()', body(STANDING, 'OnScoreEvent'))
        self.assertIn('!MRB_Text.LossesOn()', body(STANDING, 'DeedsFact'))

    def test_released_score_path_untouched(self):
        # World's score events through ScoreFrom were released before MRB_Losses: they stay as they were.
        self.assertNotIn('LossesOn', body(SOURCE, 'ScoreFrom'))
        self.assertNotIn('LossesOn', body(SOURCE, 'OnScoreEvent'))

    def test_rank_change_shows_on_the_hud(self):
        b = body(STANDING, 'Move')
        self.assertIn('MRB_Text.Hud(', b)  # through the Hub's "Action notifications" switch
        self.assertNotIn('Debug.Notification(', b)
        self.assertIn('0x00080D', body(TEXT, 'Hud'))
        self.assertLess(b.index('LogChange(akNpc, before, after)'), b.index('MRB_Text.Hud('))  # only a real change


if __name__ == '__main__':
    unittest.main(verbosity=1)
