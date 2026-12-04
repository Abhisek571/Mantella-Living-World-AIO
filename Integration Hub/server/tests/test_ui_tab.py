"""Offline tests for the Living World tab (server/living_world/ui_tab.py), with a stand-in for Gradio.
Run with a Python 3.11: test_ui_tab.py <repo server dir>"""
import importlib.util, os, sys, tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import ui_tab

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


class FakeComponent:
    def __init__(self, kind, *args, **kwargs):
        self.kind, self.args, self.kwargs = kind, args, kwargs
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        return False
    def click(self, fn, inputs=None, outputs=None, js=None, show_api=True, **kwargs):
        self.kwargs['on_click'] = fn
        self.kwargs.update(kwargs)
        return self
    def change(self, fn, inputs=None, outputs=None, show_api=True):
        self.kwargs['on_change'] = fn
        return self
    def input(self, fn, inputs=None, outputs=None):
        return self
    def then(self, fn, inputs=None, outputs=None):
        self.kwargs['on_then'] = fn
        return self
    def submit(self, fn, inputs=None, outputs=None):
        self.kwargs['on_submit'] = fn


class FakeGradio:
    def __init__(self):
        self.made = []
    def __getattr__(self, kind):
        def make(*args, **kwargs):
            component = FakeComponent(kind, *args, **kwargs)
            self.made.append(component)
            return component
        return make


class FakeApi:
    def __init__(self, log):
        self._log = log
    def usage_log(self):
        return list(self._log)


# test_tab_builds_without_game: empty usage log, no game files
with tempfile.TemporaryDirectory() as tmp:
    gr = FakeGradio()
    ui_tab.build(gr, FakeApi([]), actions_dir=str(Path(tmp) / 'data' / 'actions'), extensions_dir=str(Path(tmp) / 'extensions'))
    kinds = [c.kind for c in gr.made]
    # section titles are the accordion headers (each section has a one-line description under its own header)
    text = ' '.join(str(c.args[0]() if callable(c.args[0]) else c.args[0]) for c in gr.made if c.kind in ('Markdown', 'HTML', 'Accordion') and c.args)
    check('tab builds without game', 'Markdown' in kinds and 'Dataframe' in kinds and 'Button' in kinds, kinds)
    # every setting has a hover help icon (Mantella's own tooltip markup)
    check('settings have help icons', text.count('tooltip-icon') >= 10, text.count('tooltip-icon'))
    check('sections explain themselves', 'what the model received' in text.lower() and 'order the model reads it' in text.lower(), text[:400])
    check('module map section', 'Module map' in text and 'Integration Hub' in text, text[:200])
    check('tokens section', 'Tokens and cost' in text)
    check('later sections built', all(s in text for s in ('Prompt preview', 'Personality', 'Facts history', 'All NPCs at once', 'Custom events', 'Settings apply from the next reply', 'Export and import')), text[-300:])
    check('short bios: the switch and the override buttons are on the pages', 'Short bios' in text and 'Short bio' in text
          and any(c.kind == 'Button' and c.args and c.args[0] == 'Optimise all my overrides now' for c in gr.made)
          and any(c.kind == 'Button' and c.args and c.args[0] == 'Use original for this NPC' for c in gr.made), text[-200:])
    opt = next((c for c in gr.made if c.kind == 'Button' and c.args and c.args[0] == 'Optimise all my overrides now'), None)
    check('Optimise all my overrides now has its own HTTP name', opt is not None and opt.kwargs.get('api_name') == 'lw_optimise_overrides')

# test_player_box_reads_current_setting: the box is filled on every page load, not once at startup, so a
# description saved later (or in another tab) shows, and Save never writes back a stale one
class _V:
    value = 'At startup.'
class _C:
    class definitions:
        @staticmethod
        def get_config_value_definition(identifier):
            return _V
