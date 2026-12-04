"""Offline tests for the MCM's Annoyances page: the lookup table in MLW_Annoyances.psc against every module's real
switches (globals in their plugin YAML, keys their Papyrus reads), the annoyances.json bridge keys against Mantella's
side (Direct AI Connect) and this server, the nine group globals, the MCM page, and the server's overrides.
Run with a Python 3.11: test_annoyances.py <repo server dir>"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import annoyances, lw_state, memory

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


HUB = SERVER.resolve().parent
REPO = HUB.parent
HUB_PLUGIN = 'Mantella Living World - Integration Hub.esp'
SCRIPT = (HUB / 'Source' / 'Scripts' / 'MLW_Annoyances.psc').read_text(encoding='utf-8')
BRIDGE = 'MantellaLivingWorld/annoyances.json'
CONSENT = ('MAE_AskBeforeScene', 'MLW_NeverForceStart', 'MLWQ_AskQuestLines')  # never in any group
GROUP_GLOBALS = ['Walkups', 'Followers', 'Scenes', 'Favour', 'Money', 'Reminders', 'Hearing', 'Gossip', 'Grudges']
GROUP_FORMS = [0x811, 0x812, 0x813, 0x814, 0x815, 0x816, 0x817, 0x819, 0x81A]  # 0x818 is MLW_Chattiness
DEFAULT_OFF = {'favour'}


def function_body(source: str, name: str) -> str:
    match = re.search(rf'^(?:\w[\w\[\]]* )?Function {name}\(.*?^EndFunction', source, re.S | re.M)
    return match.group(0) if match else ''


def papyrus_strings(body: str) -> dict:
    """Local string variables of a function: name -> value (concatenations of literals and earlier variables)."""
    values = {}
    for name, expr in re.findall(r'^\s*string (\w+) = (.+)$', body, re.M):
        values[name] = evaluate(expr, values)
    return values


def evaluate(expr: str, values: dict) -> str:
    out = ''
    for part in expr.split(' + '):
        part = part.strip()
        out += part[1:-1] if part.startswith('"') else values[part]
    return out


def table_rows() -> list:
    body = function_body(SCRIPT, 'Rows')
    values = papyrus_strings(body)
    size = int(re.search(r'new string\[(\d+)\]', body).group(1))
    found = sorted((int(i), evaluate(expr, values)) for i, expr in re.findall(r'^\s*rows\[(\d+)\] = (.+)$', body, re.M))
    return size, found


def groups() -> list:
    body = function_body(SCRIPT, 'Groups')
    return [value.split('|') for _, value in sorted((int(i), v) for i, v in re.findall(r'groups\[(\d+)\] = "(.+)"', body))]


def module_folders() -> dict:
    """plugin -> module folder, from each module's own Spriggit header."""
    out = {}
    for header in REPO.glob('*/esp/RecordData.yaml'):
        match = re.search(r'^ModKey: (.+)$', header.read_text(encoding='utf-8'), re.M)
        if match:
            out[match.group(1).strip()] = header.parent.parent
    return out


def papyrus_sources(folder: Path) -> str:
    return '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in (folder / 'Source' / 'Scripts').glob('*.psc'))


def dac_override_keys() -> tuple:
    text = (REPO / 'Direct AI Connect' / 'Source' / 'backend' / 'src' / 'conversation' / 'annoyances.py').read_text(encoding='utf-8')
    keys = re.search(r'OVERRIDE_KEYS = \(([^)]*)\)', text).group(1)
    path = re.search(r"DEFAULT_PATH = os.path.join\(([^)]*)\)", text).group(1)
    return tuple(re.findall(r"'(\w+)'", keys)), '/'.join(re.findall(r"'([^']+)'", path))


SIZE, ROWS = table_rows()
GROUPS = groups()
FOLDERS = module_folders()

# test_table_shape
check('rows are numbered 0..n-1 with no gap', [i for i, _ in ROWS] == list(range(len(ROWS))), [i for i, _ in ROWS])
check('the row array has room for every row', len(ROWS) <= SIZE, (len(ROWS), SIZE))
parsed = [row.split('|') for _, row in ROWS]
check('every row has six fields, or a seventh "0"', all(len(r) == 6 or r[6:] == ['0'] for r in parsed), [r for r in parsed if len(r) != 6])
group_names = [g[0] for g in GROUPS]
check('nine groups in the order of their globals', group_names == ['walkups', 'followers', 'scenes', 'favour', 'money', 'reminders', 'hearing', 'gossip', 'grudges'], group_names)
check('the groups match annoyances.GROUPS (names, labels, order, count)', [(g[0], g[1]) for g in GROUPS]
      == [(name, label) for name, label, *_ in annoyances.GROUPS], GROUPS)
