"""Offline tests for the Simple / Advanced switch (ui_mode), Fill everything (fill_all and the NPC page's draft and save)
and the What they know accordion, with a stand-in for Gradio and a temporary save.
Run with a Python 3.11: test_simple_fill.py <repo server dir>"""
import json, os, sys, tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import (awareness, characters as C, embed, facts_history as F, fill_all, lw_state, memory, npc_page_ui as P,
                          preview, settings, tutorial, ui_help, ui_mode, ui_overrides as U, ui_tab)
embed.use(None)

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
    def _on(self, event):
        def bind(fn=None, inputs=None, outputs=None, **k):
            self.fns.append((event, fn, inputs or [], outputs or []))
            return self
        return bind
    def __getattr__(self, event):
        return self._on(event)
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


def named(gr, kind, title):
    return next((c for c in gr.made if c.kind == kind and c.args and c.args[0] == title), None)


def by_label(gr, kind, label):
    return next((c for c in gr.made if c.kind == kind and c.kwargs.get('label') == label), None)


def button_tip_problems(gr) -> dict:
    """Every gr.Button made: those without an elem_id, ids used twice, and ids no emitted button_tips block covers."""
    import re
    ids = [c.kwargs.get('elem_id') for c in gr.made if c.kind == 'Button']
    css = ' '.join(c.args[0] for c in gr.made if c.kind == 'HTML' and c.args and isinstance(c.args[0], str)
                   and c.args[0].startswith('<style>'))
    tipped = set(re.findall(r'#([\w-]+):hover::after\{content:', css))
    named = [i for i in ids if i]
    return {'missing': ids.count(None), 'twice': sorted({i for i in named if named.count(i) > 1}),
            'untipped': sorted(set(named) - tipped)}


# --- the switch ------------------------------------------------------------------------------------------------------------
def part_mode():
    real_path = settings.PATH
    with tempfile.TemporaryDirectory() as tmp:
        settings.PATH = os.path.join(tmp, 'settings.json')  # the switch remembers its mode here, never in the repo
        try:
            _part_mode()
        finally:
            settings.PATH = real_path


