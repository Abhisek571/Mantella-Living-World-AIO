"""Offline tests for the group talk action check: a gated action goes to the game only when the NPC doing it (the
action's "speaker", from Direct AI Connect's check_actions hook) may use it (action_filter.refused_for_speaker,
action_filter.action_names, living_world._check_actions and its registration).
Run with a Python 3.11: test_action_speaker_gate.py <repo server dir>"""
import json, logging, sys, tempfile
from pathlib import Path

SERVER = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(SERVER))
import living_world as LW
from living_world import action_filter

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)[:500]) if not cond else ''))
    if not cond:
        FAILS.append(name)


class Logs(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


logs = Logs()
logging.getLogger('Mantella').addHandler(logs)

GATES = {'NpcSex': 'close', 'Inventory': 'follower', 'Kiss': 'adult'}
NAMES = {'mantella_npc_sex': 'NpcSex', 'mantella_npc_inventory': 'Inventory', 'mantella_mlww_trade': 'Trade',
         'mantella_kiss': 'Kiss'}
mjoll = {'name': 'Mjoll', 'minor': 0, 'close': 2, 'follower': 1}
guard = {'name': 'Drivers Guild Guard', 'minor': 0, 'close': 0, 'follower': 0}
SPEAKERS = [mjoll, guard]

def act(identifier, speaker=None, **arguments):
    action = {'identifier': identifier}
    if arguments:
        action['arguments'] = arguments
    if speaker:
        action['speaker'] = speaker
    return action

def refused(actions, speakers=SPEAKERS, default=None):
    return [a['identifier'] for a in action_filter.refused_for_speaker(actions, speakers, GATES, NAMES, default)]

# --- refused_for_speaker -------------------------------------------------------------------------------------------------
check('gated action, speaker may not use it: refused', refused([act('mantella_npc_sex', 'Drivers Guild Guard')]) == ['mantella_npc_sex'])
check('gated action, speaker may use it: kept', refused([act('mantella_npc_sex', 'Mjoll')]) == [])
check('gated action, no speaker: kept (unchanged behaviour)', refused([act('mantella_npc_sex')]) == [])
check('ungated action, any speaker: kept', refused([act('mantella_mlww_trade', 'Drivers Guild Guard', kind='ask_gold')]) == [])
check('unknown action (no file): kept', refused([act('mantella_other', 'Drivers Guild Guard')]) == [])
check('speaker matched ignoring case', refused([act('mantella_npc_inventory', 'mjoll')]) == [])
check('numbered second NPC of a name ("Drivers Guild Guard 1") is that NPC', refused([act('mantella_npc_inventory', 'Drivers Guild Guard 1')]) == ['mantella_npc_inventory'])
check('speaker not among the speakers: refused (fail closed)', refused([act('mantella_npc_inventory', 'Nazeem')]) == ['mantella_npc_inventory'])
check('no speakers known: a named gated action is refused', refused([act('mantella_npc_inventory', 'Mjoll')], speakers=[]) == ['mantella_npc_inventory'])
check("default speaker (a spoken line's NPC) is used when the action names nobody",
      refused([act('mantella_npc_sex')], default='Drivers Guild Guard') == ['mantella_npc_sex'])
check("the action's own speaker wins over the default", refused([act('mantella_npc_sex', 'Mjoll')], default='Drivers Guild Guard') == [])
child = {'name': 'Lucia', 'minor': 1}
check('adult action refused while a child is in the talk, even for an adult', refused([act('mantella_kiss', 'Mjoll')], speakers=[mjoll, child]) == ['mantella_kiss'])
check('adult action kept for an adult when everyone is an adult', refused([act('mantella_kiss', 'Mjoll')]) == [])
mixed = [act('mantella_npc_sex', 'Drivers Guild Guard'), act('mantella_mlww_trade', 'Drivers Guild Guard', kind='give_gold'), act('mantella_npc_inventory', 'Mjoll')]
check('only the refused one is listed, in order', refused(mixed) == ['mantella_npc_sex'])

# --- action_names: identifier -> tool name from the action files ------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    (d / 'a.json').write_text(json.dumps({'identifier': 'npc_inventory', 'name': 'Inventory'}), encoding='utf-8')
    (d / 'b.json').write_text(json.dumps([{'identifier': 'mantella_npc_sex', 'name': 'NpcSex', 'lw_gate': 'close'}]), encoding='utf-8')
    (d / 'c.json').write_text(json.dumps({'name': 'NoIdentifier'}), encoding='utf-8')
    names = action_filter.action_names(str(d))
    check('names: identifier gets the mantella_ prefix as the game sees it', names.get('mantella_npc_inventory') == 'Inventory', names)
    check('names: read from a file holding a list', names.get('mantella_npc_sex') == 'NpcSex', names)
    check('names: an action without identifier is left out', 'NoIdentifier' not in names.values(), names)
    check('gates still loaded as before', action_filter.load_gates(str(d)) == {'NpcSex': 'close'})
    check('names: another folder gives its own names', action_filter.action_names(str(d / 'missing')) == {})

# --- living_world._check_actions (the hook) ---------------------------------------------------------------------------------
real = (LW.settings.load, LW._action_speakers, LW._gates, action_filter.action_names, action_filter.load_gates)
try:
    LW._action_speakers = lambda: SPEAKERS
    LW._gates = lambda: GATES
    action_filter.action_names = lambda *a: NAMES
    LW.settings.load = lambda: dict(LW.settings.DEFAULTS, action_filter=True)
    logs.lines.clear()
    sent = [act('mantella_npc_sex', 'Drivers Guild Guard'), act('mantella_mlww_trade', 'Bjorlam', kind='ask_gold', amount=50)]
    out = LW._check_actions(sent, {'default_speaker': None})
    check('hook: the refused action is dropped, the others kept', [a['identifier'] for a in out] == ['mantella_mlww_trade'], out)
    check('hook: the drop is logged with who', any('mantella_npc_sex not sent: Drivers Guild Guard may not use it' in l for l in logs.lines), logs.lines)
    check('hook: allowed action kept', LW._check_actions([act('mantella_npc_sex', 'Mjoll')], {}) == [act('mantella_npc_sex', 'Mjoll')])
    check('hook: no speaker kept', LW._check_actions([act('mantella_npc_sex')], None) == [act('mantella_npc_sex')])
    check('hook: default speaker from ctx', LW._check_actions([act('mantella_npc_sex')], {'default_speaker': 'Drivers Guild Guard'}) == [])
    LW.settings.load = lambda: dict(LW.settings.DEFAULTS, action_filter=False)
    check('hook: action filter off: everything goes, as the offer does', len(LW._check_actions(sent, {})) == 2)
    LW.settings.load = lambda: dict(LW.settings.DEFAULTS, action_filter=True)
    def broken():
        raise OSError('speaker file half-written')
    LW._action_speakers = broken
    action_filter.load_gates = lambda *a: {'NpcSex': 'close'}
    logs.lines.clear()
    out = LW._check_actions([act('mantella_npc_sex', 'Mjoll'), act('mantella_npc_inventory', 'Mjoll'), act('mantella_mlww_trade', 'Mjoll')], {})
    check('hook: on an error no gated action is sent (fail closed; settings gates for stock actions too)',
          [a['identifier'] for a in out] == ['mantella_mlww_trade'], out)
    check('hook: the error is logged', any('the action check failed' in l for l in logs.lines), logs.lines)
finally:
    LW.settings.load, LW._action_speakers, LW._gates, action_filter.action_names, action_filter.load_gates = real

# --- registration: a newer Direct AI Connect gets the hook, an older one still registers ------------------------------------
class Api:
    def __init__(self, hooks):
        self.hooks, self.got = hooks, {}

    def on(self, hook, fn):
        if hook not in self.hooks:
            raise ValueError(hook)
        self.got[hook] = fn

    def usage_log(self):
        return []

from living_world import lw_state
lw_state.DATA_DIR = tempfile.mkdtemp()  # register writes files of its own; never into a real folder
LW.embed.use(None)  # no memory search model here, and never a download from a test
started = (LW.update_check.check_in_background, LW.characters.write_game_flags, LW._start_memory_model, LW.server_status.start,
           LW.menu_dialogue.start_overflow_watch)
try:
    LW.update_check.check_in_background = LW.characters.write_game_flags = LW._start_memory_model = LW.server_status.start = \
        LW.menu_dialogue.start_overflow_watch = lambda *a, **k: None
    base = {'system_parts', 'filter_tools', 'extra_user_text', 'summarize', 'memory_text', 'conversation_limit', 'ui_page'}
    old, new = Api(base), Api(base | {'check_actions'})
    LW.register(old)
    LW.register(new)
    check('register: an older Direct AI Connect (no check_actions) still registers', 'check_actions' not in old.got and 'filter_tools' in old.got)
    check('register: a newer one gets the action check', new.got.get('check_actions') is LW._check_actions)
finally:
    (LW.update_check.check_in_background, LW.characters.write_game_flags, LW._start_memory_model, LW.server_status.start,
     LW.menu_dialogue.start_overflow_watch) = started

print(f'\n{len(FAILS)} failed' if FAILS else '\nall passed')
sys.exit(1 if FAILS else 0)