gr = FakeGradio()
from living_world import ui_overrides
ui_overrides.build_page(gr, _C, lambda: None)
box = next(c for c in gr.made if c.kind == 'Textbox' and 'Describe your character' in str(c.kwargs.get('placeholder', '')))
_V.value = 'Saved later.'
check('player box value read on page load', callable(box.kwargs['value']) and box.kwargs['value']() == 'Saved later.', box.kwargs.get('value'))

# test_pages: a Mantella exe with tabs of its own gets one Living World tab with its pages, in this order
# Export: a save made after the page was drawn goes in when every save is ticked, and Refresh lists it
with tempfile.TemporaryDirectory() as tmp:
    from unittest import mock
    saves_dir = Path(tmp) / 'data' / 'Skyrim' / 'conversations'
    (saves_dir / 'A').mkdir(parents=True)
    (saves_dir / 'B').mkdir()
    gr = FakeGradio()
    gr.update = lambda **kwargs: kwargs
    gr.Info = lambda text: None
    with mock.patch.object(ui_overrides, 'user_folder', lambda: tmp):
        ui_tab.build_transfer(gr, _C, str(Path(tmp) / 'settings.json'))
    buttons = {c.kwargs.get('elem_id'): c for c in gr.made if c.kind == 'Button'}
    (saves_dir / 'Prisoner').mkdir()
    part = ui_tab.data_io.PART_NAMES['memory']
    packed = []
    with mock.patch.object(ui_tab.data_io, 'export_zip', lambda path, paths, parts, saves, **kw: packed.append(saves) or path):
        buttons['lw-b-export'].kwargs['on_click']([part], ['A', 'B'], ['A', 'B'])
        buttons['lw-b-export'].kwargs['on_click']([part], ['A'], ['A', 'B'])
    check('Export: every save ticked includes the new one, a picked few stay a picked few', packed == [['A', 'B', 'Prisoner'], ['A']], packed)
    listed = buttons['lw-b-export-refresh'].kwargs['on_click'](['A', 'B'], ['A', 'B'])
    check('Export Refresh: the new save is listed and ticked', listed == ({'choices': ['A', 'B', 'Prisoner'], 'value': ['A', 'B', 'Prisoner']}, ['A', 'B', 'Prisoner']), listed)
    listed = buttons['lw-b-export-refresh'].kwargs['on_click'](['A'], ['A', 'B'])
    check('Export Refresh: with some unticked the new one is listed, not ticked', listed[0] == {'choices': ['A', 'B', 'Prisoner'], 'value': ['A']}, listed)

gr = FakeGradio()
ui_tab.build_pages(gr, FakeApi([]), _C, lambda: None)
tabs = [c.args[0] for c in gr.made if c.kind == 'Tab']
check('one tab, its pages, named', tabs == ['Living World', 'Status', 'NPCs', 'Player', 'Annoyances', 'Events', 'Settings', 'Help'], tabs)
check('pages in their own Tabs', [c.kind for c in gr.made].count('Tabs') == 1)
gr = FakeGradio()
ui_tab.build(gr, FakeApi([]))
check('old exe: the same pages, no Player page (it has no player setting)', [c.args[0] for c in gr.made if c.kind == 'Tab'] == ['Status', 'NPCs', 'Annoyances', 'Events', 'Settings', 'Help'])