def _part_mode():
    ui_tab.MODULE_PAGES.clear()
    ui_tab.add_page('World Knowledge', lambda gr: gr.Markdown('packs'))
    gr = Gr()
    ui_tab.build_pages(gr, Api(), None, lambda: None)
    problems = button_tip_problems(gr)
    check('every button of the tab has an elem_id', problems['missing'] == 0, problems)
    check('no elem_id is used twice in the tab', not problems['twice'], problems['twice'])
    check('every button has hover text', not problems['untipped'], problems['untipped'])
    check('the tab has many buttons, each with its own tip', sum(1 for c in gr.made if c.kind == 'Button') > 80)
    bad = Gr()
    bad.Button('No id')
    bad.Button('Same', elem_id='lw-b-same')
    bad.Button('Same again', elem_id='lw-b-same')
    bad.HTML(ui_help.button_tips({'lw-b-other': 'Other.'}))
    check('the check finds a button without id, a repeated id and a missing tip',
          button_tip_problems(bad) == {'missing': 1, 'twice': ['lw-b-same'], 'untipped': ['lw-b-same']}, button_tip_problems(bad))
    switch = next(c for c in gr.made if c.kind == 'Radio' and c.kwargs.get('choices') == list(ui_mode.MODES))
    check('one switch, first visit in Simple', callable(switch.kwargs.get('value')) and switch.kwargs['value']() == ui_mode.SIMPLE
          and sum(1 for c in gr.made if c.kind == 'Radio' and c.kwargs.get('choices') == list(ui_mode.MODES)) == 1)
    check('the switch is above the pages', gr.made.index(switch) < next(i for i, c in enumerate(gr.made) if c.kind == 'Tabs'))
    hidden = lambda c: c is not None and c.kwargs.get('visible') is False
    shown = lambda c: c is not None and c.kwargs.get('visible', True) is not False
    for kind, title in (('Accordion', 'Tokens and cost'),
                        ('Accordion', 'Prompt preview'), ('Accordion', 'Facts history'),
                        ('Accordion', 'Short bio (sent instead of the bio)'),
                        ('Accordion', 'Prompt rules'), ('Accordion', 'What they know (1-5)')):
        check(f'Simple hides {kind} {title}', hidden(named(gr, kind, title)))
    for kind, title in (('Tab', 'Status'), ('Tab', 'NPCs'), ('Tab', 'Player'), ('Tab', 'Settings'),
                        ('Tab', 'Events'), ('Tab', 'World Knowledge'), ('Tab', 'Help'),
                        ('Accordion', 'What each module does'), ('Accordion', 'Now'), ('Accordion', 'Memories'),
                        ('Accordion', 'Commands'), ('Accordion', 'Example bio (Hadvar), for reference only'),
                        ('Accordion', 'Strangers and claims'), ('Accordion', 'Module switches'),
                        ('Accordion', 'Export'), ('Accordion', 'Import'), ('Accordion', 'Custom events'),
                        ('Accordion', 'Absolute commands'), ('Button', 'Save as preset'), ('Button', 'Save as my preset'),
                        ('Accordion', 'Personality'), ('Accordion', 'Add an NPC who is not in the list'),
                        ('Button', 'Save bio'), ('Button', 'Apply now'), ('Button', 'Fill everything'),
                        ('Button', "Reset to Mantella's default"), ('Button', 'Save player description'),
                        ('Button', 'Save settings'), ('Button', 'Check again')):
        check(f'Simple shows {kind} {title}', shown(named(gr, kind, title)))
    check('Simple: version presets and voice shown', shown(by_label(gr, 'Dropdown', 'Version (Default or one of your presets)'))
          and shown(by_label(gr, 'Dropdown', 'Voice model')))
    check('Simple: player presets shown', shown(by_label(gr, 'Dropdown', 'Presets')))
    purge = named(gr, 'Accordion', "Delete every NPC's memories in a save")
    check("Simple hides deleting a whole save's memories (its column)", hidden(gr.made[gr.made.index(purge) - 1])
          and gr.made[gr.made.index(purge) - 1].kind == 'Column')
    tutorials = [c for c in gr.made if c.kind == 'Button' and c.args and c.args[0] == tutorial.BUTTON]
    check('a Tutorial button on every page with a tutorial', len(tutorials) == len(tutorial.PAGES), len(tutorials))
    check('tutorial panels start closed', all(c.kwargs.get('visible') is False for c in gr.made
                                              if c.kind == 'Column' and 'lw-tutorial' in (c.kwargs.get('elem_classes') or [])))
    check('Simple settings: knowledge, intimacy, what NPCs know, update check',
          shown(by_label(gr, 'Radio', ui_tab.SETTING_HELP['knowledge_mode'][0]))
          and shown(by_label(gr, 'Radio', ui_tab.SETTING_HELP['intimacy_check'][0]))
          and shown(by_label(gr, 'Checkbox', ui_tab.SETTING_HELP['world_note'][0])))
    check('Advanced settings hidden in Simple', all(hidden(by_label(gr, kind, ui_tab.SETTING_HELP[key][0])) for kind, key in
                                                     (('Checkbox', 'action_filter'), ('Checkbox', 'story_control'),
                                                      ('Textbox', 'action_gates'), ('Number', 'lore_budget'),
                                                      ('Checkbox', 'hide_lip_notice'))))
    events = [fn for event, fn, _, _ in switch.fns if event == 'change']
    outputs = next(outs for event, _, _, outs in switch.fns if event == 'change')
    blocks = ui_mode.components()
    tabs = next(c for c in gr.made if c.kind == 'Tabs')
    check('one change handler for every block, plus the page bar', len(events) == 1 and outputs[:-1] == blocks
          and outputs[-1] is tabs and len(outputs) > 10)
    advanced, kept_adv = (lambda u: (u[:-1], u[-1]))(events[0](ui_mode.ADVANCED, 'NPCs'))
    simple, kept_simple = (lambda u: (u[:-1], u[-1]))(events[0](ui_mode.SIMPLE, 'NPCs'))
    outputs = blocks
    check('switching modes keeps the open page', kept_adv == {'selected': 'NPCs'} and kept_simple == {'selected': 'NPCs'})
    check('Simple keeps Events and World Knowledge open', events[0](ui_mode.SIMPLE, 'Events')[-1] == {'selected': 'Events'}
          and events[0](ui_mode.SIMPLE, 'World Knowledge')[-1] == {'selected': 'World Knowledge'})
    check('Advanced keeps Events open', events[0](ui_mode.ADVANCED, 'Events')[-1] == {'selected': 'Events'})
    check('no page known yet: Status', events[0](ui_mode.ADVANCED, None)[-1] == {'selected': 'Status'})
    check('every page remembers itself when opened', all(any(e == 'select' for e, *_ in c.fns) for c in gr.made
                                                          if c.kind == 'Tab' and c.args and c.args[0] in ('Status', 'NPCs', 'Player', 'Settings', 'Events', 'World Knowledge')))
    flags = [not c.kwargs.get('visible', True) for c in outputs]  # True: Advanced only
    check('Advanced shows every advanced block', [u['visible'] for u in advanced] == flags, advanced[:5])
    check('Simple hides them again', [u['visible'] for u in simple] == [not f for f in flags])
    check('no page is switched off by the mode', not any(c.kind == 'Tab' for c in outputs))
    check('an unknown mode counts as Simple', ui_mode.visibility('?') == ui_mode.visibility(ui_mode.SIMPLE))
    events[0](ui_mode.ADVANCED, 'NPCs')
    check('Advanced is saved and the switch opens in it', settings.load(settings.PATH)['ui_mode'] == ui_mode.ADVANCED
          and switch.kwargs['value']() == ui_mode.ADVANCED)
    events[0](ui_mode.SIMPLE, 'NPCs')
    check('back to Simple is remembered too', switch.kwargs['value']() == ui_mode.SIMPLE)
    check('an unknown saved mode opens Simple', ui_mode.known('Expert') == ui_mode.SIMPLE and ui_mode.known(None) == ui_mode.SIMPLE)
    def broken(mode):
        raise OSError('read-only')
    ui_mode.wire(gr, switch, remember=broken)
    check('a failing save never stops the switch', len(switch.fns[-1][1](ui_mode.ADVANCED)) == len(ui_mode.components()))
    gr2 = Gr()
    ui_tab.build_pages(gr2, Api(), None, lambda: None)
    check('a second build starts its own list', len(ui_mode.components()) == len(outputs))
    ui_tab.MODULE_PAGES.clear()


