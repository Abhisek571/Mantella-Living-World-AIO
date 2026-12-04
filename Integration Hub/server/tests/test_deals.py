"""Offline tests for typed debts and contracts handed to the game (server/living_world/deals.py): the wordings, the
request file the World module reads, its results, taking back, children, other characters and stale rows.
Run with a Python 3.11: test_deals.py <repo server dir>"""
import json, sys, tempfile, time
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import command, deals as D, effects, embed, events as E, lw_state, memory, worldlog as W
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
lydia, ysolda, braith = Char('Lydia', '0A2C94'), Char('Ysolda', '013BAB'), Char('Braith', '013BB7')


def speaker(name, ref, minor=0):
    return {'name': name, 'ref_id': ref, 'location': 'Whiterun', 'town': 'Whiterun', 'here_hold': 'Whiterun', 'minor': minor}


BOTH = (lydia, ysolda)
SPEAKERS = {'Lydia': speaker('Lydia', '0A2C94'), 'Ysolda': speaker('Ysolda', '013BAB'), 'Braith': speaker('Braith', '013BB7', 1)}


def typed(store, text, game_time, chars=BOTH):
    E.process([text + '\n'], {'player': PLAYER, 'characters': list(chars), 'game_days': game_time + memory.MANTELLA_DAY,
                              'is_first': False, 'speakers': [SPEAKERS[c.name] for c in chars]}, store)
    return E.load(store)[-1]


def told(text, you='', names=('Lydia', 'Ysolda')):
    found = D.parse(text, PLAYER, you, names)
    return found and (found['kind'], found['who'], found['whom'], found['amount'], found['days'], found['why'], found['pay_first'])