# installed modules come from the action files each module ships
with tempfile.TemporaryDirectory() as tmp:
    actions = Path(tmp) / 'data' / 'actions'; actions.mkdir(parents=True)
    for f in ('mantella_mae_rate_positions.json', 'mantella_osla_rate.json', 'mantella_mlw_wear.json', 'mantella_npc_follow.json'):
        (actions / f).write_text('{}', encoding='utf-8')
    found = ui_tab.installed_modules(str(actions), str(Path(tmp) / 'extensions'))
    check('detects modules by action prefix', found == ['Integration Hub', 'Followers', 'OStim Expansion', 'Arousal'], found)
    check('mlw prefix does not count World', 'World' not in found)
    # Missives ships no action file, only its prompt rule
    rules = Path(tmp) / 'data' / 'prompt_rules'; rules.mkdir()
    (rules / '40_missives.txt').write_text('x', encoding='utf-8')
    check('Missives found by its prompt rule', 'Missives' in ui_tab.installed_modules(str(actions), str(Path(tmp) / 'extensions')))
    check('Touch not found without its prompt rule', 'Touch' not in ui_tab.installed_modules(str(actions), str(Path(tmp) / 'extensions')))
    (rules / '50_touch.txt').write_text('x', encoding='utf-8')
    check('Touch found by its prompt rule', 'Touch' in ui_tab.installed_modules(str(actions), str(Path(tmp) / 'extensions')))
    check('Survival not found without its action files', 'Survival' not in ui_tab.installed_modules(str(actions), str(Path(tmp) / 'extensions')))
    (actions / 'mantella_mlws_share_food.json').write_text('{}', encoding='utf-8')
    found = ui_tab.installed_modules(str(actions), str(Path(tmp) / 'extensions'))
    check('Survival found by its action prefix, and mlws does not count Followers', 'Survival' in found and found.count('Followers') == 1, found)
    check('Quests not found without its action file', 'Quests' not in found)
    (actions / 'mantella_mlwq_use_dialogue_line.json').write_text('{}', encoding='utf-8')
    found = ui_tab.installed_modules(str(actions), str(Path(tmp) / 'extensions'))
    check('Quests found by its action prefix, and mlwq does not count Followers', 'Quests' in found and found.count('Followers') == 1, found)
# every module the build makes is on the map under the name of its version file, and found by a file it really ships
repo = SERVER.parent.parent
for local_folder in ('MLW_MO2', 'MLW_GAME'):  # build.py stops without them; only its module list is read here
    os.environ.setdefault(local_folder, os.getcwd())
build_spec = importlib.util.spec_from_file_location('hub_build', repo / 'Integration Hub' / 'tools' / 'build.py')
hub_build = importlib.util.module_from_spec(build_spec); build_spec.loader.exec_module(hub_build)
built = {name for name, _ in hub_build.MODULE_INFO.values()}
check('every module is in the module list and on the map', {m[0] for m in ui_tab.MODULES} == built == {'Integration Hub', *ui_tab.MAP_ROW}, built)
check('the action file Quests ships is found', 'Quests' in ui_tab.installed_modules(
    str(repo / 'Quests' / 'SKSE' / 'Plugins' / 'MantellaSoftware' / 'data' / 'actions')))