check('every row names a known group', all(r[0] in group_names for r in parsed), {r[0] for r in parsed} - set(group_names))
check('every group has at least one switch', all(any(r[0] == g for r in parsed) for g in group_names))
check('kinds are global, json or hub', all(r[1] in ('global', 'json', 'hub') for r in parsed), {r[1] for r in parsed})
check('switch names are unique (each has its own applied record)', len({r[4] for r in parsed}) == len(parsed))
check('on values are whole numbers above 0', all(r[5].isdigit() and int(r[5]) > 0 for r in parsed))
check('consent prompts are in no group', not any(name in SCRIPT for name in CONSENT))
check('the first group global is 0x811', 'Return 0x000811' in function_body(SCRIPT, 'FIRST_GLOBAL'))
check('the groups added later start at 0x819', 'Return 0x000819' in function_body(SCRIPT, 'LATER_GLOBAL')
      and 'Return 7' in function_body(SCRIPT, 'FIRST_GROUPS'))
check('the group globals are looked up through GroupFormId', 'GroupFormId(aiGroup)' in function_body(SCRIPT, 'GroupGlobal'))
check('the row table has 64 places', SIZE == 64, SIZE)

# test_globals_match_module_plugins: the FormID and editor id are the module's own record, and its scripts read it
for group, kind, plugin, where, name, on, *ships_off in parsed:
    if kind != 'global':
        continue
    folder = FOLDERS.get(plugin)
    check(f'{name}: plugin {plugin} is a module of this repo', folder is not None)
    if folder is None:
        continue
    yaml = folder / 'esp' / 'Globals' / f'{name} - {int(where, 16):06X}_{plugin}.yaml'
    check(f'{name}: record at 0x{where} in {plugin}', yaml.is_file(), yaml.name)
    if yaml.is_file():
        text = yaml.read_text(encoding='utf-8')
        check(f'{name}: a short or long global with that editor id', f'EditorID: {name}' in text and 'MutagenObjectType: Global' in text)
        value = re.search(r'^Data: (.+)$', text, re.M)
        check(f'{name}: the seventh field is there when the module ships it off', bool(ships_off) == (not value or float(value.group(1)) == 0), text)
    sources = papyrus_sources(folder)
    check(f'{name}: read by the module', name in sources or re.search(rf'0x0*{where}\b', sources, re.I) is not None)

# test_json_keys_match_module_readers
for group, kind, plugin, where, name, on, *_ in parsed:
    if kind != 'json':
        continue
    folder = FOLDERS.get(plugin)
    check(f'{name}: plugin {plugin} is a module of this repo', folder is not None)
    if folder is None:
        continue
    sources = papyrus_sources(folder)
    check(f'{name}: {plugin} reads {where}', where in sources or (where.split('/')[-1] in sources), where)
    check(f'{name}: {plugin} reads the key', f'"{name}"' in sources)

# test_bridge_keys_match_dac_and_hub
dac_keys, dac_path = dac_override_keys()
hub_rows = {r[4] for r in parsed if r[1] == 'hub'}
check('hub rows use the bridge file and no plugin', all(r[2] == '-' and r[3] == BRIDGE for r in parsed if r[1] == 'hub'))
check("Mantella's side reads the same file", dac_path.endswith(BRIDGE), dac_path)
check('server reads the same file', annoyances.FILE == BRIDGE.split('/')[-1])
check("every key Mantella's side reads has a row", set(dac_keys) <= hub_rows, set(dac_keys) - hub_rows)
check('every key this server reads has a row', set(annoyances.HUB_KEYS) <= hub_rows, set(annoyances.HUB_KEYS) - hub_rows)
check('no bridge key nobody reads', hub_rows <= set(dac_keys) | set(annoyances.HUB_KEYS), hub_rows - set(dac_keys) - set(annoyances.HUB_KEYS))

# test_group_globals_in_hub_plugin: 0x811-0x817 and 0x819-0x81A, defaults, and no other record of any type at those ids
esp = HUB / 'esp'
form_ids = re.findall(r'^FormKey: ([0-9A-F]{6}):', '\n'.join(p.read_text(encoding='utf-8') for p in esp.rglob('*.yaml')), re.M)
check('FormIDs in the Hub plugin are unique', len(form_ids) == len(set(form_ids)), sorted(f for f in form_ids if form_ids.count(f) > 1))
for title, group, form in zip(GROUP_GLOBALS, group_names, GROUP_FORMS):
    fid = f'{form:06X}'
    path = esp / 'Globals' / f'MLW_Annoy{title} - {fid}_{HUB_PLUGIN}.yaml'
    text = path.read_text(encoding='utf-8') if path.is_file() else ''
    check(f'MLW_Annoy{title} at 0x{fid}', f'FormKey: {fid}:{HUB_PLUGIN}' in text and 'GlobalShort' in text)
    check(f'MLW_Annoy{title} default {"off" if group in DEFAULT_OFF else "on"}', f'Data: {0 if group in DEFAULT_OFF else 1}' in text)

# test_mcm_page: valid JSON, one toggle per group bound to its global, each calling a function MLW_MCM has
config_path = HUB / 'MCM' / 'Config' / 'Mantella Living World - Integration Hub' / 'config.json'
try:
    config = json.loads(config_path.read_text(encoding='utf-8'))