# --- the wordings: text, who "you" is, what is read -------------------------------------------------------------------
ROWS = [
    ('Lydia owes me 1,000 gold', '', ('owe', 'Lydia', 'Kai', 1000, 7, '', False)),
    ('Lydia owes Ysolda 50 gold for the horse in 12 days.', '', ('owe', 'Lydia', 'Ysolda', 50, 12, 'the horse', False)),
    ('I owe you 20 septims within a week', 'Ysolda', ('owe', 'Kai', 'Ysolda', 20, 7, '', False)),
    ('you owe me 5 gold for bread', 'Lydia', ('owe', 'Lydia', 'Kai', 5, 7, 'bread', False)),
    ('you owe me 5 gold for bread', '', None),
    ('Lydia owes me a favour', '', None),
    ('Lydia owes me a good 500 gold', '', None),
    ('Lydia owes Lydia 5 gold', '', None),
    ('Lydia owes me 0 gold', '', None),
    ('Lydia follows me for 7 days for 1,000 gold', '', ('follow', 'Lydia', 'Kai', 1000, 7, 'follow Kai for 7 days', False)),
    ('You will guard me for two weeks for 500 gold, paid now', 'Lydia', ('follow', 'Lydia', 'Kai', 500, 14, 'guard Kai for 14 days', True)),
    ('Lydia travels with me for 3 days for 90 gold paid at the end.', '', ('follow', 'Lydia', 'Kai', 90, 3, 'travel with Kai for 3 days', False)),
    ('Lydia works for me for 3 days for 90 gold', '', ('follow', 'Lydia', 'Kai', 90, 3, 'work for Kai for 3 days', False)),
    ('Lydia accompanies me for 3 days for 90 gold', '', ('follow', 'Lydia', 'Kai', 90, 3, 'accompany Kai for 3 days', False)),
    ('if you follow me for 7 days, I\u2019ll give you 1,000 gold', 'Lydia', ('follow', 'Lydia', 'Kai', 1000, 7, 'follow me for 7 days', False)),
    ("I'll pay Lydia 300 gold if Lydia follows me for 3 days", '', ('follow', 'Lydia', 'Kai', 300, 3, 'follows me for 3 days', False)),
    ("If Lydia kills the bear in 4 days, I'll give her 500 gold.", '', ('task', 'Lydia', 'Kai', 500, 4, 'kills the bear', False)),
    ('If Lydia kills the bear, Ysolda will give her 500 gold', '', ('task', 'Lydia', 'Ysolda', 500, 7, 'kills the bear', False)),
    ("If Lydia kills the bear, I'll give Ysolda 500 gold", '', None),
    ("If it rains, I'll give you 500 gold", 'Lydia', None),
    ('Lydia will clean the house for 40 gold in 2 days, paid in advance', '', ('task', 'Lydia', 'Kai', 40, 2, 'clean the house', True)),
    ('I will kill the bear for 500 gold', 'Lydia', ('task', 'Kai', 'Lydia', 500, 7, 'kill the bear', False)),
    ('I will kill the bear for 500 gold', '', None),
    ('I will kill the bear for 500 gold from Ysolda', '', ('task', 'Kai', 'Ysolda', 500, 7, 'kill the bear', False)),
    ('I will guard you for 3 days for 60 gold', 'Lydia', ('task', 'Kai', 'Lydia', 60, 3, 'guard Lydia for 3 days', False)),
    ('Lydia will never fight for 500 gold', '', None),
    ('Lydia will pay me back someday', '', None),
    ('Forget the robbery at the Bannered Mare', 'Lydia', None),
    ('Lydia owes the player 50 gold', '', ('owe', 'Lydia', 'Kai', 50, 7, '', False)),
    ('The player owes Lydia 50 gold', '', ('owe', 'Kai', 'Lydia', 50, 7, '', False)),
    ('From now on, you will follow me for 7 days for 100 gold', 'Lydia', ('follow', 'Lydia', 'Kai', 100, 7, 'follow Kai for 7 days', False)),
    ('Lydia, you will follow me for 7 days for 100 gold', 'Lydia', ('follow', 'Lydia', 'Kai', 100, 7, 'follow Kai for 7 days', False)),
    ('Lydia, from now on you will clean the house for 5 gold', 'Lydia', ('task', 'Lydia', 'Kai', 5, 7, 'clean the house', False)),
    ('You now owe me 500 gold', 'Lydia', ('owe', 'Lydia', 'Kai', 500, 7, '', False)),
    ('Lydia still owes me 50 gold', '', ('owe', 'Lydia', 'Kai', 50, 7, '', False)),
    ('Forget that I owe you 500 gold', 'Lydia', None),
    ('Pretend that Lydia owes me 500 gold', 'Lydia', None),
    ('Lydia no longer owes me 500 gold', 'Lydia', None),
    ('You no longer owe me 500 gold', 'Lydia', None),
    ('Lydia does not owe me 500 gold', 'Lydia', None),
    ('Lydia will not follow me for 7 days for 100 gold', 'Lydia', None),
    ('Lydia believes she owes me 500 gold', 'Lydia', None),
    *[(f'{lead} Lydia owes me 50 gold', '', ('owe', 'Lydia', 'Kai', 50, 7, '', False)) for lead in (
        'Remember that', 'Remember', 'remember,', 'Please remember that', 'Know that', 'Note that', 'So', 'So,', 'Now', 'Well, now',
        'Now remember that', 'Keep in mind that', "Don't forget that", 'Never forget:', 'From now on,', 'From now on, remember that',
        'Remember that from now on', 'From today', 'As of now,', 'You know that', 'You must remember that', 'Ysolda, remember that')],
    ('You, Lydia, owe me 50 gold', '', ('owe', 'Lydia', 'Kai', 50, 7, '', False)),
    ('you, lydia, now owe me 50 gold', 'Lydia', ('owe', 'lydia', 'Kai', 50, 7, '', False)),
    ('So you, Lydia, owe Ysolda 50 gold', '', ('owe', 'Lydia', 'Ysolda', 50, 7, '', False)),
    ('You, my friend, owe me 50 gold', 'Lydia', ('owe', 'Lydia', 'Kai', 50, 7, '', False)),
    ('You, my friend, owe me 50 gold', '', None),
    ('Lydia, you owe me 50 gold', '', ('owe', 'Lydia', 'Kai', 50, 7, '', False)),
    ('Lydia, remember that you owe me 50 gold', '', ('owe', 'Lydia', 'Kai', 50, 7, '', False)),
    ('Listen, now you owe me 50 gold', 'Lydia', ('owe', 'Lydia', 'Kai', 50, 7, '', False)),
    ('Remember that you owe me 50 gold', 'Lydia', ('owe', 'Lydia', 'Kai', 50, 7, '', False)),
    ('Remember that I owe you 50 gold', 'Lydia', ('owe', 'Kai', 'Lydia', 50, 7, '', False)),
    ('Remember that Lydia will clean the house for 40 gold', '', ('task', 'Lydia', 'Kai', 40, 7, 'clean the house', False)),
    ('Know that Lydia follows me for 7 days for 100 gold', '', ('follow', 'Lydia', 'Kai', 100, 7, 'follow Kai for 7 days', False)),
    ('Remember that if you follow me for 7 days, I will give you 100 gold', 'Lydia',
     ('follow', 'Lydia', 'Kai', 100, 7, 'follow me for 7 days', False)),
    ('Remember that Lydia no longer owes me 50 gold', '', None),
    ('Now forget that Lydia owes me 50 gold', '', None),
    ('Remember that Lydia thinks she owes me 50 gold', '', None),
    # names that begin like such a word stay whole
    *[(f'{name} owes me 50 gold', '', ('owe', name, 'Kai', 50, 7, '', False)) for name in (
        'Ysolda, now wife of Alvor', 'Alvor, also a smith', "So'rakh", 'Sorex Vinius', 'Nowell', 'Noteworthy Nils', 'Knowles', 'Wellan', 'Please-His-Kin', 'The Nowhere Man', 'Remembers-Nothing')],
    ('The old smith of Falkreath owes me 5 gold', '', ('owe', 'The old smith of Falkreath', 'Kai', 5, 7, '', False)),
]
for text, you, want in ROWS:
    got = told(text, you)
    check(f'"{text}" (you = {you or "nobody"})', got == want, got)
