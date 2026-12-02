"""Offline tests for promises kept by the game's own trades (memory.settle_by_trade and its use in _save_talk): an
exact gold amount or a ware's whole name handed over in a talk marks the matching open promise kept.
Run with a Python 3.11: test_promise_trade.py <repo server dir>"""
import sys
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import memory

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


def promise(text, by='Kai', due=-1, status='open'):
    return {'kind': 'promise', 'text': text, 'by': by, 'day': 10, 'due_day': due, 'status': status, 'source': 'ai'}


def fresh(*facts):
    return dict(memory.empty(), facts=[dict(f) for f in facts])


PAID_200 = ['Here you go. (Kai handed Hulda 200 gold; it was handed over)']
ORE = ['(Kai handed Hulda 2 Iron Ore (only 2 were there); it was handed over)']
NPC_PAYS = ['(Hulda handed Kai 50 gold; it was handed over)']

# test_gold_amount_exact
mem = fresh(promise('Kai will pay back the 200 gold he owes', due=12))
kept = memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15)
check('exact amount keeps the promise', kept == ['Kai will pay back the 200 gold he owes'] and mem['facts'][0]['status'] == 'kept', mem['facts'])
check('settled day and source noted', mem['facts'][0]['settled_day'] == 15 and mem['facts'][0]['settled_by'] == 'trade')
check('memory line says how late', mem['recent'][-1]['text'] == 'Kai kept a promise: Kai will pay back the 200 gold he owes (3 days late)',
      mem['recent'][-1])
mem = fresh(promise('Kai will pay 1,200 septims for the horse', due=20))
check('amount with a comma, on time: no lateness', memory.settle_by_trade(mem, ['(Kai handed Hulda 1,200 gold; it was handed over)'], 'Hulda', 'Kai', 15)
      and mem['recent'][-1]['text'].endswith('for the horse'), mem['recent'])
mem = fresh(promise('Kai will pay back the 250 gold'))
check('other amount leaves it open', not memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15) and mem['facts'][0]['status'] == 'open')
mem = fresh(promise('Kai will pay 2000 gold'))
check('a number inside a bigger one does not match', not memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15))
mem = fresh(promise('Kai will bring 200 arrows'))
check('the same number of something else does not match', not memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15))

# test_goods_by_whole_name
mem = fresh(promise('Kai promised to bring iron ore for the forge'))
check('ware named in full keeps it', memory.settle_by_trade(mem, ORE, 'Hulda', 'Kai', 15) and mem['facts'][0]['status'] == 'kept')
mem = fresh(promise('Kai will bring some iron for the forge'))
check('part of a ware name does not', not memory.settle_by_trade(mem, ORE, 'Hulda', 'Kai', 15))
mem = fresh(promise('Kai will fetch Iron Ores from the mine'))
check('plural of the ware keeps it', memory.settle_by_trade(mem, ORE, 'Hulda', 'Kai', 15))

# test_direction_and_who
mem = fresh(promise('Hulda will pay Kai 50 gold for the wolf pelts', by='Hulda'))
check("the NPC's promise kept by what she handed over", memory.settle_by_trade(mem, NPC_PAYS, 'Hulda', 'Kai', 15)
      and mem['recent'][-1]['text'].startswith('Hulda kept a promise'), mem['recent'])
mem = fresh(promise('Hulda will pay Kai 200 gold', by='Hulda'))
check("player's payment never keeps the NPC's promise", not memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15))
mem = fresh(promise('Kai will pay 50 gold'))
check("NPC's payment never keeps the player's promise", not memory.settle_by_trade(mem, NPC_PAYS, 'Hulda', 'Kai', 15))
mem = fresh(promise('Saadia will pay 200 gold', by='Saadia'))
check("a third person's promise is left alone", not memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15))
mem = fresh(promise('Kai will pay 200 gold', by='the player'))
check('"the player" counts as the player', memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15))

# test_edges
mem = fresh(promise('Kai will pay back the 200 gold', status='lapsed'))
check('a lapsed promise stays lapsed', not memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15) and mem['facts'][0]['status'] == 'lapsed')
mem = fresh(promise('Kai will pay back the 200 gold'))
check('words alone settle nothing', not memory.settle_by_trade(mem, ['Kai: Here are your 200 gold.'], 'Hulda', 'Kai', 15))
check('unknown day settles nothing', not memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', -1))
check('a trade with someone else settles nothing', not memory.settle_by_trade(mem, PAID_200, 'Saadia', 'Kai', 15))
mem = fresh(promise('Kai will pay back the 200 gold'))
memory.settle_by_trade(mem, PAID_200, 'Hulda', 'Kai', 15, {'talk': 't9', 'seq': 4})
check('talk stamp kept on fact and line', mem['facts'][0].get('settled_talk') == 't9' and mem['recent'][-1].get('talk') == 't9')

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