# --- fill_all: request and reply ----------------------------------------------------------------------------------------
VOICES = ['FemaleEvenToned', 'FemaleSultry', 'MaleNord']
GOOD = {'bio': 'Vega is a Nord ranger from the Pale. [use as inspiration but avoid parroting] "Stay close."',
        'assumed': 'her age; her home', 'background': {'race': 'Nord', 'sex': 'Female', 'role': 'ranger',
                                                       'religion': 'follows Kyne', 'values': 'loyal; never steals'},
        'facts': ['Favourite food: venison', 'Favourite food: venison', ''], 'knows_about': '- the old paths of the Pale\n- Dawnstar',
        'voice_model': 'femaleeventoned',
        'knowledge': {'template': 'Scholar', 'areas': {'village': 9, 'hold': '2'}, 'topics': {'magic': 0}}}


def part_fill_all():
    system, text = fill_all.build_request('Vega', '', 'x' * 20000, VOICES)
    check('request: the fill prompt, the name, the voice list', system == fill_all.FILL_PROMPT and 'NPC: Vega' in text
          and 'VOICE MODELS: FemaleEvenToned, FemaleSultry, MaleNord' in text)
    check('request: pasted text capped', text.count('x') == fill_all.MAX_INPUT_CHARS)
    check('request: no default bio part for a custom NPC', 'DEFAULT BIO' not in text)
    _, with_default = fill_all.build_request('Lydia', 'Lydia is a housecarl.', 'notes', VOICES)
    check('request: a default bio is kept', 'DEFAULT BIO:\nLydia is a housecarl.' in with_default)
    check('prompt asks for strict JSON with every key and the awareness shape', all(k in fill_all.FILL_PROMPT for k in
          ('"bio"', '"assumed"', '"background"', '"facts"', '"knows_about"', '"voice_model"', '"knowledge"',
           awareness.RATE_SCHEMA_TEXT)))
    check('size by the Hub estimate', fill_all.request_tokens(system, text) == preview.tokens(system) + preview.tokens(text))
    note = fill_all.size_note(1234, True)
    check('size note: tokens, own model, cut', '1,234 tokens' in note and 'your own model' in note and '12,000' in note, note)
    check('size note: no cut line when it fits', 'characters' not in fill_all.size_note(10, False))

    check('parse: plain JSON', fill_all.parse_reply(json.dumps(GOOD)) == GOOD)
    fenced = 'Here you go:\n```json\n' + json.dumps(GOOD) + '\n```\nEnjoy.'
    check('parse: fenced with words around', fill_all.parse_reply(fenced) == GOOD)
    check('parse: trailing comma forgiven', fill_all.parse_reply('{"bio": "x", "facts": ["a",],}') == {'bio': 'x', 'facts': ['a']})
    for bad in ('', None, 'no json here', '{"bio": "x"', '[1, 2]', '{bio: x}'):
        check(f'parse: broken reply {bad!r} is None', fill_all.parse_reply(bad) is None)

    draft = fill_all.proposal(GOOD, VOICES)
    check('proposal: bio and assumed', draft['bio'].startswith('Vega is a Nord') and draft['assumed'] == 'her age; her home')
    check('proposal: background, sex lower case', draft['background'] == {'race': 'Nord', 'sex': 'female', 'role': 'ranger',
                                                                        'religion': 'follows Kyne', 'values': 'loyal; never steals'})
    check('proposal: facts without repeats or blanks', draft['facts'] == ['Favourite food: venison'])
    check('proposal: knows lines from a string', draft['knows'] == ['the old paths of the Pale', 'Dawnstar'])
    check('proposal: voice spelled as in the list', draft['voice'] == 'FemaleEvenToned')
    levels = draft['knowledge']
    check('proposal: template matched, levels clamped, gaps from the template',
          levels['template'] == 'scholar' and levels['areas']['village'] == 5 and levels['areas']['hold'] == 2
          and levels['topics']['magic'] == 1 and levels['areas']['tamriel'] == awareness.TEMPLATES['scholar']['areas']['tamriel']
          and set(levels['areas']) == set(awareness.AREAS) and set(levels['topics']) == set(awareness.TOPICS), levels)
    empty = fill_all.proposal({}, VOICES)
    check('proposal: missing keys give empty sections', empty == {'bio': '', 'assumed': '', 'background': dict.fromkeys(
        fill_all.BACKGROUND_KEYS, ''), 'facts': [], 'knows': [], 'voice': '', 'knowledge': None}, empty)
    odd = fill_all.proposal({'bio': 5, 'background': 'x', 'facts': 'a\nb', 'voice_model': 'Robot', 'knowledge': {'areas': 'x'},
                             'assumed': 'nothing'}, VOICES)
    check('proposal: odd types tolerated', odd['bio'] == '' and odd['facts'] == ['a', 'b'] and odd['voice'] == ''
          and odd['assumed'] == '' and odd['knowledge']['areas'] == dict.fromkeys(awareness.AREAS, fill_all.MIDDLE_LEVEL), odd)
    check('proposal: None reply', fill_all.proposal(None)['facts'] == [])

    asked = []
    draft, said = fill_all.ask_fill(lambda s, t: asked.append(t) or fenced, 'Vega', '', 'notes', VOICES)
    check('ask_fill: one request, a draft', len(asked) == 1 and draft['voice'] == 'FemaleEvenToned' and 'Draft ready' in said)
    draft, said = fill_all.ask_fill(lambda s, t: 1 / 0, 'Vega', '', 'notes', VOICES)
    check('ask_fill: a failing model never raises', draft is None and said.startswith('Could not ask the model'))
    draft, said = fill_all.ask_fill(lambda s, t: 'Sorry, no.', 'Vega', '', 'notes', VOICES)
    check('ask_fill: no JSON', draft is None and 'expected form' in said)
    draft, said = fill_all.ask_fill(lambda s, t: '{"other": 1}', 'Vega', '', 'notes', VOICES)
    check('ask_fill: an empty answer', draft is None and 'empty' in said)
    check('levels as text and back', fill_all.levels_from_text(fill_all.levels_text(levels), 'scholar') == levels)
    back = fill_all.levels_from_text('village 2, magic 9, nonsense', 'farmer')
    check('levels text: given, clamped, rest from the template', back['areas']['village'] == 2 and back['topics']['magic'] == 5
          and back['areas']['hold'] == awareness.TEMPLATES['farmer']['areas']['hold'], back)


