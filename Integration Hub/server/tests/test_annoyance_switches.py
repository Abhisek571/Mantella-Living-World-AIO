"""Offline tests for the Annoyances switches the Hub server reads itself (annoyances.HUB_KEYS): each line is there while
its key is allowed and gone once the game writes 0 for it (gossip_news, reputation_line, strangeness, debt_lines,
broken_promises, grudges, intimacy_lines), and a witness still reacts to a killing they just saw with gossip off.
Run with a Python 3.11: test_annoyance_switches.py <repo server dir>"""
import json
import os
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(SERVER))
import living_world as LW
from living_world import action_filter, annoyances, embed, lw_state, memory, news as N, npc_page_ui, sheet, worldlog as W
memory.SUMMARY_RETRY_SECONDS = 0
embed.use(None)

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)[:600]) if not cond else ''))
    if not cond:
        FAILS.append(name)


PLAYER = 'Brom'
SVEN = {"int": {"follower": 0, "minor": 0}, "string": {"hold": "Whiterun", "home": "Sven's House", "home_town": "Riverwood",
                                                      "name": "Sven", "ref_id": "00013491", "sex": "male", "town": "Riverwood"}}
CAMILLA = {"int": {"follower": 0, "minor": 0}, "string": {"hold": "Whiterun", "home": "Riverwood Trader", "home_town": "Riverwood",
                                                         "name": "Camilla Valerius", "ref_id": "00013488", "sex": "female",
                                                         "town": "Riverwood"}}
MURDER = {"by_player": True, "crime": "murder", "day": 0.62, "hold": "Whiterun", "id": "murder-00013486-620",
          "place": "Sleeping Giant Inn", "player": PLAYER, "town": "Riverwood",
          "victim": {"base": "013479", "name": "Orgnar", "ref_id": "00013486", "thalmor": 0},
          "witnesses": [{"base": "01347F", "name": "Sven", "ref_id": "00013491"}]}


def switches(**values) -> None:
    """The bridge file as the game writes it: {"int": {key: 0}} for each key turned off."""
    path = os.path.join(lw_state.DATA_DIR, annoyances.FILE)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'int': values}, f)
    lw_state._memo.clear()


def allow_all() -> None:
    switches()


# --- the keys are the ones the table and the server agree on -------------------------------------------------------------
KEYS = ('gossip_news', 'reputation_line', 'strangeness', 'debt_lines', 'broken_promises', 'grudges', 'intimacy_lines')
check('every new key is read by this server', set(KEYS) <= set(annoyances.HUB_KEYS), set(KEYS) - set(annoyances.HUB_KEYS))
check('no switch for a fresh killing (a witness reacting is basic awareness)', 'fresh_killing' not in annoyances.HUB_KEYS)
check('Gossip and reputation, and Grudges, start on', annoyances.GROUP_DEFAULTS.get('gossip') is True
      and annoyances.GROUP_DEFAULTS.get('grudges') is True)
