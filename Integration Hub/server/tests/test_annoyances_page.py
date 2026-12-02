"""Offline tests for the Annoyances page of the Living World tab (annoyances_ui, annoyances.GROUPS and the group file), the
game side that reads it (MLW_Annoyances.SyncChoice), what Simple shows, the Clear Mantella voices setting and the All
NPCs at once block on the NPCs page. Run with a Python 3.11: test_annoyances_page.py <repo server dir>"""
import json
import re
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import annoyances, annoyances_ui, lw_state, settings, ui_mode, ui_tab

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)[:400]) if not cond else ''))
    if not cond:
        FAILS.append(name)


class Comp:
    def __init__(self, kind, *a, **k):
        self.kind, self.args, self.kwargs, self.fns = kind, a, k, []
    def __enter__(self):
        return self
    def __exit__(self, *e):
        return False
    def __getattr__(self, event):
        def bind(fn=None, inputs=None, outputs=None, **k):
            self.fns.append((event, fn, inputs or [], outputs or []))
            return self
        return bind


class Gr:
    def __init__(self):
        self.made = []
    def update(self, **k):
        return k
    def Info(self, text):
        pass
    def __getattr__(self, kind):
        def make(*a, **k):
            c = Comp(kind, *a, **k)
            self.made.append(c)
            return c
        return make


class Api:
    def usage_log(self):
        return []


def value_of(c):
    value = c.kwargs.get('value', c.args[0] if c.args else None)
    return value() if callable(value) else value


def named(gr, kind, title):
    return next((c for c in gr.made if c.kind == kind and c.args and c.args[0] == title), None)


def by_label(gr, kind, label):
    return next((c for c in gr.made if c.kind == kind and c.kwargs.get('label') == label), None)


def click(gr, title):
    button = named(gr, 'Button', title)
    return next((fn, inputs) for event, fn, inputs, _ in button.fns if event == 'click')


hidden = lambda c: c is not None and c.kwargs.get('visible') is False
shown = lambda c: c is not None and c.kwargs.get('visible', True) is not False

HUB = SERVER.resolve().parent
SCRIPT = (HUB / 'Source' / 'Scripts' / 'MLW_Annoyances.psc').read_text(encoding='utf-8')
MCM_SCRIPT = (HUB / 'Source' / 'Scripts' / 'MLW_MCM.psc').read_text(encoding='utf-8')


def function_body(source: str, name: str) -> str:
    match = re.search(rf'^(?:\w[\w\[\]]* )?Function {name}\(.*?^EndFunction', source, re.S | re.M)
    return match.group(0) if match else ''


def papyrus_groups() -> list:
    """("name", "label") from MLW_Annoyances.Groups()."""
    found = re.findall(r'^\s*groups\[\d+\] = "([^"|]+)\|([^"]+)"', function_body(SCRIPT, 'Groups'), re.M)
    return found


def papyrus_modules() -> dict:
    """group -> set of module names from MLW_Annoyances.Rows(): the plugin's name after "Mantella Living World - ", or
    Integration Hub for the Hub's bridge rows (plugin "-")."""
    body = function_body(SCRIPT, 'Rows')
    variables = dict(re.findall(r'^\s*string (\w+) = "([^"]*)"', body, re.M))
    out = {}
    for group, variable in re.findall(r'^\s*rows\[\d+\] = "(\w+)\|\w+\|" \+ (\w+)', body, re.M):
        plugin = variables[variable].split('|')[0]
        module = 'Integration Hub' if plugin == '-' else plugin.removeprefix('Mantella Living World - ').removesuffix('.esp')
        out.setdefault(group, set()).add(module)
    return out


# --- the groups mirror the Papyrus tables --------------------------------------------------------------------------------
groups = papyrus_groups()
check('nine groups, same names, labels and order as Groups()',
      [(name, label) for name, label, *_ in annoyances.GROUPS] == groups, groups)
check('Losing favour starts off, the rest on', {name for name, _, on, _ in annoyances.GROUPS if not on} == {'favour'})
modules = papyrus_modules()
check('the modules each group affects match Rows()',
      {name: set(found) for name, found in annoyances.GROUP_MODULES.items()} == modules, modules)
check('every group says in one line what it stops', all(stops.startswith('Off ') and stops.count('.') == 1
                                                       for *_, stops in annoyances.GROUPS))

