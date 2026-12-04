"""Runs the bridge scripts themselves on a made-up game (the OStim Expansion tests' script_sim.py): the NPC files are shared
by every save and character, so what an NPC's file says about the player's partners is made this save's at each join.

1. Kin facts ("Ysolda, their daughter, married the player"): another character's and a later save's are removed, this
   save's come back with their day, a fact of a save from before the days were kept stays.
2. The partner left behind: told by this save for 30 days, never by another one.
3. A talk between NPCs removes another save's marriage facts and deeds too, without offering the player's actions.
4. A file the Integration Hub gave to another plugin's NPC with the same last 6 digits is never written.

usage: py -3 test/test_shared_files.py
"""
import os
import sys
import unittest

RELATIONSHIPS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(RELATIONSHIPS), 'OStim Expansion', 'test'))
import script_sim  # noqa: E402
from script_sim import Array, Namespace  # noqa: E402

SCRIPTS = os.path.join(RELATIONSHIPS, 'Source', 'Scripts')
PO3 = "powerofthree's Papyrus Extender"
PARENT_CHILD, SIBLINGS, SPOUSE, COURTING = 0x0142C6, 0x0142C5, 0x0142CA, 0x01EE23


class Person:
    """An actor who is their own base record and race."""

    def __init__(self, name, form_id, sex=1, race='NordRace'):
        self.name, self.form_id, self.sex, self.race = name, form_id, sex, race

    def GetDisplayName(self): return self.name
    def GetName(self): return self.name
    def GetActorBase(self): return self
    def GetFormID(self): return self.form_id
    def GetSex(self): return self.sex
    def GetRace(self): return self
    def IsUnique(self): return True
    def IsDead(self): return False
    def IsChild(self): return False
    def IsInFaction(self, faction): return False
    def GetRelationshipRank(self, other): return 0


class Files(script_sim.Files):
    """JsonUtil with its list of keys and a count of saves."""

    def __init__(self):
        super().__init__()
        self.saves = 0

    def Save(self, file):
        self.saves += 1
        return True

    def PathMembers(self, file, path): return Array(self.files.get(file, {})) if path == '.string' else None
    def HasStringValue(self, file, key): return key.lower() in self.files.get(file, {})


class Save:
    """One save of the game: who has which M.A.R.A.S status in it, and what StorageUtil holds. The files are shared."""

    def __init__(self, files, po3=True, maras=True, losses=1):
        self.statuses, self.ties = {}, {}
        files_of = files
        self.game = game = script_sim.load(
            SCRIPTS, ('MRB_Text', 'MRB_Family', 'MRB_MARAS', 'MRB_Standing'), JsonUtil=files_of,
            SKSE=Namespace(GetPluginVersion=lambda plugin: 1 if po3 and plugin == PO3 else -1),
            MiscUtil=Namespace(GetRaceEditorID=lambda race: race.race, FileExists=lambda path: False),
            PO3_SKSEFunctions=Namespace(GetRelationships=lambda base, kind: Array(self.ties.get((base, kind), []))),
            MARAS=Namespace(GetNPCsByStatus=lambda status: Array(n for n, s in self.statuses.items() if s == status.lower()),
                            GetNpcStatusName=lambda npc: self.statuses.get(npc, 'unknown').capitalize(),
                            GetNpcStatusEnum=lambda npc: 2 if npc in self.statuses else -1,
                            IsNPCStatus=lambda npc, status: self.statuses.get(npc) == status.lower()))
        game.storage.HasIntValue = lambda f, k: ('i', f, k.lower()) in game.storage.data
        game.player = Person('Hadvar', 0x7, sex=0)
        for kind in (PARENT_CHILD, SIBLINGS, SPOUSE, COURTING):
            game.forms[kind, 'Skyrim.esm'] = kind
        self.setting = game.forms[0x000803, 'Mantella Living World - Relationships.esp'] = script_sim.Global(losses)
        for script in (game.MRB_Family, game.MRB_MARAS, game.MRB_Standing):
            script.PlayerRef = game.player
            script.Game.GetLightModByName = lambda plugin: 1 if maras and plugin == 'TT_MARAS.esp' else 65535
            script.StringUtil.Split = lambda text, mark: Array(text.split(mark))
        maras_script = game.MRB_MARAS
        maras_script.TodaysDate = lambda: '17 Last Seed'
        maras_script.WriteGate = lambda npc: None  # the gates and the other facts are not looked at here
        maras_script.LogMarriage = lambda npc, status: None

    def related(self, kind, one, other):
        self.ties.setdefault((one, kind), []).append(other)
        self.ties.setdefault((other, kind), []).append(one)

    def change(self, npc, status, day):
        """M.A.R.A.S sets a status; both scripts hear it."""
        self.game.day = day
        self.statuses[npc] = status
        if status in ('divorced', 'jilted'):
            self.game.storage.SetFloatValue(npc, 'BrokeupTime', day)
        for script in (self.game.MRB_MARAS, self.game.MRB_Family):
            script.OnMarasStatusChanged('maras_status_changed', status, 0.0, npc)

    def joins(self, npc, day):
        """What the join writes into the NPC's file about the player's partners."""
        self.game.day = day
        family, maras = self.game.MRB_Family, self.game.MRB_MARAS
        family.WriteKinFacts(npc)
        path = path_of(npc)
        maras.SetFact(path, maras.FACT_LEFT_BEHIND, maras.LeftBehindFact(npc, path))


