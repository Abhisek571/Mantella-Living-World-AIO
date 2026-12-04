"""The game's side of world knowledge (MLWK_Checks.psc), run on a made-up game (the OStim Expansion tests' script_sim.py):
whose lists stay in knowledge_checked.json when another NPC joins."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "OStim Expansion", "test"))
import script_sim  # noqa: E402
from script_sim import Array, Namespace  # noqa: E402

PARTICIPANTS = (0x06FE24, "Mantella.esp")
CHECKED = "MantellaLivingWorld/knowledge_checked.json"
CHECKS = "MantellaLivingWorld/knowledge_checks.json"
GUILD = (0x01, "Skyrim.esm")


class Npc:
    def __init__(self, form_id):
        self.form_id, self.factions = form_id, {"guild"}

    def GetActorBase(self): return self
    def GetLeveledActorBase(self): return self
    def GetFormID(self): return self.form_id
    def GetBaseActorValue(self, name): return 15.0
    def GetSpellCount(self): return 0
    def IsInFaction(self, faction): return faction in self.factions


class ListFiles(script_sim.Files):
    """JsonUtil's string lists too: {file: {list name: [texts]}}."""

    def __init__(self):
        super().__init__()
        self.lists = {CHECKED: {}, CHECKS: {"faction_keys": ["guild"], "faction_ids": [GUILD[0]], "faction_plugins": [GUILD[1]]}}

    def _list(self, file, name): return self.lists.get(file, {}).get(name, [])
    def StringListCount(self, file, name): return len(self._list(file, name))
    def StringListGet(self, file, name, index): return self._list(file, name)[index]
    def StringListAdd(self, file, name, text, duplicate=True): self.lists[file].setdefault(name, []).append(text)
    def StringListClear(self, file, name): self.lists[file].pop(name, None)
    def PathMembers(self, file, path): return Array(self.lists[file])
    def UnsetIntValue(self, file, key): self.files.get(file, {}).pop(key.lower(), None)
    IntListGet = StringListGet


class ListsOfATalk(unittest.TestCase):
    def setUp(self):
        self.files = ListFiles()
        self.game = script_sim.load(os.path.join(ROOT, "Source", "Scripts"), ["MLWK_Checks"], JsonUtil=self.files)
        self.game.forms.update({PARTICIPANTS: "talking", GUILD: "guild"})
        self.lydia, self.belethor = Npc(0x0A2C8E), Npc(0x013BA1)

    def join(self, npc, seconds_later=0.0):
        self.game.real += seconds_later
        npc.factions.add("talking")
        self.game.MLWK_Checks.OnNpcAdded(npc)

    def kept(self):
        return sorted(name for name in self.files.lists[CHECKED] if name.startswith("factions:"))

    def test_npc_still_in_the_talk_keeps_their_lists(self):
        self.join(self.lydia)
        self.join(self.belethor, seconds_later=360.0)
        self.assertEqual(self.kept(), ["factions:013BA1", "factions:0A2C8E"])

    def test_npc_who_left_loses_them_after_five_minutes(self):
        self.join(self.lydia)
        self.lydia.factions.discard("talking")
        self.join(self.belethor, seconds_later=200.0)
        self.assertEqual(self.kept(), ["factions:013BA1", "factions:0A2C8E"])
        self.join(self.belethor, seconds_later=200.0)
        self.assertEqual(self.kept(), ["factions:013BA1"])

    def test_lists_noted_before_the_actor_was_kept_go_by_time(self):
        self.join(self.lydia)
        self.game.storage.data.pop(("o", None, "mlwk_listwho_0a2c8e"), None)
        self.join(self.belethor, seconds_later=360.0)
        self.assertEqual(self.kept(), ["factions:013BA1"])

    def test_without_the_faction_lists_go_by_time(self):
        del self.game.forms[PARTICIPANTS]
        self.join(self.lydia)
        self.join(self.belethor, seconds_later=360.0)
        self.assertEqual(self.kept(), ["factions:013BA1"])


class Cell:
    """GetNumRefs and GetNthRef go by the type of a reference's base object, as in the game (43 = NPC; 62, the type of the
    placed actor itself, finds nobody)."""

    def __init__(self, actors): self.of_type = {43: actors}
    def GetNumRefs(self, kind): return len(self.of_type.get(kind, []))
    def GetNthRef(self, index, kind): return self.of_type[kind][index]


class PlacesWithYou(unittest.TestCase):
    def test_a_teammate_nearby_gets_the_place(self):
        game = script_sim.load(os.path.join(ROOT, "Source", "Scripts"), ["MLWK_Checks"], JsonUtil=ListFiles())
        mates = [Namespace(IsPlayerTeammate=lambda teammate=teammate: teammate, IsDead=lambda: False, GetDistance=lambda other: 200.0)
                 for teammate in (True, False)]
        game.player.GetParentCell = lambda: Cell([game.player, *mates])
        noted = []
        game.MLWK_Checks.AddVisit = lambda mate, place: noted.append((mate, place))
        game.MLWK_Checks.NoteVisits(Namespace(GetName=lambda: "Bleak Falls Barrow"))
        self.assertEqual(noted, [(mates[0], "Bleak Falls Barrow")])


if __name__ == "__main__":
    unittest.main()