# --- the page, its file and its Save button ------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    lw_state.DATA_DIR = tmp
    gr = Gr()
    annoyances_ui.build_page(gr, lambda: {'World', 'Integration Hub'}, {'World', 'Survival', 'Relationships', 'Integration Hub'})
    boxes = [c for c in gr.made if c.kind == 'Checkbox']
    ordered = annoyances.displayed_groups()
    check('a tick per group in the display order, labelled as in the MCM', [c.kwargs['label'] for c in boxes] == [g[1] for g in ordered])
    check('no file yet: the defaults are shown', [value_of(c) for c in boxes] == [g[2] for g in ordered])
    texts = ' '.join(str(value_of(c)) for c in gr.made if c.kind in ('HTML', 'Markdown'))
    check('the page says when the game takes it', 'next loading screen' in texts and 'open or close the MCM' in texts)
    check('affects lines: installed plain, missing faded, unknown plain',
          'Affects: World, Survival (not installed), Relationships (not installed)' in re.sub('<[^>]+>', '', texts)
          and 'Quests (not installed)' not in texts, texts[:600])
    annoyances.GROUP_MODULES['test'] = ('<b>',)
    check('affects line escapes', '&lt;b&gt;' in annoyances_ui.affects_html('test', set(), {'<b>'}))
    del annoyances.GROUP_MODULES['test']
    fn, inputs = click(gr, 'Save')
    check('Save sends every tick', inputs == boxes)
    ticks = [g[2] for g in ordered]
    names = [g[0] for g in ordered]
    ticks[names.index('walkups')], ticks[names.index('favour')] = False, True
    said, source = fn(*ticks)
    data = json.loads((Path(tmp) / annoyances.GROUP_FILE).read_text(encoding='utf-8'))
    check('Save writes the groups as 1 and 0', data['int'] == {'walkups': 0, 'followers': 1, 'scenes': 1, 'favour': 1,
                                                                'money': 1, 'reminders': 1, 'hearing': 1, 'gossip': 1,
                                                                'grudges': 1}, data)
    check('Save writes a new stamp from the page', data['string']['changed'].startswith('page-')
          and data['string']['changed_by'] == 'page', data)
    check('Save says so and when it applies', said == annoyances_ui.SAVED and source == 'Last changed on this page.', (said, source))
    check('the page shows the saved choice on the next load', [value_of(c) for c in boxes] == ticks)
    # the game's own write (an MCM change) is kept apart from the page's keys
    data['string'].update(changed='mcm-1-2', changed_by='mcm')
    data['float'] = {'other': 1.5}
    (Path(tmp) / annoyances.GROUP_FILE).write_text(json.dumps(data), encoding='utf-8')
    lw_state._memo.clear()
    check('an MCM change is named as such', annoyances_ui.source_line() == 'Last changed in the MCM.')
    check('a fixed stamp can be given', annoyances.save_groups({'money': False}, stamp='page-5'))
    data = json.loads((Path(tmp) / annoyances.GROUP_FILE).read_text(encoding='utf-8'))
    check('a partial save keeps the other groups and other keys', data['int']['walkups'] == 0 and data['int']['money'] == 0
          and data['float'] == {'other': 1.5} and data['string']['changed'] == 'page-5', data)
    check('new stamps differ from the game\'s', annoyances.new_stamp(lambda: 12.5) == 'page-12500')
    (Path(tmp) / annoyances.GROUP_FILE).write_text('{"int": {"walkups": true, "money": "x"}}', encoding='utf-8')
    lw_state._memo.clear()
    check('odd values give the defaults', annoyances.group_values()['walkups'] is True and annoyances.group_values()['money'] is True)
    old_write = lw_state.write_json
    lw_state.write_json = lambda *a: 1 / 0
    check('a failing write says so', annoyances_ui.save(['walkups'], (True,)) == annoyances_ui.NOT_SAVED)
    lw_state.write_json = old_write

# --- the game side reads the file -----------------------------------------------------------------------------------------
apply_all = function_body(SCRIPT, 'ApplyAll')
sync = function_body(SCRIPT, 'SyncChoice')
write = function_body(SCRIPT, 'WriteChoice')
check('the game reads the page\'s file', 'Return "MantellaLivingWorld/annoyance_groups.json"' in function_body(SCRIPT, 'CHOICE_FILE')
      and annoyances.GROUP_FILE == 'annoyance_groups.json')
check('ApplyAll takes the page\'s choice before its early return', apply_all.index('SyncChoice()') < apply_all.index('Return'))
check('the file is read fresh from disk', 'Fresh(file)' in sync)
check('only a stamp this save has not taken counts as newer',
      'stamp != "" && stamp != StorageUtil.GetStringValue(None, "MLW_AnnoyStamp")' in sync
      and 'StorageUtil.SetStringValue(None, "MLW_AnnoyStamp", stamp)' in sync)
check('a group changed in the game keeps its value over an older page choice',
      sync.index('If ChangedInGame(group[0], groupState)') < sync.index('ElseIf pageNewer && inFile && fileState != groupState'))
check('a global that differs from the file is written back', 'If differs' in sync and 'WriteChoice(changedInGame)' in sync)
check('an MCM change marks the file with a new stamp of its own', 'JsonUtil.SetStringValue(file, "changed", stamp)' in write
      and '"changed_by", "mcm"' in write and 'StorageUtil.SetStringValue(None, "MLW_AnnoyStamp", stamp)' in write
      and 'JsonUtil.Save(file)' in write)