def path_of(npc): return f'MantellaLivingWorld/npc/{npc.form_id & 0xFFFFFF:06X}.json'


class SharedFiles(unittest.TestCase):
    def setUp(self):
        self.files = Files()
        self.ysolda = Person('Ysolda', 0x013BAE)
        self.father = Person('Olfina', 0x013BB0, sex=0, race='ElderRace')
        self.suitor = Person('Mikael', 0x01A670, sex=0)
        self.key = 'fact_maras_kin_013bae'

    def save(self, **options):
        save = Save(self.files, **options)
        save.related(PARENT_CHILD, self.ysolda, self.father)
        save.related(COURTING, self.ysolda, self.suitor)
        return save

    def fact(self, npc, key=None): return self.files.files.get(path_of(npc), {}).get(key or self.key, '')

    MARRIED = '100|-1|2|Ysolda, their daughter, married the player'
    LEFT = '100|130|2|Ysolda left Mikael to marry the player.'

    def test_another_characters_marriage_goes_and_comes_back(self):
        old, new = self.save(), self.save()
        old.change(self.ysolda, 'married', 100.5)
        self.assertEqual(self.fact(self.father), self.MARRIED)
        new.joins(self.father, 3.0)
        self.assertEqual(self.fact(self.father), '')
        old.joins(self.father, 140.0)
        self.assertEqual(self.fact(self.father), self.MARRIED)

    def test_a_save_from_before_the_divorce(self):
        late, early = self.save(), self.save()
        for save in (late, early):
            save.change(self.ysolda, 'married', 100.5)
        late.change(self.ysolda, 'divorced', 120.0)
        self.assertIn('divorced the player', self.fact(self.father))
        early.joins(self.father, 110.0)
        self.assertEqual(self.fact(self.father), self.MARRIED)
        late.joins(self.father, 121.0)
        self.assertEqual(self.fact(self.father), '120|-1|2|Ysolda, their daughter, divorced the player')

    def test_siblings_and_nobodys_relative(self):
        save = self.save()
        brother = Person('Jon', 0x013BB2, sex=0)
        save.related(SIBLINGS, self.ysolda, brother)
        save.change(self.ysolda, 'engaged', 100.5)
        self.files.files.clear()
        save.joins(brother, 101.0)
        save.joins(self.suitor, 101.0)
        self.assertEqual(self.fact(brother), '100|-1|2|Ysolda, their sister, became engaged to the player')
        self.assertEqual(self.fact(self.suitor), '')

    def test_a_save_with_no_day_kept(self):
        """A released version's save: the marriage is known to M.A.R.A.S, its day only to the file."""
        save = self.save()
        save.statuses[self.ysolda] = 'married'
        self.files.SetStringValue(path_of(self.father), self.key, self.MARRIED)
        save.joins(self.father, 140.0)
        self.assertEqual(self.fact(self.father), self.MARRIED)
        self.files.SetStringValue(path_of(self.father), self.key, self.MARRIED.replace('100|', '200|'))
        save.joins(self.father, 140.0)
        self.assertEqual(self.fact(self.father), self.MARRIED.replace('100|', '-1|'))  # another save's day
        self.files.SetStringValue(path_of(self.father), self.key, '')
        save.joins(self.father, 140.0)
        self.assertEqual(self.fact(self.father), '')  # never told, not told now

    def test_relatives_that_cannot_be_looked_up(self):
        save = self.save(po3=False)  # nor Relations Finder: M.A.R.A.S still knows whether the marriage is this save's
        save.statuses[self.ysolda] = 'married'
        self.files.SetStringValue(path_of(self.father), self.key, self.MARRIED)
        save.joins(self.father, 140.0)
        self.assertEqual(self.fact(self.father), self.MARRIED)
        save.statuses[self.ysolda] = 'candidate'
        save.joins(self.father, 140.0)
        self.assertEqual(self.fact(self.father), '')

    def test_without_maras(self):
        self.files.SetStringValue(path_of(self.father), self.key, self.MARRIED)
        self.files.SetStringValue(path_of(self.father), 'fact_saved', '1|-1|3|kept')
        self.save(maras=False).joins(self.father, 3.0)
        self.assertEqual(self.files.files[path_of(self.father)], {'fact_saved': '1|-1|3|kept'})

    def test_nothing_changed_nothing_saved(self):
        save = self.save()
        save.change(self.ysolda, 'married', 100.5)
        self.files.saves = 0
        save.joins(self.father, 101.0)
        self.assertEqual(self.files.saves, 0)

    def test_left_behind(self):
        left = 'fact_maras_left_behind'
        old, new = self.save(), self.save()
        old.change(self.ysolda, 'married', 100.5)
        self.assertEqual(self.fact(self.suitor, left), self.LEFT)
        new.joins(self.suitor, 110.0)
        self.assertEqual(self.fact(self.suitor, left), '')
        old.joins(self.suitor, 110.0)
        self.assertEqual(self.fact(self.suitor, left), self.LEFT)
        old.setting.value = 0
        old.joins(self.suitor, 111.0)
        self.assertEqual(self.fact(self.suitor, left), '')  # MRB_Losses off: not told
        old.setting.value = 1
        old.joins(self.suitor, 131.0)
        self.assertEqual(self.fact(self.suitor, left), '')  # 30 days are over

    def test_left_behind_told_by_a_released_version(self):
        left = 'fact_maras_left_behind'
        save = self.save()
        save.statuses[self.ysolda] = 'married'
        save.game.storage.SetIntValue(self.ysolda, 'MRB_LeftBehindTold', 1)
        self.files.SetStringValue(path_of(self.suitor), left, self.LEFT)
        save.joins(self.suitor, 110.0)
        self.assertEqual(self.fact(self.suitor, left), self.LEFT)
        self.files.files.clear()  # another save removed it
        save.joins(self.suitor, 112.0)
        self.assertEqual(self.fact(self.suitor, left), self.LEFT)

    def test_a_talk_between_npcs(self):
        save, path = self.save(), path_of(self.father)
        for key in ('fact_maras_band', 'fact_maras_wedding', 'fact_maras_household', 'fact_maras_standing'):
            self.files.SetStringValue(path, key, "-1|-1|2|Another character's.")
        for script in (save.game.MRB_MARAS, save.game.MRB_Standing):
            script.OnNpcAdded(self.father)
        self.assertEqual(self.files.files[path], {'mrb_standing': 0, 'mrb_standing_down': 0})
        save.game.MRB_Text.PlayerInTalk = lambda: True
        save.game.MRB_Standing.OnNpcAdded(self.father)
        self.assertEqual(self.files.files[path]['mrb_standing'], 1)  # offered in a talk with the player
        save.game.MRB_Text.PlayerInTalk = lambda: False
        save.game.MRB_Standing.OnNpcAdded(self.father)
        self.assertEqual(self.files.files[path]['mrb_standing'], 1)  # kept: the player may join the NPCs' talk

    def test_a_file_of_another_plugins_npc(self):
        save = self.save()
        for npc in (self.father, self.suitor):
            self.files.SetStringValue(path_of(npc), 'base_full', f'2A{npc.form_id:06X}')
        save.change(self.ysolda, 'married', 100.5)
        save.joins(self.father, 101.0)
        for npc in (self.father, self.suitor):
            self.assertEqual(list(self.files.files[path_of(npc)]), ['base_full'], npc.name)
        for npc in (self.father, self.suitor):
            self.files.SetStringValue(path_of(npc), 'base_full', f'{npc.form_id:08X}')  # their own talk: the Hub gave it to them
            save.joins(npc, 102.0)
        self.assertEqual(self.fact(self.father), self.MARRIED)
        self.assertEqual(self.fact(self.suitor, 'fact_maras_left_behind'), self.LEFT)


if __name__ == '__main__':
    unittest.main()
