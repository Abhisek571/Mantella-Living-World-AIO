"""The talk counter script (MLW_Timeline.psc) on a made-up game: conversation.json is shared by all saves, so after loading
another save it must tell that save's line of talks before the first talk starts.
Run with a Python 3.11: test_timeline_script.py <repo server dir>"""
import sys
from pathlib import Path

SERVER = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import script_sim  # noqa: E402

SOURCE = SERVER.parent / 'Source' / 'Scripts' / 'MLW_Timeline.psc'
FILE = 'MantellaLivingWorld/conversation.json'
OTHER_SAVE = {'talk_seq': 9, 'talk_id': '', 'talk_parent': '8-other', 'talk_open': 0, 'talk_time': 3.3, 'player': 'Kai', 'day': 3}
THIS_SAVE = {'MLW_TalkSeq': 3, 'MLW_TalkLast': '2-mine', 'MLW_TalkTime': 3.5}

FAILS = []
def check(name, got, want):
    print(('PASS ' if got == want else 'FAIL ') + name + ('' if got == want else f'  -> {got}'))
    if got != want:
        FAILS.append(name)


def after_loading(file, saved, talking=False):
    """(what the file holds, whether it was written) once a save with these values is loaded."""
    conversation = script_sim.papyrus_sim.Namespace(IsRunning=lambda: talking)
    game = script_sim.start({'MLW_Timeline': script_sim.functions(SOURCE, ['Loaded', 'Close', 'Write'])},
                            {'Mantella.esp': {0x03D41A: conversation}})
    for key, value in saved.items():
        kind = {int: 'Int', float: 'Float', str: 'String'}[type(value)]
        getattr(game.storage, f'Set{kind}Value')(None, key, value)
    game.files.disk[FILE] = dict(file)
    game.MLW_Timeline.Loaded(FILE)
    held = game.files.disk[FILE]
    return {key: held.get(key) for key in ('talk_seq', 'talk_id', 'talk_parent', 'talk_open')}, held != file


mine = {'talk_seq': 3, 'talk_id': '', 'talk_parent': '2-mine', 'talk_open': 0}
check("another save's line: this save's is written", after_loading(OTHER_SAVE, THIS_SAVE), (mine, True))
check('already this line: nothing is written', after_loading({**OTHER_SAVE, **mine}, THIS_SAVE), (mine, False))
middle = {**THIS_SAVE, 'MLW_TalkOpen': 1, 'MLW_TalkId': '3-cut'}
check('saved in the middle of a talk: that talk is over', after_loading(OTHER_SAVE, middle),
      ({'talk_seq': 4, 'talk_id': '', 'talk_parent': '3-cut', 'talk_open': 0}, True))
running = {'talk_seq': 3, 'talk_id': '3-cut', 'talk_parent': '2-mine', 'talk_open': 1}
check('a door in the middle of a talk: the talk goes on', after_loading({**OTHER_SAVE, **running}, middle, talking=True), (running, False))
check('a save from before the counter', after_loading(OTHER_SAVE, {}), ({'talk_seq': 1, 'talk_id': '', 'talk_parent': '', 'talk_open': 0}, True))
print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