check('ApplyGroup and SyncChoice share one "changed in game" rule', 'ChangedInGame(asGroup, aiState)' in function_body(SCRIPT, 'ApplyGroup'))
check('the MCM takes the page\'s choice when it opens', 'MLW_Annoyances.ApplyAll()' in function_body(MCM_SCRIPT.replace('Event ', 'Function ').replace('EndEvent', 'EndFunction'), 'OnConfigOpen'))
check('no Papyrus keyword used as a name', not re.search(r'\bint state\b', SCRIPT))

# --- Simple and Advanced across the tab ------------------------------------------------------------------------------------
added = 'clear_mantella_voices' not in settings.DEFAULTS
settings.DEFAULTS.setdefault('clear_mantella_voices', True)
with tempfile.TemporaryDirectory() as tmp:
    lw_state.DATA_DIR = tmp
    ui_tab.MODULE_PAGES.clear()
    gr = Gr()
    ui_tab.build_pages(gr, Api(), None, lambda: None)
    for kind, title in (('Tab', 'Annoyances'), ('Accordion', 'Background'), ('Accordion', 'Memory'), ('Accordion', 'Voices')):
        check(f'Simple shows {kind} {title}', shown(named(gr, kind, title)))
    check('Annoyances is a page in both modes', 'Annoyances' not in ui_mode._advanced_pages)
    for key, kind in (('memory_budget', 'Number'), ('memory_budget_stranger', 'Number'), ('knowledge_levels', 'Checkbox'),
                      ('clear_mantella_voices', 'Checkbox')):
        check(f'Simple shows {key}', shown(by_label(gr, kind, ui_tab.SETTING_HELP[key][0])))
    for key, kind in (('memory_recall', 'Checkbox'), ('follower_diary', 'Checkbox'), ('dragonborn_secret', 'Checkbox')):
        check(f'Simple shows {key}', shown(by_label(gr, kind, ui_tab.SETTING_HELP[key][0])))
    check('Simple still hides trim_after_tokens', hidden(by_label(gr, 'Number', ui_tab.SETTING_HELP['trim_after_tokens'][0])))
    check('Simple: Background race, sex, role, religion and custom lines shown; feelings hidden',
          shown(by_label(gr, 'Textbox', 'Race')) and shown(by_label(gr, 'Textbox', 'Role'))
          and shown(by_label(gr, 'Textbox', 'Religion')) and shown(by_label(gr, 'Textbox', 'Custom lines (one per line)'))
          and hidden(next(c for c in gr.made if c.kind == 'Dataframe' and 'Feelings toward groups' in str(c.kwargs.get('label')))))
    check('Simple: one cost line on Status', sum(1 for c in gr.made if c.kind == 'Markdown' and c.kwargs.get('visible') is True
                                               and 'Cost this session' in str(value_of(c))) == 1)
    check('the clear voices help is one plain line', ui_tab.SETTING_HELP['clear_mantella_voices'][1].startswith("Mantella's voices play evenly"))
    # All NPCs at once: on the NPCs page, Advanced only, not on Player
    tabs = [(i, c.args[0]) for i, c in enumerate(gr.made) if c.kind == 'Tab']
    page_of = lambda index: [title for i, title in tabs if i < index][-1]
    heading = next(i for i, c in enumerate(gr.made) if c.kind == 'HTML' and 'All NPCs at once' in str(c.args[0] if c.args else ''))
    check('All NPCs at once is on the NPCs page', page_of(heading) == 'NPCs', page_of(heading))
    check('the Player page has no NPC override tools', not any(page_of(i) == 'Player' for i, c in enumerate(gr.made)
                                                               if c.kind == 'Button' and c.args and c.args[0] in ('Reset ALL overrides', 'Apply now', 'Scan my dialogue mods')))
    column = max(i for i, c in enumerate(gr.made[:heading]) if c.kind == 'Column')
    check('All NPCs at once is Advanced only', hidden(gr.made[column]))
    check('its tools keep their wiring', all(any(e == 'click' for e, *_ in named(gr, 'Button', t).fns)
                                            for t in ('Reset ALL overrides', 'Optimise all my overrides now', 'Scan my dialogue mods')))
    # Save settings stores the clear voices tick
    path = Path(tmp) / 'settings.json'
    gr = Gr()
    ui_mode.reset()
    ui_tab.build_settings(gr, None, str(Path(tmp) / 'rules'), str(path))
    box = by_label(gr, 'Checkbox', 'Clear Mantella voices')
    check('clear voices is on by default', value_of(box) is True)
    fn, inputs = click(gr, 'Save settings')
    values = [value_of(c) for c in inputs]
    values[inputs.index(box)] = False
    fn(*values)
    check('Save settings writes clear_mantella_voices', json.loads(path.read_text(encoding='utf-8')).get('clear_mantella_voices') is False)
    values[inputs.index(box)] = True
    fn(*values)
    check('and back on', json.loads(path.read_text(encoding='utf-8')).get('clear_mantella_voices') is True)
if added:
    del settings.DEFAULTS['clear_mantella_voices']

print(f"\n{len(FAILS)} failed" if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
