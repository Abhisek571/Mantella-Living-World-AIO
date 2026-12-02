"""Offline tests for what a custom event changes (server/living_world/effects.py, through events.py): unseen: covers,
proof: shown to the talk, deal: debts, their undo / edit / restore, child safety and stacking with silent:.
Run with a Python 3.11: test_event_effects.py <repo server dir>"""
import json, sys, tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import characters, effects, embed, events as E, lw_state, memory, news, sheet, worldlog as W
memory.SUMMARY_RETRY_SECONDS = 0
embed.use(None)

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


class Char:
    def __init__(self, name, ref_id):
        self.name, self.ref_id = name, ref_id


PLAYER = 'Kai'
MIN = 1 / 1440
lydia, ysolda, braith = Char('Lydia', '0A2C94'), Char('Ysolda', '013BAB'), Char('Braith', '013BB7')


def speaker(name, ref, place='Whiterun', minor=0):
    return {'name': name, 'ref_id': ref, 'location': place, 'town': place, 'here_hold': 'Whiterun', 'minor': minor}


WHITERUN = [speaker('Lydia', '0A2C94'), speaker('Ysolda', '013BAB')]


def ctx(game_time, chars=(lydia, ysolda), speakers=WHITERUN, first=False):
    """game_time in GameDaysPassed; Mantella's clock carries + 1."""
    return {'player': PLAYER, 'characters': list(chars), 'game_days': game_time + memory.MANTELLA_DAY, 'is_first': first,
            'speakers': list(speakers)}


def typed(store, text, game_time, **kw):
    E.process([text + '\n'], ctx(game_time, **kw), store)
    return E.load(store)[-1]


def mem(store, char):
    return store.load(char.name, char.ref_id)


def shown_texts(store, char):
    return [e['text'] for e in sheet._shown(mem(store, char))]


def place(name):
    return {'location': name, 'town': name, 'hold': 'Whiterun'}


# --- the prefixes -----------------------------------------------------------------------------------------------------
check('stacked prefixes in any order', E.split_prefixes('silent: unseen 30: proof: We slip away')
      == (E.SILENT, {'unseen': 30, 'proof': True}, 'We slip away'), E.split_prefixes('silent: unseen 30: proof: We slip away'))
check('...the mode prefix after an effect too', E.split_prefixes('proof: silent: The seal is real')
      == (E.SILENT, {'proof': True}, 'The seal is real'))
check('unseen: is 60 game minutes, at most 180', E.split_prefixes('unseen: x')[1] == {'unseen': 60}
      and E.split_prefixes('unseen 500: x')[1] == {'unseen': 180} and E.split_prefixes('Unseen 0: x')[1] == {'unseen': 1})
check('plain text has no effects', E.split_prefixes('Lydia trips') == (None, {}, 'Lydia trips'))
check('parse keeps its old shape', E.parse('react: deal: Lydia owes me 5 gold for bread\n') == (E.NARRATED, 'Lydia owes me 5 gold for bread'))
deal = effects.parse_deal('I owe Ysolda 1,200 gold for the horse in 7 days', PLAYER)
check('deal: "I owe" names the player', deal and deal['text'] == 'Kai owes Ysolda 1200 gold for the horse' and deal['days'] == 7, deal)
check('deal: "owes me"', effects.parse_deal('Lydia owes me 50 gold for bread.', PLAYER)['text'] == 'Lydia owes Kai 50 gold for bread')
check('deal: loose wording is not parsed', effects.parse_deal('Lydia will pay me back someday', PLAYER) is None)
check('the model reads a note per effect', 'proof' in E.sent_text('x', E.NARRATED, {'proof': True}) and
      E.parse(E.sent_text('x', E.SILENT, {'proof': True, 'unseen': 60}) + '\n') == (E.SILENT, 'x'))