# test_module_status: green when nothing is missing that the tab can see, yellow with the missing step, grey when absent
with tempfile.TemporaryDirectory() as tmp:
    data, ext = Path(tmp) / 'MantellaLivingWorld', Path(tmp) / 'extensions'
    st = lambda name, installed=True, values=None: ui_tab.module_status(name, installed, values or {'knowledge_mode': 'full'}, str(data), str(ext))
    check('not installed: grey', st('World', installed=False)[0] == 'off')
    check('hub before any game data: yellow with the step', st('Integration Hub')[0] == 'todo' and 'talk to any npc' in st('Integration Hub')[1].lower(), st('Integration Hub'))
    check('world before its state file: yellow', st('World')[0] == 'todo')
    check('knowledge without lore database: red', st('Knowledge')[0] == 'bad' and 'lore' in st('Knowledge')[1].lower(), st('Knowledge'))
    data.mkdir(); (data / 'world.json').write_text('{}', encoding='utf-8')
    (ext / 'lw_knowledge' / 'data').mkdir(parents=True); (ext / 'lw_knowledge' / 'data' / 'lore.sqlite').write_bytes(b'x')
    check('hub with game data: green', st('Integration Hub')[0] == 'ok', st('Integration Hub'))
    check('world with state: green', st('World')[0] == 'ok')
    check('knowledge ready: green', st('Knowledge')[0] == 'ok')
    check('knowledge switched off: yellow', st('Knowledge', values={'knowledge_mode': 'off'})[0] == 'todo')
    check('modules with nothing to check: green', st('Followers')[0] == 'ok')
    adv = lambda name, a, others=None: ui_tab.module_status(name, True, {'knowledge_mode': 'full'}, str(data), str(ext), a, others)
    check('advanced actions off: Arousal yellow with the reason', adv('Arousal', False)[0] == 'todo' and 'Advanced Actions' in adv('Arousal', False)[1])
    check('advanced actions off: World yellow', adv('World', False)[0] == 'todo')
    check('advanced actions on or unknown: Arousal green', adv('Arousal', True)[0] == 'ok' and adv('Arousal', None)[0] == 'ok')
    check('world note off: World yellow', ui_tab.module_status('World', True, {'world_note': False}, str(data), str(ext))[0] == 'todo')
    (data / 'conversation.json').write_text('{"int": {"setup_done": 0}}', encoding='utf-8')
    check('setup not run with Arousal: Hub yellow', adv('Integration Hub', True, {'Arousal'})[0] == 'todo' and 'hotkey' in adv('Integration Hub', True, {'Arousal'})[1])
    # live test 8: setup answered in an earlier session, the unsaved test save reloaded: the global is 0 again; the line
    # says what to do, saving included
    todo = adv('Integration Hub', True, {'Arousal'})[1]
    check('setup line says to run it with the hotkey, then save', 'hotkey' in todo and 'save your game' in todo and 'next talk' in todo, todo)
    check('setup not needed without Arousal', adv('Integration Hub', True, set())[0] == 'ok')
    (data / 'conversation.json').write_text('{"int": {"setup_done": 1}}', encoding='utf-8')
    check('setup run: Hub green', adv('Integration Hub', True, {'Arousal'})[0] == 'ok')
    check('no Setup page in the MCM is promised', all('MCM > Setup' not in m[3] and 'Mantella Living World > Setup' not in m[3] for m in ui_tab.MODULES))
    page = ui_tab.start_here_html(str(Path(tmp) / 'actions'), str(ext), {'knowledge_mode': 'full'}, str(data), advanced=False)
    check('map shows every module with a hover reason', all(f'<title>{n}:' in page for n in ui_tab.MAP_ROW + ['Integration Hub', 'Skyrim', 'Mantella', 'Direct AI Connect', 'AI model']), page[:300])
    check('chain order: Skyrim, Mantella, Direct AI Connect, AI model', page.index('<title>Skyrim:') < page.index('<title>Mantella:') < page.index('<title>Direct AI Connect:') < page.index('<title>AI model:'))
    check('not installed modules are dashed', 'stroke-dasharray' in page)
    check('model: native with a reply is green', ui_tab.model_status('Anthropic (Native, cached)', 'claude-sonnet-5-5', 3) == ('ok', 'claude-sonnet-5-5, replying'))
    check('model: native, no reply yet is grey', ui_tab.model_status('Anthropic (Native, cached)', 'claude-sonnet-5-5', 0)[0] == 'idle')
    check('model: other service is not judged', ui_tab.model_status('OpenRouter', 'deepseek/v4', 0)[0] == 'idle')
    check('model: unknown', ui_tab.model_status(None, None, None) == ('idle', 'Model not known yet'))
    with_model = ui_tab.start_here_html(str(Path(tmp) / 'actions'), str(ext), {'knowledge_mode': 'full'}, str(data), advanced=True,
                                        model=('ok', 'claude-sonnet-5-5, replying'))
    check('model box shows the model', 'claude-sonnet-5-5, replying' in with_model)
    check('idle model is not listed as needing attention', 'AI model</b>' not in ui_tab.start_here_html(str(Path(tmp) / 'actions'), str(ext), {'knowledge_mode': 'full'}, str(data), advanced=True))
    check('map lists what needs attention', 'What needs attention' in page and 'Advanced Actions' in page, page[-600:])
    check('legend names all four colours', all(w in page for w in ('Working', 'Needs your attention', 'Problem', 'Not installed')))
    check('details table kept', '<table' in ui_tab.details_html() and 'What to set' in ui_tab.details_html())
