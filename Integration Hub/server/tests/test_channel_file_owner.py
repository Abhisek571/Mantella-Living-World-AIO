"""The channel script (MLW_Channel.psc) on a made-up game: npc/<6 digits>.json is shared by NPCs of different plugins whose
base ids end alike. A module's refresh (MLW_RefreshNpc) for someone in no talk must not take the file from the NPC who may
be in one (it would empty it); someone in the talk takes it as a join does.
Run with a Python 3.11: test_channel_file_owner.py <repo server dir>"""
import re
import sys
from pathlib import Path

SERVER = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import script_sim  # noqa: E402

SOURCE = SERVER.parent / 'Source' / 'Scripts' / 'MLW_Channel.psc'
FILE = 'MantellaLivingWorld/npc/002F99.json'
TALKER = {'base_full': '2A002F99', 'name': 'Suyeon', 'fact_saved': '90|-1|3|Saved once.'}


class Npc(script_sim.papyrus_sim.Person):
    def GetActorBase(self): return self


def refresh(file, in_talk):
    """What the file holds after a refresh for Patra (2B002F99)."""
    source = SOURCE.read_text(encoding='utf-8').replace('\r', '')
    event = re.search(r'(?ms)^Event OnRefreshNpc\(.*?^EndEvent', source)[0]
    game = script_sim.start({'MLW_Channel': script_sim.functions(SOURCE, ['ClaimFile', 'FileIsOthers', 'BaseId', 'Hex']) + event}, {})
    channel = game.MLW_Channel
    game.files.ClearAll = lambda path: game.files.copy(path).clear()

    def write(npc, base_id):  # the fields themselves are not looked at here
        channel.ClaimFile(npc, channel.DIR + 'npc/' + base_id + '.json')
        game.files.SetStringValue(FILE, 'name', npc.name)
    channel.__dict__.update(DIR='MantellaLivingWorld/', WriteNpcChanging=write, InMantellaTalk=lambda npc: in_talk)
    game.files.disk[FILE] = dict(file)
    channel.OnRefreshNpc(Npc(game, 'Patra', 0x2B002F99))
    return dict(game.files.copy(FILE))


FAILS = []
def check(name, got, want):
    print(('PASS ' if got == want else 'FAIL ') + name + ('' if got == want else f'  -> {got}'))
    if got != want:
        FAILS.append(name)


check("in no talk: another NPC's file is left alone", refresh(TALKER, in_talk=False), TALKER)
check("in the talk: takes the file, the other one's values go", refresh(TALKER, in_talk=True), {'base_full': '2B002F99', 'name': 'Patra'})
for name, owner in (('her own file', {'base_full': '2B002F99'}), ('a file of an older version, without an owner', {})):
    check(f'in no talk: {name} is refreshed', refresh({**owner, 'rank': 1}, in_talk=False), {'base_full': '2B002F99', 'rank': 1, 'name': 'Patra'})
print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
