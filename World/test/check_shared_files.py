"""Two NPCs of different plugins whose base ids end in the same 6 digits share one npc/<id>.json: the file belongs to the one
the Integration Hub gave it to (base_full). World's own code (MLWW_Facts.Sync, MLWW_Trade.WriteCarry) runs here on a
made-up game (the Hub's script_sim.py): it never writes the other one's file, and sends no refresh for it.
usage: py -3 test/check_shared_files.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checklib  # noqa: E402
from checklib import check  # noqa: E402
sys.path.insert(0, str(ROOT.parent / 'Integration Hub' / 'server' / 'tests'))
import script_sim  # noqa: E402

SCRIPTS = ROOT / 'Source' / 'Scripts'
FILE = 'MantellaLivingWorld/npc/002F99.json'
Namespace = script_sim.papyrus_sim.Namespace


class Npc(script_sim.papyrus_sim.Person):
    def GetActorBase(self): return self
    def IsUnique(self): return True


def world(file):
    sent = []
    sources = {'MLWW_Facts': script_sim.functions(SCRIPTS / 'MLWW_Facts.psc', ['Sync', 'Put', 'DayOf', 'Latest']),
               'MLWW_Trade': script_sim.functions(SCRIPTS / 'MLWW_Trade.psc', ['WriteCarry']),
               'MLWW_Util': script_sim.functions(SCRIPTS / 'MLWW_Util.psc', ['BaseId', 'Hex', 'FileIsOthers'])}
    game = script_sim.start(sources, {}, ModEvent=Namespace(Create=lambda name: 1, PushForm=lambda handle, npc: sent.append(npc.name),
                                                            Send=lambda handle: True))
    nothing = lambda *a: ''
    game.MLWW_Facts.__dict__.update(
        Care=lambda npc, player: f'{npc.name} was saved.', Together=nothing, Customer=nothing, MLWW_Loans=Namespace(Text=nothing),
        MLWW_LoanMod=Namespace(TermsText=nothing), MLWW_DebtText=Namespace(Debts=nothing, Contracts=nothing))
    game.MLWW_Util.PlayerName = lambda: 'Kai'
    game.MLWW_Trade.__dict__.update(DIR='MantellaLivingWorld/npc/', MAX_CARRY=5, Gold=lambda: None, Best=lambda *a: 'ring', Chest=lambda npc: None,
                                    WriteWares=nothing)
    game.files.disk[FILE] = dict(file)
    return game, sent


def run(file):
    """Patra (2B002F99): her numbers change and her pack is read, with this in the shared file."""
    game, sent = world(file)
    patra = Npc(game, 'Patra', 0x2B002F99, gold=40)
    game.MLWW_Facts.Sync(patra)
    after_sync = dict(game.files.disk[FILE])
    game.MLWW_Trade.WriteCarry(patra)
    return after_sync, game.files.disk[FILE], sent


suyeon = {'base_full': '2A002F99', 'name': 'Suyeon', 'carry_gold': 7}
after_sync, after_carry, sent = run(suyeon)
check("facts: the other NPC's file is not written", after_sync == suyeon, after_sync)
check('...and no refresh is sent, which would hand the file over', not sent, sent)
check("what she carries is not written into it either", after_carry == suyeon, after_carry)
for name, file in (('her own file', {'base_full': '2B002F99'}), ('a file of an older version, without an owner', {})):
    after_sync, after_carry, sent = run(file)
    check(f'{name}: the facts are written', after_sync.get('fact_saved') == '-1|-1|3|Patra was saved.' and sent == ['Patra'], name)
    check(f'{name}: what she carries is written', after_carry.get('carry_gold') == 40, name)
print(f'\n{checklib.fails} failed')
sys.exit(1 if checklib.fails else 0)