with tempfile.TemporaryDirectory() as tmp:
    lw_state.DATA_DIR = str(Path(tmp) / 'data')
    Path(lw_state.DATA_DIR).mkdir()
    store = memory.MemoryStore(str(Path(tmp) / 'conversations'), 'P1')
    cover_path = Path(lw_state.DATA_DIR) / effects.COVER_FILE
    E.end_talk()

    # --- unseen: ---------------------------------------------------------------------------------------------------
    start = 10.5
    row = typed(store, 'silent: unseen 30: Kai kisses Ysolda in the market', start, first=True)
    cover = json.loads(cover_path.read_text(encoding='utf-8')) if cover_path.exists() else {}
    check('unseen: the game channel has the cover', cover.get('string', {}).get('location') == 'Whiterun'
          and abs(cover.get('float', {}).get('until', 0) - (start + 30 * MIN)) < 1e-9 and cover['string']['id'] == row['id'], cover)
    check('...stacked with silent:', row['mode'] == E.SILENT and row['effects'] == {'unseen': 30} and E.SILENT_NOTE in row['shown']
          and effects.NOTES['unseen'] in row['shown'] and not E._changed(row), row)
    inside = W.log_event(store, 'crime', 'Kai stole a sweetroll.', 'Someone stole a sweetroll.', start + 20 * MIN, place('Whiterun'),
                         present=[W.person('Lydia', '', '0A2C94')], event_id='steal-in')
    later = W.log_event(store, 'crime', 'Kai stole a cabbage.', 'Someone stole a cabbage.', start + 31 * MIN, place('Whiterun'),
                        present=[W.person('Lydia', '', '0A2C94')], event_id='steal-after')
    elsewhere = W.log_event(store, 'crime', 'Kai stole a leek.', 'Someone stole a leek.', start + 10 * MIN, place('Riverwood'),
                            present=[W.person('Lydia', '', '0A2C94')], event_id='steal-other')
    check('inside the cover: private', inside and inside.get('covered') == row['id'] and W.is_private(inside), inside)
    check('minute 31: normal', later and not later.get('covered') and not W.is_private(later), later)
    check('another place: normal', elsewhere and not elsewhere.get('covered'), elsewhere)
    W.from_custom_event(store, row, WHITERUN, PLAYER)
    kiss = W.find(store, 'ce-' + row['id'])
    check('the typed intimate event itself is under the cover', kiss and kiss['kind'] == 'intimate' and kiss.get('covered') == row['id'], kiss)
    hulda = {'key': 'n:hulda', 'name': 'Hulda', 'ref': '0001AAAA', 'base': '', 'town': 'Whiterun', 'hold': 'Whiterun'}
    got = {d['id'] for d in news.catch_up(store, hulda, start + 4, {'max': 20, 'ties': {}})}
    check('no news from under the cover; normal news still goes round', 'steal-in' not in got and 'ce-' + row['id'] not in got
          and 'steal-after' in got, got)
    # leaving ends it: a talk in Riverwood at minute 5, then back in Whiterun at minute 20
    E.process(['Kai waves.'], ctx(start + 5 * MIN, speakers=[speaker('Lydia', '0A2C94', 'Riverwood')]), store)
    ended = json.loads(cover_path.read_text(encoding='utf-8'))['float']['until']
    check('a talk somewhere else ends the cover', abs(ended - (start + 5 * MIN)) < 1e-9, ended)
    back = W.log_event(store, 'crime', 'Kai stole a pie.', 'Someone stole a pie.', start + 20 * MIN, place('Whiterun'),
                       present=[W.person('Lydia', '', '0A2C94')], event_id='steal-back')
    check('...and coming back does not bring it back', back and not back.get('covered'), back)
    check('no witness added by a cover', inside['present'] == [W.person('Lydia', '', '0A2C94')], inside['present'])

    # --- proof: ----------------------------------------------------------------------------------------------------
    E.end_talk()
    proof = typed(store, "proof: Nazeem stole the Jarl's amulet", 12.0, first=True)
    for char in (lydia, ysolda):
        texts = shown_texts(store, char)
        check(f'proof: {char.name} knows it as proven', any("Nazeem stole the Jarl's amulet" in t and 'clear proof' in t for t in texts), texts)
    hulda_mem = store.load('Hulda', '0001AAAA')
    check('...an NPC not in the talk does not', not any('Nazeem' in e['text'] for e in hulda_mem['recent']))
    lines = sheet.knows_lines(mem(store, lydia))
    check('...a Knows line on the sheet', any(l.startswith('- Knows:') and 'Nazeem' in l for l in lines), lines)
    sheet_lines = characters.fact_lines({'name': 'Lydia'}, {}, PLAYER, memory=mem(store, lydia))
    check('...in the character sheet the model reads', any('Knows' in l and 'Nazeem' in l for l in sheet_lines), sheet_lines)
    rows = characters.sheet_rows({}, {'name': 'Lydia'}, PLAYER, mem(store, lydia))
    check('...and on the Characters page', any(r['label'] == 'Knows' and 'Nazeem' in r['value'] for r in rows),
          [r for r in rows if r['group'] == 'knowledge'])
    record = W.find(store, proof['effect_state']['proof']['record'])
    check('...a private world log record, known to the listeners', record and W.is_private(record) and len(record['known']) == 2, record)
    check('...and the journal row is not news on its own', W.from_custom_event(store, proof, WHITERUN, PLAYER) is None)

    # --- deal: -----------------------------------------------------------------------------------------------------
    row_deal = typed(store, 'deal: Lydia owes me 500 gold for the horse in 7 days', 12.1)
    debts = [f for f in mem(store, lydia)['facts'] if f.get('status') == 'open' and 'owes' in f['text']]
    check('deal: one open debt in the debtor\'s memory', len(debts) == 1 and debts[0]['text'] == 'Lydia owes Kai 500 gold for the horse'
          and debts[0]['by'] == 'Lydia' and debts[0]['due_day'] == row_deal['day'] + 7, debts)
    check('...the sheet shows it', any(l.startswith('- Debt: Lydia owes Kai 500') for l in sheet.player_lines(mem(store, lydia), {'name': 'Lydia'}, {}, PLAYER)))
    typed(store, 'deal: Lydia owes Kai 500 gold for the horse', 12.2)
    check('...no duplicate on repeat', len([f for f in mem(store, lydia)['facts'] if f.get('status') == 'open' and 'horse' in f['text']]) == 1)
    typed(store, 'deal: I owe Ysolda 20 gold for mead', 12.3)
    check('...the player\'s debt goes to the creditor', 'Kai owes Ysolda 20 gold for mead' in memory.open_promises(mem(store, ysolda)))
    loose = typed(store, 'deal: Lydia will pay me back someday', 12.4)
    check('...loose wording adds nothing (left to the summary)', 'deal' not in loose.get('effect_state', {})
          and not any('someday' in f['text'] for f in mem(store, lydia)['facts']), loose.get('effect_state'))
    E.end_talk()
    typed(store, 'proof: Lydia owes me 500 gold for the horse', 13.0, chars=(ysolda,), speakers=[WHITERUN[1]], first=True)
    known = [f for f in mem(store, ysolda)['facts'] if 'horse' in f['text']]
    check('a later proof of the deal copies the debt to the listener as known', len(known) == 1 and known[0].get('known')
          and known[0]['status'] == 'open', known)

    # --- undo, edit, restore ---------------------------------------------------------------------------------------
    E.end_talk()
    full = typed(store, 'unseen: proof: deal: Ysolda owes me 40 gold for the ring', 14.0, first=True)
    check('all three applied', set(full['effect_state']) == {'unseen', 'proof', 'deal'} and cover_path.exists(), full.get('effect_state'))
    E.process(['undo\n'], ctx(14.01), store)
    check('undo removes the cover file', not cover_path.exists())
    check('...hides the proven lines', not any('ring' in l for l in sheet.knows_lines(mem(store, lydia)))
          and not any('ring' in t for t in shown_texts(store, ysolda)))
    check('...and takes the debt back', not any('ring' in t for t in memory.open_promises(mem(store, ysolda))))
    E.restore(store, full['id'])
    check('restore brings them back', cover_path.exists() and any('ring' in l for l in sheet.knows_lines(mem(store, lydia)))
          and any('ring' in t for t in memory.open_promises(mem(store, ysolda))))
    note = E.change(store, full['id'], text='unseen 10: proof: deal: Ysolda owes me 45 gold for the ring')
    cover = json.loads(cover_path.read_text(encoding='utf-8'))
    promises = memory.open_promises(mem(store, ysolda))
    check('an edit shortens the cover and swaps the debt', abs(cover['float']['until'] - (14.0 + 10 * MIN)) < 1e-9
          and 'Ysolda owes Kai 45 gold for the ring' in promises and 'Ysolda owes Kai 40 gold for the ring' not in promises, (note, promises))
    E.change(store, full['id'], remove=True)
    check('taking it back on the Memory page reverts it all', not cover_path.exists() and not any('ring' in t for t in memory.open_promises(mem(store, ysolda)))
          and not any('ring' in l for l in sheet.knows_lines(mem(store, ysolda))))
    E.restore(store, full['id'])
    rings = [f for f in mem(store, ysolda)['facts'] if f.get('status') == 'open' and 'ring' in f['text']]
    check('restore after an edit: exactly one open debt, the edited one', len(rings) == 1 and '45 gold' in rings[0]['text'], rings)
    E.change(store, full['id'], remove=True)

    # --- edits that add or drop a prefix -----------------------------------------------------------------------------
    E.end_talk()
    plain = typed(store, 'Lydia owes me 30 gold for boots', 14.5, first=True)
    check('a plain event has no effects', 'effects' not in plain and not any('boots' in t for t in memory.open_promises(mem(store, lydia))))
    check('the edit box shows the prefixes', effects.prefixes({'unseen': 30, 'proof': effects.SHOWN, 'deal': True}) == 'unseen 30: proof: deal: ')
    E.change(store, plain['id'], text='proof: deal: Lydia owes me 30 gold for boots')
    plain = E.find(store, plain['id'])
    check('an edit that adds prefixes applies them', 'Lydia owes Kai 30 gold for boots' in memory.open_promises(mem(store, lydia))
          and any('boots' in l for l in sheet.knows_lines(mem(store, ysolda))), plain.get('effect_state'))
    check('...with the fields process sets, from the row', abs(plain['game_time'] - (plain['day'] - 1 + plain['hour'] / 24)) < 1e-9
          and plain['player'] == PLAYER, plain)
    E.change(store, plain['id'], text='deal: Lydia owes me 30 gold for boots')
    check('an edit that drops proof: takes the proof back, keeps the debt', 'Lydia owes Kai 30 gold for boots' in memory.open_promises(mem(store, lydia))
          and not any('boots' in l for l in sheet.knows_lines(mem(store, ysolda))), memory.open_promises(mem(store, lydia)))
    E.change(store, plain['id'], text='Lydia owes me 30 gold for boots')
    check('...and dropping every prefix takes back the rest', not any('boots' in t for t in memory.open_promises(mem(store, lydia)))
          and 'effects' not in E.find(store, plain['id']), memory.open_promises(mem(store, lydia)))

    # --- outdoors: the cover spans the hold --------------------------------------------------------------------------
    E.end_talk()
    wild = [dict(speaker('Lydia', '0A2C94', place=''), here_hold='Whiterun')]
    out = typed(store, 'unseen: We slip past the patrol', 17.0, chars=(lydia,), speakers=wild, first=True)
    cover = json.loads(cover_path.read_text(encoding='utf-8'))
    check('outdoors: no location, the hold location for the game', cover['string']['location'] == '' and cover['int']['hold_form'] == 0x016772, cover)
    meadery = W.log_event(store, 'crime', 'Kai stole mead.', 'Someone stole mead.', 17.0 + 5 * MIN,
                          {'location': 'Honningbrew Meadery', 'town': '', 'hold': 'Whiterun'}, event_id='mead')
    falk = W.log_event(store, 'crime', 'Kai stole a pelt.', 'Someone stole a pelt.', 17.0 + 5 * MIN, place('Falkreath') | {'hold': 'Falkreath'},
                       event_id='pelt')
    check('...anywhere in that hold is covered, another hold is not', meadery.get('covered') == out['id'] and not falk.get('covered'), (meadery, falk))
    E.change(store, out['id'], remove=True)
    nowhere = typed(store, 'unseen: We vanish', 17.1, chars=(lydia,), speakers=[speaker('Lydia', '0A2C94', place='') | {'here_hold': ''}])
    check('no place at all: no cover', not cover_path.exists() and 'unseen' not in nowhere['effect_state'], nowhere.get('effect_state'))
    check('...the Hub never matches an empty place', not effects._same_place({'location': '', 'town': '', 'hold': ''}, place('')))

    # --- which proofs are only "shown" -------------------------------------------------------------------------------
    names = ['Lydia', 'Ysolda']
    check('an ordinary proven fact stays proven', not effects.game_owned('Nazeem killed the courier', PLAYER, names)
          and not effects.game_owned('Nazeem is a member of the Thieves Guild', PLAYER, names)
          and not effects.game_owned('The courier is dead', PLAYER, names))
    check('a game slot of the player or a listener is shown', effects.game_owned('Lydia is dead', PLAYER, names)
          and effects.game_owned('Kai is a member of the Companions', PLAYER, names)
          and effects.game_owned('I married Ysolda', PLAYER, names) and effects.game_owned('Lydia lives in Breezehome', PLAYER, names))
    E.end_talk()
    killed = typed(store, 'proof: Nazeem killed the courier', 18.0, first=True)
    check('...and through a typed event: Knows', any(l.startswith('- Knows:') and 'courier' in l for l in sheet.knows_lines(mem(store, lydia)))
          and killed['effects'] == {'proof': True}, killed.get('effects'))

    # --- a failure halfway keeps what was placed ---------------------------------------------------------------------
    real_log = effects.worldlog.log_event
    effects.worldlog.log_event = lambda *a, **k: (_ for _ in ()).throw(RuntimeError('disk full'))
    try:
        half = typed(store, 'proof: The jarl is a fraud', 18.1)
    finally:
        effects.worldlog.log_event = real_log
    check('apply failing halfway keeps the partial state', len(half['effect_state'].get('proof', {}).get('memories', [])) == 2, half.get('effect_state'))
    E.change(store, half['id'], remove=True)
    check('...so taking it back still hides what was placed', not any('fraud' in l for l in sheet.knows_lines(mem(store, lydia))))

    # --- game-owned facts --------------------------------------------------------------------------------------------
    E.end_talk()
    married = typed(store, 'proof: Kai and Ysolda are married', 15.0, first=True)
    texts = shown_texts(store, lydia)
    check('proof of a marriage is kept as shown', any('showed you proof of this: Kai and Ysolda are married' in t for t in texts)
          and married['effect_state']['proof']['shown_only'], texts)
    lines = sheet.knows_lines(mem(store, ysolda))
    check('...a Was shown line, not Knows', any(l.startswith('- Was shown:') and 'married' in l for l in lines)
          and not any(l.startswith('- Knows:') and 'married' in l for l in lines), lines)
    ties = sheet.player_lines(mem(store, ysolda), {'name': 'Ysolda'}, {}, PLAYER)
    check('...and the sheet partner stays the game\'s (none)', not any(l.startswith('- Partner') for l in ties), ties)
    ties = sheet.player_lines(mem(store, ysolda), {'name': 'Ysolda', 'maras_status': 'dating'}, {}, PLAYER)
    check('...or the game\'s own value', '- Partner: dating Kai' in ties, ties)
    check('...the model reads it as shown', effects.SHOWN_NOTE in married['shown'])

    # --- child safety ------------------------------------------------------------------------------------------------
    E.end_talk()
    kids = [speaker('Lydia', '0A2C94'), speaker('Braith', '013BB7', minor=1)]
    bad = typed(store, 'proof: Kai kissed Braith', 16.0, chars=(lydia, braith), speakers=kids, first=True)
    check('a child named in an intimate proof: nothing stored', bad['effect_state'] == {'refused': 'child'}
          and not any('Braith' in t for t in shown_texts(store, lydia)) and not shown_texts(store, braith), bad.get('effect_state'))
    bad_deal = typed(store, 'deal: Braith owes me 5 gold for a kiss', 16.1, chars=(lydia, braith), speakers=kids)
    check('...nor a deal', bad_deal['effect_state'] == {'refused': 'child'} and not mem(store, braith)['facts'])
    fine = typed(store, 'deal: Braith owes me 5 gold for a sweetroll', 16.2, chars=(lydia, braith), speakers=kids)
    check('an ordinary deal with a child is kept', 'Braith owes Kai 5 gold for a sweetroll' in memory.open_promises(mem(store, braith)), fine.get('effect_state'))
    typed(store, 'proof: Kai slept with Ysolda', 16.3, chars=(lydia, braith), speakers=kids)
    check('an adult proof not naming the child: the adult keeps it, the child does not',
          any('slept with Ysolda' in t for t in shown_texts(store, lydia)) and not any('slept' in t for t in shown_texts(store, braith)))

print(f"\n{len(FAILS)} failure(s)" if FAILS else '\nall passed')
sys.exit(1 if FAILS else 0)