check('nine groups, shown in the agreed order', [g[0] for g in annoyances.displayed_groups()]
      == ['walkups', 'followers', 'reminders', 'gossip', 'grudges', 'favour', 'money', 'scenes', 'hearing'])

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    lw_state.DATA_DIR = str(tmp / 'channel')
    os.makedirs(lw_state.DATA_DIR)
    allow_all()

    # --- gossip_news: news reaches people who were not there; a witness still has it on their mind -----------------------
    store = memory.MemoryStore(str(tmp / 'conversations'), 'GOSSIP')
    W.from_crime(store, MURDER, PLAYER)
    sven = W.identify(dict(lw_state._flatten(SVEN), base_id='01347F'), {'store': store})
    camilla = W.identify(dict(lw_state._flatten(CAMILLA), base_id='01347B'), {'store': store})
    seen = N.catch_up(store, sven, 0.65, {'store': store, 'seen_only': True})
    check('gossip off: the witness still learns what they saw', seen and seen[0]['how'] == 'seen', seen)
    fresh = N.fresh_text(['Sven'])
    check('gossip off: the fresh killing is still on the witness\'s mind (fresh_killing keeps working)',
          'saw this happen a short while ago' in fresh, fresh)
    rumour_off = N.catch_up(store, camilla, 4.0, {'store': store, 'seen_only': True})
    check('gossip off: no rumour reaches someone who was not there', rumour_off == [], rumour_off)
    rumour_on = N.catch_up(store, camilla, 4.1, {'store': store})
    check('gossip on: the rumour reaches her later', rumour_on and rumour_on[0]['how'] == 'rumour', rumour_on)
    init_source = (SERVER / 'living_world' / '__init__.py').read_text(encoding='utf-8')
    check('the talk start passes the gossip switch to the news', "'seen_only': not annoyances.allowed('gossip_news')" in init_source)

    # --- reputation_line and strangeness: the call sites in the system prompt and the newest message ---------------------
    old_reputation, old_strangeness = LW.reputation.text, LW.strangeness.text
    LW.reputation.text = lambda *a, **k: 'Word in the hold: Brom fought a dragon.'
    LW.strangeness.text = lambda *a, **k: 'Sven notices Camilla is not herself.'
    try:
        LW._last_store.update(store=memory.MemoryStore(str(tmp / 'conversations'), 'REPUTE'), people=[('Sven', '013491')])
        speakers = [{'name': 'Sven', 'base_id': '01347F', 'ref_id': '00013491', 'minor': 0}]
        check('reputation allowed: the line is there', 'fought a dragon' in LW._reputation(speakers))
        switches(reputation_line=0)
        check('reputation off: no line', LW._reputation(speakers) == '')
        allow_all()
        odd_store = LW._last_store['store']
        check('strangeness allowed: the line is there', 'not herself' in LW._strangeness(odd_store))
        switches(strangeness=0)
        check('strangeness off: no line', LW._strangeness(odd_store) == '')
        allow_all()
    finally:
        LW.reputation.text, LW.strangeness.text = old_reputation, old_strangeness

    # --- debt_lines, grudges, intimacy_lines: the sheet's slots ------------------------------------------------------------
    mem = memory.empty()
    mem['facts'] = [{'kind': 'promise', 'text': 'Brom owes Sven 50 gold.', 'by': PLAYER, 'day': 3, 'due_day': -1, 'status': 'open'}]
    mem['recent'] = [{'day': 2, 'hour': 10, 'text': 'Brom and I spent the night together.', 'flags': ['intimacy']},
                     {'day': 4, 'hour': 11, 'text': 'Brom struck me in the square.', 'flags': ['harmed']}]
    npc = {'name': 'Sven'}

    def sheet_text() -> str:
        return '\n'.join(sheet.player_lines(mem, npc, {}, PLAYER))
    text = sheet_text()
    check('sheet allowed: debt, wrong and intimacy lines are there', '- Debt:' in text and '- Wrong:' in text and '- Intimacy:' in text, text)
    for key, label in (('debt_lines', '- Debt:'), ('grudges', '- Wrong:'), ('intimacy_lines', '- Intimacy:')):
        switches(**{key: 0})
        text = sheet_text()
        others = [other for k, other in (('debt_lines', '- Debt:'), ('grudges', '- Wrong:'), ('intimacy_lines', '- Intimacy:')) if k != key]
        check(f'{key} off: its line is gone, the others stay', label not in text and all(o in text for o in others), text)
    switches(grudges=0)
    module = {'wrong': [('- Wrong (World): Brom stole from Sven.', False)]}
    check('grudges off: a module\'s line in the slot is gone too',
          'stole' not in '\n'.join(sheet.player_lines(mem, npc, {}, PLAYER, module=module)))
    allow_all()

    # --- broken_promises: a lapsed promise becomes a held-against memory only while allowed --------------------------------
    def lapse(**off) -> list:
        switches(**off)
        promised = memory.empty()
        promised['facts'] = [{'kind': 'promise', 'text': 'Brom will bring Sven a sword.', 'by': PLAYER, 'day': 1, 'due_day': 2,
                              'status': 'open'}]
        memory.add_promises(promised, '{}', 2 + memory.LAPSE_DAYS + 1)
        return [e for e in promised['recent'] if 'broken_promise' in (e.get('flags') or [])]
    check('broken promises allowed: the memory is added', len(lapse()) == 1)
    check('broken promises off: no memory, the promise still lapses', lapse(broken_promises=0) == [])
    allow_all()

    # --- debt_lines also keeps the debt out of the promises in the facts list; it stays stored -------------------------
    owed = memory.empty()
    owed['facts'] = [{'kind': 'promise', 'text': 'Brom owes Sven 50 gold.', 'by': PLAYER, 'day': 3, 'due_day': -1, 'status': 'open'},
                     {'kind': 'promise', 'text': 'Brom will bring Sven a sword.', 'by': PLAYER, 'day': 3, 'due_day': -1, 'status': 'open'}]
    on_text = memory.facts_text(owed, [], 5, PLAYER, 'Sven', 400)
    off_text = memory.facts_text(owed, [], 5, PLAYER, 'Sven', 400, debts=False)
    check('debts allowed: the debt is among the promises', '50 gold' in on_text, on_text)
    check('debts off: the debt is left out, other promises stay', '50 gold' not in off_text and 'sword' in off_text, off_text)
    check('debts off: the debt is still stored', any('owes' in f['text'] for f in owed['facts']))
    check('memory_text passes the debt switch', "debts = annoyances.allowed('debt_lines')" in
          (SERVER / 'living_world' / 'memory.py').read_text(encoding='utf-8'))

    # --- the Characters page says which rows a switch keeps out of the prompt -------------------------------------------
    switches(debt_lines=0)
    check('a switched-off slot gets a not-sent note naming its group', sheet.not_sent_note('debt') == 'not sent: Money and bounties is off')
    check('a slot with no switch, or one allowed, gets none', sheet.not_sent_note('met') == '' and sheet.not_sent_note('wrong') == '')
    row = {'label': 'Debt', 'value': 'Brom owes Sven 50 gold.', 'source': 'memory', 'locked': False, 'was': '',
           'not_sent': sheet.not_sent_note('debt')}
    check('the page shows the note', 'not sent: Money and bounties is off' in npc_page_ui._sheet_row_html(row))
    check('the Characters rows carry the note', 'not_sent_note(slot)' in
          (SERVER / 'living_world' / 'characters.py').read_text(encoding='utf-8'))
    allow_all()

    # --- own_leave: a follower's leave runs only when the player asks, while Losing favour is off ------------------------
    def followers(**values):
        with open(os.path.join(lw_state.DATA_DIR, annoyances.FOLLOWERS_FILE), 'w', encoding='utf-8') as f:
            json.dump({'int': values}, f)
        lw_state._memo.clear()

    def leave(line):
        LW._player_line['text'] = line
        acts = [{'identifier': 'mantella_mlw_order', 'arguments': {'source': ['Lydia'], 'order': 'leave'}},
                {'identifier': 'mantella_mlw_order', 'arguments': {'source': ['Lydia'], 'order': 'wait'}}]
        return [a['arguments']['order'] for a in LW._check_actions(acts, {'default_speaker': None})]
    followers(own_leave=0)
    check('own_leave off: a leave the player did not ask for is dropped, other orders stay', leave('Nice weather today.') == ['wait'])
    check('own_leave off: "you can go home now" lets the leave run', leave('Thanks, Lydia, you can go home now.') == ['leave', 'wait'])
    check('own_leave off: "we part ways here" lets it run', leave('I think we should part ways here.') == ['leave', 'wait'])
    check('own_leave off: a plain "leave this cave" is no dismissal', leave("Let us leave this cave.") == ['wait'])
    followers(own_leave=1)
    check('own_leave on: the leave runs', leave('Nice weather today.') == ['leave', 'wait'])
    followers()
    check('own_leave missing: the leave runs', leave('Nice weather today.') == ['leave', 'wait'])
    followers(own_leave=0)
    for said in ('Lydia, leave.', 'I want you to leave', 'Go away.', "You're fired.", 'You are dismissed.', 'Go home, Lydia.',
                 'Wait here and stay.', 'Get lost.'):
        check(f'own_leave off: "{said}" asks the follower to go', leave(said) == ['leave', 'wait'])
    for said in ("Let's leave.", 'We leave at dawn.', 'Leave this place behind us.', "I'll leave now."):
        check(f'own_leave off: "{said}" is no dismissal', leave(said) == ['wait'])
    LW._talk_language['name'] = 'German'
    check('own_leave off in a German talk: the check is skipped, the leave runs', leave('Schoenes Wetter heute.') == ['leave', 'wait'])
    LW._talk_language['name'] = 'English'
    drop_source = (SERVER / 'living_world' / '__init__.py').read_text(encoding='utf-8')
    body = drop_source[drop_source.index('def _drop_unasked_leave'):drop_source.index('def _ungated_actions')]
    check('a dropped leave adds nothing on screen (only a log line)', 'MantellaAddEvent' not in body and 'notify' not in body.lower())
    check('the talk language is noted at talk start', "_talk_language['name'] = getattr(ctx.get('summaries'), '_Summaries__language_name'" in drop_source)
    followers()

    # --- Habits: identity facts are never pushed out by the cap ---------------------------------------------------------
    from living_world import characters as CH
    rows = [{'key': 'fact_surv_meal', 'day': 9, 'expires': 11, 'priority': 2, 'text': 'meal'},
            {'key': 'fact_surv_bed', 'day': 9, 'expires': 10, 'priority': 2, 'text': 'bed'},
            {'key': 'fact_surv_v_saw', 'day': 8, 'expires': -1, 'priority': 2, 'text': 'saw'},
            {'key': 'fact_surv_v_player', 'day': -1, 'expires': -1, 'priority': 2, 'text': 'is a vampire'},
            {'key': 'fact_surv_v_self', 'day': -1, 'expires': -1, 'priority': 2, 'text': 'pure-blood'}]
    order = [r['key'] for r in CH._ranked(rows)]
    check('identity facts rank first, so a cap of 3 keeps them', set(order[:2]) == {'fact_surv_v_player', 'fact_surv_v_self'}, order)
    check('the loyalty fact is routed to the orders slot', CH.MODULE_FACT_ROUTES.get('fact_mlwf_loyalty') == 'orders')

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
