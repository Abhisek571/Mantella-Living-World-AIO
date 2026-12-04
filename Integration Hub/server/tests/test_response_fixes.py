"""Offline tests for the response fixes of 2026-11-24: event lines Mantella puts before the player's words are no trade
ask, no talk of marriage and no name spoken; "known for" counts days like the memories and only real talks; a topic
brought up in a talk the loaded save never had is new; Survival's right-now facts stay out of the once-per-talk memory
block and the greeting; the talk's prompt uses Mantella's own day; Missives jobs written late still reach the prompt.
Run with a Python 3.11: test_response_fixes.py <repo server dir>"""
import sys, tempfile
from pathlib import Path

SERVER = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(SERVER))
import living_world as LW
from living_world import asked_before, bio_evolve, lw_state, memory, npc_block, timeline, trade

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)[:500]) if not cond else ''))
    if not cond:
        FAILS.append(name)


def user(text):
    return {'role': 'user', 'content': text}


# --- trade: item events are no ask ----------------------------------------------------------------------------------
dropped = [user('(Player dropped/gave Potion of Minor Healing)\nHow is business?')]
check('trade: an item event is not the player asking to trade', not trade.wants_trade(trade.player_line(dropped)), trade.player_line(dropped))
check('trade: events only (the request after an action) is no ask', trade.player_line([user('(Lydia dropped/gave Iron Sword)')]) == '')
check('trade: nested event stripped', trade.player_line([user('(Lydia picked up/took Food (Bread)) Hello.')]) == 'Hello.')
check('trade: the player asking still counts', trade.wants_trade(trade.player_line([user('(The location is now Riverwood.) How much for the sword?')])))
check('trade: content blocks still read', trade.player_line([{'role': 'user', 'content': [{'type': 'text', 'text': '(x (y)) I will pay.'}]}]) == 'I will pay.')
check('trade: no wares line on an item event', not trade.trade_turn(dropped) and trade.carry_text(
    [{'name': 'Lucan Valerius', 'carry_gold': 230, 'merchant': 1, 'stock': 'Potion|3|17'}], dropped) == '')
check("trade: a barter menu event is still a trade turn", trade.trade_turn([user("(Lucan Valerius's barter menu opened.)\nHm.")]))
check('trade: _asks ignores nested events', not trade._asks('(Lydia picked up/took Gold (septims)) Hi.') and trade._asks('Can I buy bread?'))

# --- marriage note: the ties event is no talk of marriage -----------------------------------------------------------
speakers = [{'name': 'Alvor', 'marriage_note': 'Alvor cannot be courted for marriage.'}]
ties = [user("(Alvor's ties: wife Sigrid, daughter Dorthe)\nHello.")]
check('marriage: ties event alone gives no note', npc_block.marriage_text(ties, speakers) == '')
check('marriage: the player speaking of marriage still gets it',
      npc_block.marriage_text([user("(Alvor's ties: wife Sigrid) Would you marry me?")], speakers) == '(Alvor cannot be courted for marriage.)')

# --- known for: real talks only ---------------------------------------------------------------------------------------
check('a talk with the player counts', memory.is_player_talk({'day': 3}))
check('news, things told, hooded talks, reloads, fights and radiant talks do not',
      not any(memory.is_player_talk(e) for e in ({'source': 'news'}, {'unrecognised': True}, {'reload': True},
                                                  {'battle': True}, {'radiant': True})))
check('_player_talks keeps its count', memory._player_talks({'recent': [{'day': 1}, {'day': 2, 'source': 'told'}, {'day': 3}]}) == 2)

