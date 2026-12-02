"""Offline tests for small Hub parts other modules asked for: no "last talked" line for a current follower and a
"talked N times lately" line (memory.facts_text), OStim Expansion's times-together fact in the intimacy line
(intimacy.together_text, facts) and memories a module leaves in an NPC file (memory_inbox).
Run with a Python 3.11: test_module_requests.py <repo server dir>"""
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import intimacy, memory, memory_inbox

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


# test_companion_skips_last_talked
mem = dict(memory.empty(), recent=[{'day': 20, 'hour': 10, 'text': 'We talked about the weather.'}])
check('stranger: last talked shown', 'You last talked with Kai 10 days ago.' in memory.facts_text(mem, [], 30, 'Kai', 'Lydia'))
check('current follower: not shown', 'last talked' not in memory.facts_text(mem, [], 30, 'Kai', 'Lydia', companion=True))

# test_talks_lately: 5 or more talks in the last 7 days is said once, as a fact
often = dict(memory.empty(), recent=[{'day': d, 'hour': 10, 'text': f'Talk {d}.'} for d in (24, 25, 26, 27, 29)])
text = memory.facts_text(often, [], 30, 'Kai', 'Lydia')
check('five talks lately counted', 'You talked with Kai 5 times in the last 7 days.' in text, text)
fewer = dict(memory.empty(), recent=often['recent'][:4] + [{'day': 29, 'hour': 1, 'text': 'Heard of Kai.', 'source': 'rumour'}])
check('rumours do not count', 'times in the last' not in memory.facts_text(fewer, [], 30, 'Kai', 'Lydia'))
old = dict(memory.empty(), recent=[{'day': d, 'hour': 10, 'text': f'Talk {d}.'} for d in (10, 11, 12, 13, 14)])
check('old talks do not count', 'times in the last' not in memory.facts_text(old, [], 30, 'Kai', 'Lydia'))
check('no game day: nothing counted', 'times in the last' not in memory.facts_text(often, [], None, 'Kai', 'Lydia'))

# test_together_text: OStim Expansion's fact_affection_together
raw = '40|-1|2|Intimate with the player 6 times in all, the last time'
check('with how long ago', intimacy.together_text(raw, 43) == 'Intimate with the player 6 times in all, the last time 3 days ago',
      intimacy.together_text(raw, 43))
check('today and yesterday', intimacy.together_text(raw, 40).endswith('the last time today') and intimacy.together_text(raw, 41).endswith('yesterday'))
check('no today: text only', intimacy.together_text(raw, None) == 'Intimate with the player 6 times in all, the last time')
check('malformed or missing: nothing', intimacy.together_text('oops', 40) == '' and intimacy.together_text(None, 40) == ''
      and intimacy.together_text('1|2|3|  ', 4) == '')
npc = {'name': 'Ysolda', 'fact_affection_together': raw}
check('in what she has to go on', 'Intimate with the player 6 times in all, the last time 3 days ago' in intimacy.facts(npc, 'Kai', today=43))
check('absent for someone new', not any('Intimate' in f for f in intimacy.facts({'name': 'Ysolda'}, 'Kai', today=43)))

# test_memory_inbox: memory_add_ entries become one memory each, once
npc = {'name': 'Hulda', 'memory_add_surv_food1': '41|0.7|Kai gave me his last bread when I was starving.',
       'memory_add_surv_bad': 'no day|text', 'memory_add_surv_empty': '42|', 'fact_other': '1|2|3|x',
       'memory_add_surv_plain': '43|Kai shared a meal with me in the cold.'}
found = memory_inbox.entries(npc)
check('well-formed entries only, oldest first', [e[0] for e in found] == ['memory_add_surv_food1', 'memory_add_surv_plain'], found)
check('importance read when given', found[0][2] == 0.7 and found[1][2] is None)
with tempfile.TemporaryDirectory() as folder:
    store = memory.MemoryStore(folder, 'world')
    check('two memories added', memory_inbox.take(store, 'Hulda', '1A', npc) == 2)
    check('never added twice', memory_inbox.take(store, 'Hulda', '1A', npc) == 0)
    recent = store.load('Hulda', '1A')['recent']
    bread = next(e for e in recent if 'bread' in e['text'])
    check('dated like the memories', bread['day'] == 41 + memory.MANTELLA_DAY, bread)
    check('importance kept', abs(bread.get('importance', 0) - 0.7) < 1e-9, bread)
    npc['memory_add_surv_food1'] = '50|0.7|Kai gave me bread again.'
    check('a new value under the same key is a new memory', memory_inbox.take(store, 'Hulda', '1A', npc) == 1)
    check('broken npc entry never raises', memory_inbox.take(store, 'Hulda', '1A', None) == 0)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
