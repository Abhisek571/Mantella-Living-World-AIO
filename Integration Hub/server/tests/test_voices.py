"""Offline tests for the clear Mantella voices setting (server/living_world/voices.py): settings.json keeps it, voices.json
hands it to Direct AI Connect's backend (Direct AI Connect/Source/backend/src/clear_voices.py reads it).
Run with a Python 3.11: test_voices.py <repo server dir>"""
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import lw_state, settings, voices

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


repo = SERVER.resolve().parent.parent
spec = importlib.util.spec_from_file_location('clear_voices', repo / 'Direct AI Connect' / 'Source' / 'backend' / 'src' / 'clear_voices.py')
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)

check('on by default', settings.DEFAULTS['clear_mantella_voices'] is True)
check('file and key names are the ones the backend reads',
      voices.FILE == os.path.basename(backend.DEFAULT_SETTINGS_PATH) and voices.KEY == backend.SETTING_KEY)
check('same channel folder as the backend', os.path.normpath(backend.DEFAULT_SETTINGS_PATH).split(os.sep)[-3:-1]
      == ['StorageUtilData', 'MantellaLivingWorld'])

with tempfile.TemporaryDirectory() as tmp:
    lw_state.DATA_DIR = tmp
    path = os.path.join(tmp, voices.FILE)
    settings_path = os.path.join(tmp, 'settings.json')

    check('missing file reads as on', voices.game_value() is True)
    check('default (on) writes no file', not voices.sync(settings.load(settings_path)) and not os.path.exists(path))

    check('off is written', voices.write(False))
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    check('PapyrusUtil int block', data == {'int': {'clear_voices': 0}}, data)
    check('the backend reads it as off', backend.setting_on(path) is False)
    check('same value again: not rewritten', not voices.write(False))

    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'int': {'clear_voices': 0, 'other': 5}, 'string': {'note': 'kept'}}, f)
    os.utime(path, ns=(10**18, 10**18))
    check('on is written', voices.write(True))
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    check('other keys kept', data == {'int': {'clear_voices': 1, 'other': 5}, 'string': {'note': 'kept'}}, data)
    os.utime(path, ns=(2 * 10**18, 2 * 10**18))
    check('the backend reads it as on', backend.setting_on(path) is True)

    check('save_setting stores the setting and writes the file', voices.save_setting(False, settings_path)
          and settings.load(settings_path)['clear_mantella_voices'] is False and voices.game_value() is False)
    check('save_setting keeps the other settings', settings.load(settings_path)['memory_budget'] == settings.DEFAULTS['memory_budget'])
    check('sync after a load follows settings.json', voices.save_setting(True, settings_path) and voices.game_value() is True)
    with open(settings_path, 'w', encoding='utf-8') as f:
        json.dump({'clear_mantella_voices': 'no'}, f)
    check('a broken value in settings.json falls back to on', settings.load(settings_path)['clear_mantella_voices'] is True)

    with open(path, 'w', encoding='utf-8') as f:
        f.write('{broken')
    os.utime(path, ns=(3 * 10**18, 3 * 10**18))
    check('a broken file reads as on (as the backend reads it)', voices.game_value() is True and backend.setting_on(path) is True)

    lw_state.DATA_DIR = os.path.join(path, 'not-a-folder')  # a file in the way: the write fails
    check('a failed write returns False and does not raise', voices.write(False) is False)

init = (SERVER / 'living_world' / '__init__.py').read_text(encoding='utf-8')
check('the Hub hands the setting over at start', 'voices.sync(settings.load())' in init)

# test_settings_save_writes_game_file: the Settings page's Save also hands the choice to the Mantella side
_ui = (Path(__file__).resolve().parent.parent / 'living_world' / 'ui_tab.py').read_text(encoding='utf-8')
_save = _ui[_ui.index('settings.save(settings_path, new)'):]
check('Settings save also writes voices.json', _save.find('voices.sync(new)') != -1 and _save.find('voices.sync(new)') < _save.find('return '))

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