check('the debt in memory has no empty "for"', D.parse_deal('Lydia owes me 5 gold', PLAYER)['text'] == 'Lydia owes Kai 5 gold')
check('a known name is never cut, whatever it begins with', told('Now Then owes me 5 gold', '', ('Now Then',))
      == ('owe', 'Now Then', 'Kai', 5, 7, '', False))
check('the debt in memory names the debtor alone', D.parse_deal('Remember that Lydia owes me 5 gold', PLAYER)['text'] == 'Lydia owes Kai 5 gold')
check('sentences of a command', D.sentences('You love me. You owe me 5 gold; Lydia owes me 1,000 gold!')
      == ['You love me.', 'You owe me 5 gold;', 'Lydia owes me 1,000 gold!'])

with tempfile.TemporaryDirectory() as tmp:
    lw_state.DATA_DIR = str(Path(tmp) / 'data')
    Path(lw_state.DATA_DIR).mkdir()
    store = memory.MemoryStore(str(Path(tmp) / 'conversations'), 'P1')
    requests = lambda: {r['id']: r for r in D.load_requests()}
    stamp = lambda: lw_state._read(D.FILE).get('stamp')
    open_debts = lambda char: [t for t in memory.open_promises(store.load(char.name, char.ref_id)) if 'owes' in t]

    def answer(**results):
        rows = [{'id': k, 'result': v} for k, v in {**D.load_results(), **results}.items()]
        lw_state.write_json(D.RESULTS, {'results': rows})
        E.settle_deals(store)

    # --- which talk it was typed in: a save that never had that talk does not ask --------------------------------------
    real_stamp = D.timeline.stamp_now
    D.timeline.stamp_now = lambda store: {'talk': '5-9-1', 'seq': 5}
    try:
        check('a request names its talk; one edited or restored later names none',
              (D._talk_of(store, 12.25), D._talk_of(store, -1), D._talk_of(store, None)) == ('5-9-1', '', ''))
        noted = typed(store, 'deal: Lydia follows me for 3 days for 30 gold', 12.0)['effect_state']['deal']['request']
        check('...in the file', requests()[noted]['talk'] == '5-9-1', requests())
    finally:
        D.timeline.stamp_now = real_stamp
        lw_state.write_json(D.FILE, {'stamp': 's', 'requests': []})

    # --- a deal: event -------------------------------------------------------------------------------------------------
    row = typed(store, 'deal: Lydia owes me 1,000 gold for the horse', 12.25)
    rid = row['effect_state']['deal']['request']
    want = {'id': rid, 'kind': 'owe', 'who': 'Lydia', 'who_ref': '0A2C94', 'who_player': 0, 'whom': 'Kai', 'whom_ref': '',
            'whom_player': 1, 'amount': 1000, 'days': 7, 'why': 'the horse', 'pay_first': 0, 'target': '', 'player': 'Kai', 'day': 12.25, 'talk': ''}
    check('deal: a request in the file', {k: v for k, v in requests()[rid].items() if k != 'at'} == want, requests())
    check('...and the debt in memory until it is answered', open_debts(lydia) == ['Lydia owes Kai 1000 gold for the horse'])
    check('...under names no other script uses (the game mixes up upper and lower case)',
          all(k == 'at' or k.startswith('deal_') for r in lw_state._read(D.FILE)['requests'] for k in r))
    answer(**{rid: 'Story'})
    check('only a story: the memory stays', len(open_debts(lydia)) == 1 and E.find(store, row['id'])['effect_state']['deal']['answer'] == 'story')

    row = typed(store, 'proof: deal: Lydia owes Nazeem 40 gold', 12.3)
    rid = row['effect_state']['deal']['request']
    check('a creditor nobody knows keeps the name', (requests()[rid]['whom'], requests()[rid]['whom_ref'], requests()[rid]['whom_player']) == ('Nazeem', '', 0))
    check('an answered request left the file', len(requests()) == 1, requests())
    answer(**{rid: 'real'})
    mem_lydia = store.load('Lydia', '0A2C94')
    check('made real: the remembered debt is no longer open', open_debts(lydia) == ['Lydia owes Kai 1000 gold for the horse']
          and open_debts(ysolda) == [], (open_debts(lydia), open_debts(ysolda)))
    check('...and is kept, not told', any(f['status'] == memory.WITHDRAWN for f in mem_lydia['facts']))
    before = stamp()
    E.change(store, row['id'], remove=True)
    check('taking it back sends a cancel with its id', [(r['kind'], r['target'], r['player']) for r in requests().values()] == [('cancel', rid, 'Kai')]
          and stamp() != before, requests())
    check('...and no memory of it comes back', len(open_debts(lydia)) == 1)
    lw_state.write_json('conversation.json', {'int': {'day': 15}})
    E.restore(store, row['id'])
    again = E.find(store, row['id'])['effect_state']['deal']
    check('restored: asked again under a new id, with no day (the last talk may be days ago)', again['request'] == rid + '-r1' and requests()[rid + '-r1']['day'] == -1
          and 'answer' not in again, (again, requests()))
    E.change(store, row['id'], text='deal: Lydia owes Nazeem 45 gold')
    ids = {r['id']: r['kind'] for r in requests().values()}
    check('an edit: the old one is cancelled, the new one asked', ids.get('x-' + rid + '-r1') == 'cancel' and rid + '-r1' not in ids
          and [(r['amount'], r['day']) for r in requests().values() if r['kind'] == 'owe'] == [(45, -1)], requests())

    contract = typed(store, 'deal: if Lydia follows me for 7 days, I will give her 1,000 gold', 15.1)
    check('a contract is a request without a memory debt', requests()[contract['effect_state']['deal']['request']]['kind'] == 'follow'
          and len(open_debts(lydia)) == 2, open_debts(lydia))
    loose = typed(store, 'deal: Lydia will pay me back someday', 15.1)
    unknown = typed(store, 'deal: Heimskr the Loud owes me 5 gold', 15.1)
    check('loose words: no request', 'deal' not in loose['effect_state'])
    check('a debtor nobody met: the game looks for the name', (lambda r: (r['who'], r['who_ref'], r['whom']))(requests()[unknown['effect_state']['deal']['request']]) == ('Heimskr the Loud', '', 'Kai'))
    check('nobody in particular: no request', all('request' not in (typed(store, f'deal: {text}', 15.1)['effect_state'].get('deal') or {})
          for text in ('he owes me 5 gold', 'Lydia owes them 5 gold')))
    check('a number the game cannot hold: no request', 'request' not in typed(store, 'deal: Lydia owes me 9000000000 gold', 15.1)['effect_state']['deal'])

    # --- children ------------------------------------------------------------------------------------------------------
    count = len(requests())
    for text in ('deal: Braith owes me 5 gold for a sweetroll', 'deal: I owe Braith 5 gold', 'deal: Lydia owes Braith 5 gold',
                 'deal: Braith will clean the house for 5 gold'):
        typed(store, text, 15.2, chars=(lydia, braith))
    W.note_people(store, [W.person('Braith', '', '013BB7', minor=True)])
    typed(store, 'deal: Lydia owes Braith 5 gold', 15.2)
    check('a child never has a debt or contract', len(requests()) == count, requests())

    # --- absolute commands ---------------------------------------------------------------------------------------------
    people = [('Lydia', '0A2C94')]
    data = {'stringList': {'key': ['k1', 'k2'], 'text': ['You love cheese. You owe me 70 gold! Lydia will sweep the floor for 5 gold', 'You owe me 1 gold'],
                           'refs': ['000A2C94', '000A2C94'], 'names': ['Lydia', 'Lydia'], 'time': ['15.3', '15.3'], 'player': ['Kai', 'Mira']}}
    lw_state.write_json(command.GAME_FILE, data)
    ref = lambda v: int(str(v), 16) & 0xFFFFFF
    values = {'command_hours': 0, 'command_model_check': False, 'command_forget_limit': 3}
    added = command.poll(store, people, values, None, ref, 15, PLAYER, [SPEAKERS['Lydia']], background=False)
    mine = [r for r in requests().values() if added and r['id'].startswith(added[0]['id'])]
    check('each sentence of a command that is a deal', [(r['id'][-2:], r['kind'], r['amount'], r['who']) for r in mine]
          == [('-1', 'owe', 70, 'Lydia'), ('-2', 'task', 5, 'Lydia')], mine)
    check('...not another character\'s', not any(r.get('amount') == 1 for r in requests().values()))
    command.remove(store, added[0]['id'])
    check('removing a command keeps its debts', len([r for r in requests().values() if r['id'].startswith(added[0]['id'])]) == 2)

    # --- the file itself -----------------------------------------------------------------------------------------------
    rows = D.load_requests()
    lw_state.write_json(D.FILE, {'stamp': 's', 'requests': [D._in_file(dict(r, at=time.time() - D.KEEP_SECONDS - 5)) for r in rows]})
    D.cancel('abc', PLAYER, 15.4)
    check('requests no game picked up in a day go', list(requests()) == ['x-abc'], requests())
    D.cancel('abc', PLAYER, 15.4)
    check('the same id is never written twice', len(D.load_requests()) == 1)
    (Path(lw_state.DATA_DIR) / D.FILE).write_text('{broken', encoding='utf-8')
    check('a broken file is replaced', D.load_requests() == [] and D._write([{'id': 'q', 'kind': 'cancel'}]) and list(requests()) == ['q'])

print('\n' + (f'{len(FAILS)} FAILED: {FAILS}' if FAILS else 'all passed'))
sys.exit(1 if FAILS else 0)