check('Knowledge set in this tab, not the MCM', 'MCM' not in dict((m[0], m[3]) for m in ui_tab.MODULES)['Knowledge'])

# test_cost_sums: the tab adds up the cost the AI connector put on each reply
rows = [
    {'time': 1000.0, 'model': 'm', 'cache_read': 0, 'cache_write': 4629, 'uncached': 718, 'output': 35, 'cost': 0.013445},
    {'time': 1030.0, 'model': 'm', 'cache_read': 4629, 'cache_write': 151, 'uncached': 790, 'output': 41, 'cost': 0.0028404},
    {'time': 1060.0, 'model': 'm', 'cache_read': 4780, 'cache_write': 84, 'uncached': 790, 'output': 43, 'cost': 0.002698},
]
table = ui_tab.usage_table(rows)
check('one table row per reply', len(table) == 3, table)
check('cost column from the entry, to 4 decimals', [row[-1] for row in table] == [0.0134, 0.0028, 0.0027], table)
totals = ui_tab.usage_totals(rows)
check('session total', abs(totals['cost'] - (0.013445 + 0.0028404 + 0.002698)) < 1e-12, totals)
check('tokens totalled', totals['cache_read'] == 9409 and totals['output'] == 119, totals)
check('unpriced reply shows no cost and adds nothing', ui_tab.usage_table([{'time': 1.0, 'uncached': 5}])[0][-1] is None
      and ui_tab.usage_totals([{'time': 1.0, 'uncached': 5}])['cost'] == 0)
check('per hour only after 15 minutes', totals['per_hour'] is None and ui_tab.usage_totals([dict(rows[0], time=0.0), dict(rows[1], time=1800.0)])['per_hour'] is not None)

# test_memory_editor_keeps_other_fields: saving from the tables keeps asked-before data and cleans bad entries
from living_world import memory as M, memory_ui
with tempfile.TemporaryDirectory() as tmp:
    store = M.MemoryStore(tmp, 'W')
    store.save('Lydia', 'A2C94', dict(M.empty(), asked={'whiterun': 2}, feeling='loyal'))
    store.save('Lydia', 'A2C94', M.clean(memory_ui.from_tables(store.load('Lydia', 'A2C94'), 'devoted', [['4', 9, 'We fought.']], [])))
    kept = store.load('Lydia', 'A2C94')
    check('asked-before kept', kept['asked'] == {'whiterun': 2}, kept)
    check('edited fields saved and cleaned', kept['feeling'] == 'devoted' and kept['recent'] == [{'day': 4, 'hour': 9, 'text': 'We fought.'}], kept)
check('example lines: All / None / a number, never a raw -1', ui_tab.examples_choice(-1) == 'All' and ui_tab.examples_choice(0) == 'None'
      and ui_tab.examples_choice(3) == '3' and ui_tab.examples_value('All') == -1 and ui_tab.examples_value('None') == 0
      and ui_tab.examples_value('4') == 4 and ui_tab.examples_value('x') == -1)
check('every setting has a label and help', all(k in ui_tab.SETTING_HELP for k in ('world_note', 'basic_bios', 'action_filter')))
check('negative budgets fall back to defaults', ui_tab.positive(-5, 1500) == 1500 and ui_tab.positive('x', 150) == 150 and ui_tab.positive(400, 150) == 400)

