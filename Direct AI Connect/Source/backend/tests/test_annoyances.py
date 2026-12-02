"""Offline tests: the optional annoyances.json overrides (src/conversation/annoyances.py) for the settings
"Group Talks: Earshot and Whispers", "Fights: Short Replies" and "Group Talks: Followers Join", and where each is read.
Run with a Python 3.11: test_annoyances.py <repo Source/backend dir>"""
import ast, importlib.util, json, os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as NS

BACKEND = Path(sys.argv[1]).resolve()
ROOT = BACKEND.parent.parent
FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)

spec = importlib.util.spec_from_file_location('annoyances', BACKEND / 'src/conversation/annoyances.py')
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)

def config(values=None):
    """A Mantella config whose yes/no settings are `values` (missing = False)."""
    values = values or {}
    return NS(definitions=NS(get_bool_value=lambda key: values.get(key, False)))

# ---------- parsing ----------
check('the three keys', A.OVERRIDE_KEYS == ('group_earshot', 'combat_short_replies', 'group_followers'))
check('JsonUtil int section', A.parse_overrides({'int': {'group_earshot': 0, 'combat_short_replies': 1}})
      == {'group_earshot': False, 'combat_short_replies': True})
check('flat file and true/false also taken', A.parse_overrides({'group_followers': False, 'group_earshot': True})
      == {'group_followers': False, 'group_earshot': True})
check('keys in any case (PapyrusUtil may lower or keep them)', A.parse_overrides({'int': {'Group_Followers': 0}}) == {'group_followers': False})
check('unknown keys and non-number values ignored',
      A.parse_overrides({'int': {'other': 1, 'group_earshot': '0', 'combat_short_replies': None, 'group_followers': 2.0}}) == {})
check('not a dict: nothing', A.parse_overrides([1, 2]) == {} and A.parse_overrides(None) == {})
check('any non-zero number is on', A.parse_overrides({'int': {'group_earshot': 5}}) == {'group_earshot': True})

# ---------- reading the file ----------
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, 'annoyances.json')
    check('missing file: no overrides', A.read_overrides(path) == {})
    check('missing file: Mantella setting wins (on and off)',
          A.setting_on(config({'group_earshot': True}), 'group_earshot', path) is True
          and A.setting_on(config({'group_earshot': False}), 'group_earshot', path) is False)
    check('missing file, setting unreadable: on', A.setting_on(NS(), 'combat_short_replies', path) is True)

    Path(path).write_text(json.dumps({'int': {'group_earshot': 0, 'combat_short_replies': 1}}), encoding='utf-8')
    check('override off beats Mantella on', A.setting_on(config({'group_earshot': True}), 'group_earshot', path) is False)
    check('override on beats Mantella off', A.setting_on(config({}), 'combat_short_replies', path) is True)
    check('key missing from the file: Mantella setting', A.setting_on(config({'group_followers': False}), 'group_followers', path) is False)
    check('override used even when the config cannot be read', A.setting_on(NS(), 'group_earshot', path) is False)

    Path(path).write_text(json.dumps({'int': {'group_earshot': 1, 'combat_short_replies': 1, 'group_followers': 0}}), encoding='utf-8')
    os.utime(path, ns=(10**18, 10**18))  # a new time on disk even within the file system's time step
    check('file changed on disk: read again', A.read_overrides(path) == {'group_earshot': True, 'combat_short_replies': True,
                                                                       'group_followers': False}, A.read_overrides(path))
    got = A.read_overrides(path); got['group_earshot'] = False
    check('callers get a copy', A.read_overrides(path)['group_earshot'] is True)

    Path(path).write_bytes(b'\xef\xbb\xbf{"int": {"group_followers": 1}}')
    os.utime(path, ns=(2 * 10**18, 2 * 10**18))
    check('UTF-8 with BOM read', A.read_overrides(path) == {'group_followers': True})

    Path(path).write_text('{"int": {"group_earshot": 0', encoding='utf-8')  # half written
    os.utime(path, ns=(3 * 10**18, 3 * 10**18))
    check('half-written file: no overrides, Mantella setting', A.read_overrides(path) == {}
          and A.setting_on(config({'group_earshot': True}), 'group_earshot', path) is True)
    Path(path).write_bytes(b'\xff\xfe\x00bad')
    os.utime(path, ns=(4 * 10**18, 4 * 10**18))
    check('not text: no overrides', A.read_overrides(path) == {})

check('default file: SKSE/Plugins/StorageUtilData/MantellaLivingWorld/annoyances.json from the MantellaSoftware folder',
      Path(A.DEFAULT_PATH).parts == ('..', 'StorageUtilData', 'MantellaLivingWorld', 'annoyances.json'))

# ---------- where each setting is read ----------
conv = (BACKEND / 'src/conversation/conversation.py').read_text(encoding='utf-8')
check('earshot goes through the override', 'return setting_on(config, EARSHOT_SETTING)' in conv)
check('short replies go through the override, read once per reply',
      'self.__busy_cap_on = setting_on(self.__context.config, COMBAT_SETTING)' in conv
      and 'beyond_busy_cap(next_sentence, self.__reply_sentence_counts, self.__busy_cap_on)' in conv)
game = (BACKEND / 'src/game_manager.py').read_text(encoding='utf-8')
check('start reply tells the game whether followers join',
      "GROUP_FOLLOWERS_SETTING = 'group_followers'" in game and "KEY_GROUP_FOLLOWERS = 'lw_group_followers'" in game
      and 'KEY_GROUP_FOLLOWERS: setting_on(self.__config, GROUP_FOLLOWERS_SETTING)' in game)
psc = (ROOT / 'Scripts/Source/MantellaConversation.psc').read_text(encoding='utf-8')
check('Papyrus reads the same reply key, missing = yes', 'SKSE_HTTP.getBool(handle, "lw_group_followers", true)' in psc)

defs = ast.parse((BACKEND / 'src/config/definitions/action_definitions.py').read_text(encoding='utf-8'))
def setting(getter):
    func = next(f for f in ast.walk(defs) if isinstance(f, ast.FunctionDef) and f.name == getter)
    call = next(n for n in ast.walk(func) if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'ConfigValueBool')
    return call.args[0].value, call.args[1].value, call.args[3].value
check('Followers Join: bool, key group_followers, on by default',
      setting('get_group_followers_config_value') == ('group_followers', 'Group Talks: Followers Join', True))
check('Short Replies: bool, key combat_short_replies, on by default',
      setting('get_combat_short_replies_config_value') == ('combat_short_replies', 'Fights: Short Replies', True))
check('override keys = Mantella setting keys', {setting(g)[0] for g in ('get_group_earshot_config_value', 'get_group_followers_config_value',
                                                                        'get_combat_short_replies_config_value')} == set(A.OVERRIDE_KEYS))

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