# --- the NPC page: draft, save mapping, awareness ------------------------------------------------------------------------
def part_page(tmp: Path):
    conv = tmp / 'conversations'
    (conv / 'P1').mkdir(parents=True)
    lw_state.DATA_DIR = str(tmp / 'channel')
    os.makedirs(tmp / 'channel' / 'npc')
    C.PATH = str(tmp / 'chars.json')
    csv = tmp / 'skyrim_characters.csv'
    csv.write_text('name,voice_model,bio,race,base_id,ref_id\n'
                   'Lydia,FemaleEvenToned,Lydia is a housecarl.,Nord,0A2C94,0A2C8E\n'
                   'Hulda,FemaleSultry,Hulda runs the Bannered Mare.,Nord,013BA3,013BA4\n', encoding='utf-8')
    P.CSV, P.OVERRIDES, P.PRESETS = str(csv), str(tmp / 'overrides'), str(tmp / 'presets.json')
    (tmp / 'channel' / 'npc' / '0A2C94.json').write_text(json.dumps({
        'string': {'name': 'Lydia', 'race': 'Nord', 'sex': 'female', 'home': 'Breezehome', 'hold': 'Whiterun',
                   'ref_id': '000A2C8E'}, 'int': {'follower': 1, 'minor': 0}}), encoding='utf-8')
    store = memory.MemoryStore(str(conv), 'P1')
    store.save('Lydia', '0A2C8E', dict(memory.empty(), recent=[{'day': 3, 'hour': 9, 'text': 'We fought a dragon.',
                                                                 'witnesses': ['Lydia']}]))
    U.save_override(P.OVERRIDES, {'name': 'Vega', 'race': 'Nord', 'base_id': '', 'bio': '', 'voice_model': ''},
                    {'bio': 'Vega mod page: install with MO2. Vega is a ranger from the Pale.'}, str(csv))
    P.npc_list(str(conv), 'P1', followers=set())

    # a mod NPC Mantella has never seen: Fill everything's race and sex go into the override; a known race is kept
    unseen = {'name': 'Erienne', 'race': '', 'base_id': '', 'bio': '', 'voice_model': ''}
    made = json.loads(open(U.save_override(P.OVERRIDES, unseen, {'bio': 'Erienne is a sword for hire.'}, str(csv),
                                           race='Imperial', gender='female'), encoding='utf-8').read())
    check('unseen mod NPC: race and gender from the draft', made.get('race') == 'Imperial' and made.get('gender') == 'Female', made)
    kept = json.loads(open(U.save_override(P.OVERRIDES, {'name': 'Kiki', 'race': 'Breton', 'gender': 'Female', 'base_id': ''},
                                           {'bio': 'Kiki bio.'}, str(csv), race='Nord', gender='male'), encoding='utf-8').read())
    check('...a race and gender Mantella has stay', kept.get('race') == 'Breton' and 'gender' not in kept, kept)

    saved_levels = []
    stored = {}
    awareness.save = lambda key, levels, source='user': saved_levels.append((key, levels, source))
    awareness.get = lambda key: stored.get(key)

    vega = P.context(str(conv), 'P1', 'Vega')
    lydia = P.context(str(conv), 'P1', 'Lydia')
    check('page: Vega has no save part, Lydia has', vega.store is None and lydia.store is not None)

    said, ready, note = P.fill_check(vega, None, 'notes')
    check('fill check: no model reachable', not ready and 'newer Mantella' in said)
    said, ready, note = P.fill_check(vega, lambda s, t: '', '   ')
    check('fill check: nothing pasted and no default', not ready and 'Paste' in said)
    said, ready, note = P.fill_check(vega, lambda s, t: '', vega.row['bio'])
    check('fill check: size shown before anything is sent', ready and 'tokens' in note and 'Send' in said, note)

    before = sorted(os.listdir(P.OVERRIDES)), os.path.exists(C.PATH)
    reply = json.dumps(dict(GOOD, voice_model='FemaleSultry'))
    draft, said = P.fill_run(vega, lambda s, t: reply, vega.row['bio'])
    check('fill run: a draft, nothing written', draft is not None and draft['voice'] == 'FemaleSultry'
          and (sorted(os.listdir(P.OVERRIDES)), os.path.exists(C.PATH)) == before and not saved_levels, said)
    view = P.fill_view(draft)
    check('draft view: every key, filled sections ticked', set(view) == set(P.FILL_KEYS) and view['fl_use_bio']
          and view['fl_use_bg'] and view['fl_use_voice'] and view['fl_use_levels'] and 'her age' in view['fl_assumed'])
    check('draft view: an empty section starts unticked', not P.fill_view(fill_all.proposal({'bio': 'x'}))['fl_use_facts'])

    inputs = [view[k] for k in P.FILL_INPUTS]
    ticked = P.fill_ticked(*inputs)
    check('ticked: every filled section', set(ticked) == {'bio', 'background', 'facts', 'knows', 'voice', 'knowledge'}, ticked)
    none = P.fill_ticked(*[False if k.startswith('fl_use_') else view[k] for k in P.FILL_INPUTS])
    check('ticked: nothing ticked, nothing to save', none == {} and P.save_fill(vega, none) == 'Nothing is ticked; nothing saved.')
    check('nothing saved without Save ticked', (sorted(os.listdir(P.OVERRIDES)), os.path.exists(C.PATH)) == before)

    said = P.save_fill(vega, ticked)
    row = P.character_row(vega.p)
    check('save: bio and voice through the override file', row['bio'].startswith('Vega is a Nord ranger')
          and row['voice_model'] == 'FemaleSultry', (said, row))
    entry = C.entry_for('Vega', 'Nord')
    custom = C.custom_lines(entry.get('custom', ''))
    check('save: Background fields', entry.get('religion') == 'follows Kyne' and entry.get('values') == 'loyal; never steals'
          and (entry.get('pinned') or {}).get('role') == 'ranger', entry)
    check('save: no save known, facts become custom lines', 'Favourite food: venison' in custom, custom)
    check('save: knows-about lines as custom lines', P.KNOWS_PREFIX + 'Dawnstar' in custom, custom)
    check('save: knowledge through awareness.save with the preset key', saved_levels and saved_levels[-1][0] == 'vega|nord'
          and saved_levels[-1][1]['template'] == 'scholar' and saved_levels[-1][2] == 'user', saved_levels)
    check('save: one report', 'Saved' in said and 'Knowledge levels saved' in said, said)
    check('save: the page reads the new bio', vega.row['bio'].startswith('Vega is a Nord ranger'))

    count = len(saved_levels)
    said = P.save_fill(lydia, {'facts': ['Hates skeevers'], 'voice': 'FemaleSultry'})
    history = [l['value'] for l in F.history(lydia.store, 'Lydia', '0A2C8E')['lines']]
    check('save: with a save, facts go to the facts history', 'Hates skeevers' in history and '1 fact line' in said, (said, history))
    check('save: voice alone keeps the bio', P.character_row(lydia.p)['bio'] == 'Lydia is a housecarl.'
          and P.character_row(lydia.p)['voice_model'] == 'FemaleSultry', P.character_row(lydia.p))
    check('save: an unticked section is not touched', len(saved_levels) == count and C.entry_for('Lydia', 'Nord').get('religion', '') == '')

    # the What they know accordion
    view = P.awareness_view(lydia)
    check('awareness: nothing yet, sliders in the middle', view['aw_template'] is None and 'Not rated' in view['aw_source']
          and all(view['aw_' + k] == fill_all.MIDDLE_LEVEL for k in awareness.AREAS + awareness.TOPICS), view)
    stored['lydia|nord'] = {'template': 'guard', 'areas': {'village': 5, 'hold': 4, 'skyrim': 2, 'tamriel': 1},
                            'topics': {'politics': 3, 'magic': 1}, 'source': 'auto'}
    view = P.awareness_view(lydia)
    check('awareness: loaded from get()', view['aw_template'] == 'guard' and view['aw_hold'] == 4 and view['aw_magic'] == 1
          and view['aw_daedra'] == fill_all.MIDDLE_LEVEL and 'by itself' in view['aw_source'], view)
    check('awareness: a template fills the sliders', P.template_levels('farmer')['aw_wilds'] == awareness.TEMPLATES['farmer']['topics']['wilds']
          and P.template_levels('nobody') == {})
    said = P.save_awareness(lydia, 'guard', *range(1, len(P.LEVEL_KEYS) + 1))
    key, levels, source = saved_levels[-1]
    check('awareness: saved with save()', key == 'lydia|nord' and source == 'user' and levels['areas']['village'] == 1
          and levels['topics']['wilds'] == 5 and 'Saved' in said, saved_levels[-1])
    check('awareness: short input refused', 'did not arrive' in P.save_awareness(lydia, 'guard', 1, 2))
    check('load_view has the awareness keys and closes a draft', all(k in P.load_view(lydia) for k in P.AW_KEYS)
          and P.load_view(lydia)['fill_panel'] == {'__update__': {'visible': False}})

    # the page wiring: Save ticked saves through the same handler, Send shows the draft
    gr = Gr()
    P.build(gr, None, lambda: None, str(conv))
    save_btn = named(gr, 'Button', 'Save ticked')
    _, handler, ins, outs = save_btn.fns[0]
    check('Save ticked has the draft fields as inputs', len(ins) == 2 + len(P.FILL_INPUTS))
    out = handler('P1', 'Hulda', *[False if k.startswith('fl_use_') else '' for k in P.FILL_INPUTS])
    check('Save ticked with nothing ticked keeps the draft open', out[0].startswith('Nothing is ticked') and out[1] == {'visible': True}
          and len(out) == len(outs), out[:2])
    send = named(gr, 'Button', 'Send')
    _, handler, ins, outs = send.fns[0]
    out = handler('P1', 'Vega', 'notes')
    check('Send without a model says so and shows no draft', 'newer Mantella' in out[0] and len(out) == len(outs), out[:3])


part_mode()
part_fill_all()
saved_get, saved_save = awareness.get, awareness.save
with tempfile.TemporaryDirectory() as tmp:
    try:
        part_page(Path(tmp))
    finally:
        awareness.get, awareness.save = saved_get, saved_save

print(f"\n{len(FAILS)} failed" if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