# test_missing_requirements: names what is gone, accepts either file, and judges nothing outside the game's folder
with tempfile.TemporaryDirectory() as tmp:
    plugins = Path(tmp) / 'Data' / 'SKSE' / 'Plugins'
    plugins.mkdir(parents=True)
    miss = ui_tab.missing_requirements
    check('no Mantella plugin visible: nothing judged', miss('Integration Hub', str(plugins)) == [])
    (plugins / 'MantellaLauncher.dll').write_bytes(b'x')
    check('all Hub requirements named', len(miss('Integration Hub', str(plugins))) == 4, miss('Integration Hub', str(plugins)))
    for f in ('PapyrusUtil.dll', 'SkyrimScripting.MessageBox.dll', 'MCMHelper.dll'):
        (plugins / f).write_bytes(b'x')
    check('only Papyrus Extender left', miss('Integration Hub', str(plugins)) == ["powerofthree's Papyrus Extender"], miss('Integration Hub', str(plugins)))
    status = ui_tab.module_status('Integration Hub', True, {}, str(plugins), 'extensions', None, set(), str(plugins))
    check('missing mod: Hub red, names the mod', status[0] == 'bad' and 'Papyrus Extender' in status[1], status)
    check('not installed module is not judged', ui_tab.module_status('Arousal', False, {}, plugins_dir=str(plugins))[0] == 'off')
    check('World needs the Address Library', miss('World', str(plugins)) == ['Address Library for SKSE Plugins'])
    (plugins / 'version-1-4-15-0.csv').write_bytes(b'x')
    check('VR Address Library counts', miss('World', str(plugins)) == [])
    check('OSL Aroused missing', miss('Arousal', str(plugins)) == ['OSL Aroused'])
    (plugins / 'SexlabArousedNG.dll').write_bytes(b'x')
    check('its other file name counts', miss('Arousal', str(plugins)) == [])
    check('esp requirement looked for in Data', miss('Followers', str(plugins)) == ["Nether's Follower Framework"])
    (plugins.parent.parent / 'nwsFollowerFramework.esp').write_bytes(b'x')
    check('esp found in Data', miss('Followers', str(plugins)) == [])
    check('module with no list', miss('Knowledge', str(plugins)) == [])
    st = lambda n: ui_tab.module_status(n, False, {}, plugins_dir=str(plugins))
    check('Touch missing, Awwww absent: grey', st('Touch')[0] == 'off', st('Touch'))
    (plugins / 'Awww.dll').write_bytes(b'x')
    check('Awwww installed, Touch missing: still grey on the map', st('Touch')[0] == 'off', st('Touch'))
    gone = ui_tab.missing_mods(set(), str(plugins))
    check('Awwww installed, Touch missing: listed under Missing mods', any(l.startswith('Touch: Awwww') and 'Touch module is not' in l for l in gone), gone)
    check('installed Touch is not flagged as missing', ui_tab.module_status('Touch', True, {}, plugins_dir=str(plugins))[0] == 'ok')
    check('NFF present, Followers missing: listed, map grey', st('Followers')[0] == 'off' and any(l.startswith('Followers:') for l in gone), gone)
    gone = ui_tab.missing_mods({'Survival', 'Knowledge'}, str(plugins))
    check('Survival without Sleep in Bed and Survival Mode: both listed', sum('Survival: without' in l for l in gone) == 3, gone)
    check('Knowledge without World: listed', any(l.startswith('Knowledge: without the World module') for l in gone), gone)
    (plugins / 'SleepInBedSKSE.dll').write_bytes(b'x')
    (plugins.parent.parent / 'ccqdrsse001-survivalmode.esl').write_bytes(b'x')
    gone = ui_tab.missing_mods({'Survival', 'Knowledge', 'World'}, str(plugins))
    check('installed optional mods are not listed', [l for l in gone if 'Survival' in l] == ['Survival: without Survival Mode Improved - SKSE, no cold, tiredness and WarmYou'], gone)
    check('helper module installed: not listed', not any(l.startswith('Knowledge:') for l in gone), gone)
    check('outside the game folder: nothing listed', ui_tab.missing_mods({'Survival'}, tmp) == [])
    page = ui_tab.missing_html(['A: <b>x</b>'])
    check('Missing mods list is closed, counted and escaped', '<details' in page and 'Missing mods (1)' in page and '&lt;b&gt;' in page, page)
    check('no missing mods: no section', ui_tab.missing_html([]) == '')
    check('Address Library alone does not flag World or Survival', st('World')[0] == 'off' and st('Survival')[0] == 'off')
    check('outside the game folder nothing is flagged', ui_tab.partner_without_module('Touch', tmp) == '')

