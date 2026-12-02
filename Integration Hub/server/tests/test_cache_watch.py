"""Offline tests for the mid-talk cache rewrite warning (server/living_world/cache_watch.py).
Run with a Python 3.11: test_cache_watch.py <repo server dir>"""
import sys
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import cache_watch

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


T = 5000.0
def reply(at, read, write, npc='Lydia'):
    return {'time': at, 'npc': npc, 'cache_read': read, 'cache_write': write, 'uncached': 300, 'output': 80}


# test_is_rewrite
first = reply(T, 0, 12000)
check('full read is no rewrite', not cache_watch.is_rewrite(first, reply(T + 20, 12200, 400)))
check('read nothing mid-talk is a rewrite', cache_watch.is_rewrite(first, reply(T + 20, 0, 12400)))
check('read the system part only is a rewrite', cache_watch.is_rewrite(first, reply(T + 20, 3000, 9400)))
check('another talk is no rewrite', not cache_watch.is_rewrite(first, reply(T + 20, 0, 9000, npc='Serana')))
check('after the cache life is no rewrite', not cache_watch.is_rewrite(first, reply(T + cache_watch.CACHE_LIFE_SECONDS + 1, 0, 12400)))
check('nothing cached before is no rewrite', not cache_watch.is_rewrite(reply(T, 0, 500), reply(T + 10, 0, 600)))
check('odd values are no rewrite', not cache_watch.is_rewrite({'npc': 'L'}, {'npc': 'L', 'cache_read': 'x'}))

# test_warning_names_what_changed: requests noted before each reply, matched by time
parts = {'__order__': ['mantella', 'world'], 'mantella': 'Lydia is a housecarl.', 'world': 'Whiterun is calm.'}
cache_watch.note_request(parts, ['Follow', 'Attack'], T - 5)
cache_watch.note_request(dict(parts, world='Whiterun has a bounty on you.'), ['Follow', 'Attack', 'Trade'], T + 15)
log = [first, reply(T + 20, 0, 12400)]
text = cache_watch.warning(log)
check('warning given', 'wrote the prompt cache again' in text and 'read 0 of 12,000' in text, text)
check('changed part named', 'system parts changed: world' in text, text)
check('added action named', 'actions added Trade' in text, text)
check('layout key never named', '__order__' not in text, text)
check('same reply not warned twice', cache_watch.warning(log) == '')

cache_watch.note_request(dict(parts, world='Whiterun has a bounty on you.'), ['Follow', 'Attack', 'Trade'], T + 30)
same = cache_watch.warning(log + [reply(T + 35, 100, 12500)])
check('nothing noted changed says so', 'No action or system part changed' in same, same)
check('no warning on a good reply', cache_watch.warning(log + [reply(T + 35, 100, 12500), reply(T + 50, 12600, 200)]) == '')
check('short log gives nothing', cache_watch.warning([first]) == '' and cache_watch.warning([]) == '')

# test_changes_parts_added_and_gone
before = {'time': 1, 'tools': frozenset({'A'}), 'parts': {'x': '1', 'y': '2'}}
after = {'time': 2, 'tools': frozenset({'A'}), 'parts': {'x': '1', 'z': '3'}}
diff = cache_watch.changes(before, after)
check('part added and gone named', 'system parts added: z' in diff and 'system parts gone: y' in diff, diff)
check('missing snapshot gives nothing', cache_watch.changes(None, after) == '')

# test_check_never_raises
cache_watch.use(lambda: 1 / 0)
check('broken usage log ignored', cache_watch.check() == '')
cache_watch.use(None)
check('no usage log (older Direct AI Connect)', cache_watch.check() == '')

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