with tempfile.TemporaryDirectory() as tmp:
    store = memory.MemoryStore(str(Path(tmp) / 'conversations'), 'Player1')
    entries = [{'day': 4, 'source': 'told', 'text': 'Lydia told me about Player.'},  # a rumour on day 3 (+1)
               {'day': 41, 'text': 'Talked with Player.'}]                              # first real talk: game day 40
    mem = store.load('Ysolda', '013BAB')
    mem['recent'] = entries
    store.save('Ysolda', '013BAB', mem)
    saved = dict(LW._last_store)
    real_today, real_current = lw_state.load_today, timeline.current
    try:
        LW._last_store.update(store=store, people=[('Ysolda', '013BAB')])
        timeline.current = lambda *a, **k: None
        lw_state.load_today = lambda: 40
        text = LW._known_for('Player')({'name': 'Ysolda'})
        check('known for: met today reads "the first today", a rumour is no meeting', text == '1 talk with Player remembered, the first today', text)
        lw_state.load_today = lambda: 45
        text = LW._known_for('Player')({'name': 'Ysolda'})
        check('known for: five days later', text.endswith('the first 5 days ago'), text)
    finally:
        LW._last_store.clear()
        LW._last_store.update(saved)
        lw_state.load_today, timeline.current = real_today, real_current

    # --- asked before: a talk the loaded save never had -------------------------------------------------------------
    people = [('Camilla Valerius', '013488')]
    talk_a = timeline.Branch({'seq': 5, 'id': 'A', 'parent': 'P', 'open': True}, {'links': {'P': ['', 4]}, 'gone': []})
    # an earlier save (after talk P) loaded the same day: the new talk B is numbered 5 again, A is not on its line
    talk_b = timeline.Branch({'seq': 5, 'id': 'B', 'parent': 'P', 'open': True}, {'links': {'P': ['', 4], 'A': ['P', 5]}, 'gone': []})
    real_current = timeline.current
    try:
        timeline.current = lambda *a, **k: talk_a
        asked_before.Tracker().notes([user('What do you know about Bleak Falls Barrow?')], people, store, 'Player', 12)
        check('asked: the talk is stamped', store.load(*people[0]).get('asked_talk', {}).get('Bleak Falls Barrow') == {'talk': 'A', 'seq': 5},
              store.load(*people[0]).get('asked_talk'))
        timeline.current = lambda *a, **k: talk_b
        note = asked_before.Tracker().notes([user('Tell me about Bleak Falls Barrow.')], people, store, 'Player', 12)
        check('asked: a talk the loaded save never had does not count', note == '', note)
        timeline.current = lambda *a, **k: timeline.Branch({'seq': 6, 'id': 'C', 'parent': 'B', 'open': True},
                                                           {'links': {'P': ['', 4], 'A': ['P', 5], 'B': ['P', 5]}, 'gone': []})
        note = asked_before.Tracker().notes([user('Bleak Falls Barrow, again.')], people, store, 'Player', 12)
        check('asked: on its own line it counts again', note.startswith('(Player brought up Bleak Falls Barrow'), note)
        timeline.current = lambda *a, **k: None
        asked_before.Tracker().notes([user('What about Riverwood?')], people, store, 'Player', 12)
        check('asked: without a talk counter nothing is stamped', 'Riverwood' not in store.load(*people[0]).get('asked_talk', {}))
    finally:
        timeline.current = real_current

    # --- others note: a bystander named only by the nearby list -------------------------------------------------------
    bio_evolve.edit(store, 'Sigrid', '013BA1', others='She keeps the house running.')
    nearby_only = [user('(Background, not said by anyone: also around, not in this talk: Sigrid. Bring them up only if someone in the talk does or they join in.) Hello.')]
    check('others: the nearby list names nobody spoken of', 'About Sigrid' not in bio_evolve.others_text(store, [('Alvor', '013BA0')], nearby_only))
    check('others: the player naming her still gets it', 'About Sigrid' in bio_evolve.others_text(store, [('Alvor', '013BA0')], [user('Where is Sigrid?')]))
    check('others: an NPC naming her still gets it', 'About Sigrid' in bio_evolve.others_text(
        store, [('Alvor', '013BA0')], [user('Hi.'), {'role': 'assistant', 'content': 'Sigrid is at home.'}]))

# --- Survival right-now facts ----------------------------------------------------------------------------------------
npc = {'name': 'Lydia', 'fact_surv_cold': '-1|0|3|Player is freezing.', 'fact_surv_meal': '3|5|2|You and Player shared a meal.',
       'fact_maras_x': '-1|-1|1|You are married to Player.'}
import inspect
from living_world import characters
check('memory block: no module facts any more (one fact place: the sheet)', not hasattr(LW, 'lasting_facts')
      and 'facts_for' not in inspect.getsource(LW._memory_text))
liked = dict(npc, fact_surv_cold='-1|3|3|Player is freezing.', fact_mlwt_prefs='4|-1|2|Likes hugs.', fact_mae_favourites='4|-1|2|Favourite positions with Player: spooning.')
on_sheet = characters.fact_lines(liked, {}, 'Player', installed=None, today=3)
check("sheet: Survival's right-now facts left out", not any('freezing' in l for l in on_sheet), on_sheet)
check('sheet: the other facts once each', on_sheet.count('- Partner: You are married to Player.') == 1
      and on_sheet.count('- Habits: You and Player shared a meal. (today)') == 1
      and on_sheet.count('- Likes hugs.') == 1, on_sheet)
check("right-now facts still go with each reply", 'Player is freezing.' in LW.now_facts_line([npc], 0, None))
no_food = dict(npc, fact_surv_supplies='-1|0|2|Player is carrying no food.')
check("Survival's day-long right-now facts (no food) go with each reply too",
      'Player is carrying no food.' in LW.now_facts_line([no_food], 0, None))
real_talk_day = LW._last_store.get('talk_day')
LW._last_store['talk_day'] = 42
check("the Background's day is the talk's start day the memory hook noted", LW._talk_day() == 42)
LW._forget_talk_day()
real_file_day = lw_state.load_today
lw_state.load_today = lambda: 7
check('after the talk ends the old day is forgotten (the day file again)', LW._talk_day() == 7)
LW._memory_text('stock', {'game_days': 51.5})  # no store: the hook returns early, but notes the day first
check('the day is noted even when the hook has no store', LW._talk_day() == 51 - memory.MANTELLA_DAY)
check('talk end forgets the day', '_forget_talk_day()' in inspect.getsource(LW._summarize))
lw_state.load_today = real_file_day
LW._last_store['talk_day'] = real_talk_day
check('greeting: no reply yet', not LW._has_reply([{'role': 'system', 'content': 's'}, user('(greet)')]))
check('after the greeting', LW._has_reply([user('(greet)'), {'role': 'assistant', 'content': 'Hello.'}]))

# --- the talk's day ---------------------------------------------------------------------------------------------------
real_today = lw_state.load_today
try:
    lw_state.load_today = lambda: 10  # the last talk's day, still in the file
    check("today: Mantella's own time wins over the file", LW._today_at_start(16.5) == 15)
    check('today: the file without it', LW._today_at_start(None) == 10 and LW._today_at_start('x') == 10)
    check('today: a time before day one is not trusted', LW._today_at_start(0.5) == 10)
finally:
    lw_state.load_today = real_today

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