except ValueError as e:
    config = {}
    check('MCM config.json is valid JSON', False, e)
mcm_script = (HUB / 'Source' / 'Scripts' / 'MLW_MCM.psc').read_text(encoding='utf-8')
pages = {p.get('pageDisplayName'): p for p in config.get('pages', [])}
# Skyrim keeps one spelling per word: a script that says "quests" turns a page called "Quests" into "quests", and MCM
# Helper then shows it blank (seen live). Only names of two words or more are safe; two old names are kept.
check('MCM page names are no single words', not [n for n in pages if ' ' not in n and n not in ('Overview', 'Troubleshooting')], list(pages))
page = pages.get('Annoyances settings', {})
toggles = [c for c in page.get('content', []) if c.get('type') == 'toggle']
check('Annoyances page with nine toggles', len(toggles) == 9, len(toggles))
shown = [g[0] for g in annoyances.displayed_groups()]
labels = dict((g[0], g[1]) for g in GROUPS)
forms = dict(zip(group_names, GROUP_FORMS))
check('toggles in the display order, labels as in Groups()', [t['text'] for t in toggles] == [labels[g] for g in shown], [t.get('text') for t in toggles])
check('each toggle is bound to its Hub global', [t['valueOptions'] for t in toggles]
      == [{'sourceType': 'GlobalValue', 'sourceForm': f'{HUB_PLUGIN}|{forms[g]:X}'} for g in shown])
new_help = {name: stops for name, _, _, stops in annoyances.GROUPS if name in ('gossip', 'grudges')}
check('the new toggles say what off stops, as on the page', all(any(t['help'] == stops for t in toggles) for stops in new_help.values()))
check('each toggle applies the groups', all(t.get('action') == {'type': 'CallFunction', 'function': 'ApplyAnnoyances'} for t in toggles))
check('every toggle has a description', all(t.get('help') for t in toggles))
called = {c['action']['function'] for p in config.get('pages', []) for c in p.get('content', []) if isinstance(c.get('action'), dict)}
check('every function the menu calls exists in MLW_MCM', all(re.search(rf'^Function {f}\(', mcm_script, re.M) for f in called),
      [f for f in called if not re.search(rf'^Function {f}\(', mcm_script, re.M)])
check('every page fills top to bottom', all(p.get('cursorFillMode') == 'topToBottom' for p in config.get('pages', [])))

# test_applied_on_load_and_close: MLW_Setup.Sync runs after each loading screen and when the MCM closes
setup = (HUB / 'Source' / 'Scripts' / 'MLW_Setup.psc').read_text(encoding='utf-8')
check('applied after loading screens', 'MLW_Annoyances.ApplyAll()' in function_body(setup, 'Sync'))
check('ApplyAnnoyances calls ApplyAll', 'MLW_Annoyances.ApplyAll()' in function_body(mcm_script, 'ApplyAnnoyances'))
check('missing plugins are skipped before any lookup', 'If !PluginLoaded(akRow[2])' in function_body(SCRIPT, 'ApplyRow'))
check('json switches change one key and save (read-modify-write)',
      'JsonUtil.SetIntValue(asFile, asKey' in function_body(SCRIPT, 'WriteJson') and 'JsonUtil.Save(asFile)' in function_body(SCRIPT, 'WriteJson'))
check('an allowed group never lowers a raised number', 'ElseIf JsonUtil.GetIntValue(asFile, asKey, aiOn) == 0' in function_body(SCRIPT, 'WriteJson'))

# test_server_overrides
with tempfile.TemporaryDirectory() as tmp:
    lw_state.DATA_DIR = tmp
    path = os.path.join(tmp, 'annoyances.json')
    check('no file: allowed', annoyances.allowed('talked_often'))

    def write(text):
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        lw_state._memo.clear()
    write('{"int": {"talked_often": 0, "stranger_names": 1}}')
    check('0 turns it off', not annoyances.allowed('talked_often'))
    check('1 leaves it on', annoyances.allowed('stranger_names'))
    check('missing key: the default', annoyances.allowed('combat_short_replies') and not annoyances.allowed('combat_short_replies', False))
    write('{"int": {"talked_often": true}}')
    check('a non-number keeps the default', annoyances.allowed('talked_often'))
    write('{broken')
    check('a broken file keeps the default', annoyances.allowed('talked_often'))

often = dict(memory.empty(), recent=[{'day': d, 'hour': 10, 'text': f'Talk {d}.'} for d in (24, 25, 26, 27, 29)])
check('talks lately shown by default', 'times in the last' in memory.facts_text(often, [], 30, 'Kai', 'Lydia'))
check('talks lately left out with reminders off', 'times in the last' not in memory.facts_text(often, [], 30, 'Kai', 'Lydia', talked_often=False))
check('memory_text passes the switch', "talked_often=talked_often" in (SERVER / 'living_world' / 'memory.py').read_text(encoding='utf-8'))
init = (SERVER / 'living_world' / '__init__.py').read_text(encoding='utf-8')
check('strangers line obeys the override', "annoyances.allowed('stranger_names')" in init)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