# test_status_fills_after_replies: the Status page's tokens and prompt preview are drawn from functions on every page
# load (and every few seconds), so replies made after Mantella started show without a Refresh click (live test 3)
from living_world import preview as P
log = []
gr = FakeGradio()
ui_tab.build_status(gr, FakeApi(log))
drawn = [c for c in gr.made if c.kind in ('Markdown', 'Dataframe') and (callable(c.args[0] if c.args else None) or callable(c.kwargs.get('value')))]
cost_marks = [c for c in drawn if c.kwargs.get('visible') is True]  # Simple only: the one cost line
marks = [c for c in drawn if c not in cost_marks]
fn = lambda c: c.args[0] if c.args and callable(c.args[0]) else c.kwargs['value']
texts = lambda: [fn(c)() for c in marks]
# live test 7: no every= timer (in Gradio 4 it runs forever on the event loop and holds a queue slot per open page)
check('status: tokens, table, preview and its sections are functions, without timers', len(marks) == 4
      and not any(c.kwargs.get('every') for c in gr.made), [(c.kind, c.kwargs) for c in marks])
P._last.update(speakers=[], parts=[], total=0, tools=0, time=0.0)
check('status before any reply: says so', any('No replies yet' in str(t) for t in texts()) and any('Nothing sent yet' in str(t) for t in texts()), texts())
log.append({'time': 1000.0, 'model': 'claude-sonnet-5-5', 'cache_read': 8266, 'cache_write': 95, 'uncached': 840, 'output': 43, 'cost': 0.001})
P.record_system({'prompt_rules': 'x' * 400, 'overview': 'y' * 80, '__order__': ['prompt_rules', 'overview']}, ['Gerdur'])
P.record_tools(19, ['Gerdur'])
shown = texts()
check('status after a reply: the tokens and the prompt parts show without Refresh', '1 replies' in shown[0] and shown[1] and '| 8,266 | 95 | 840 |' in shown[1]
      and 'Gerdur' in shown[2] and 'prompt_rules' in shown[2] and '19 actions' in shown[2], shown)
check('Simple: one cost line after a reply', len(cost_marks) == 1 and cost_marks[0].args[0]() == 'Cost this session: $0.0010 for 1 replies.',
      [c.args[0]() for c in cost_marks])
check('cost line before any reply', ui_tab.cost_line([]) == 'Cost this session: no replies yet.')
again = next(c for c in gr.made if c.kind == 'Button' and c.args and c.args[0] == 'Check again')
check('Check again also redraws the cost line', len(again.kwargs['on_click']()) == 2)
refresh = next(c for c in gr.made if c.kind == 'Button' and c.kwargs.get('on_click') and c.args and c.args[0] == 'Refresh')
check('status: Refresh still works', '1 replies' in refresh.kwargs['on_click']()[0])
P.record_sections(['Gerdur'], {'Gerdur': [('bio sent', 120, 'original 400'), ('Background', 30, ''), ('actions offered', None, '19, size not counted here')]})
shown = texts()
check('status: the prompt by section per NPC shows (bio sent and original)', 'Gerdur: bio sent 120 (original 400)' in shown[3]
      and 'Background 30' in shown[3] and 'actions offered: 19' in shown[3], shown[3])

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
