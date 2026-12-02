"""Offline tests for World's cleared dungeons and town attacks as news (worldlog.from_cleared, town_attack).
Run with a Python 3.11: test_world_news.py <repo server dir>"""
import json
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import lw_state, memory, worldlog as W

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


tmp = Path(tempfile.mkdtemp())
lw_state.DATA_DIR = str(tmp / 'channel')
(tmp / 'channel').mkdir()
know = tmp / 'knowledge'
know.mkdir()
W.KNOWLEDGE_DIRS[:] = [str(know)]
(know / 'places.json').write_text(json.dumps({
    'Riverwood': {'hold': 'Whiterun Hold', 'kind': 'town'}, 'Whiterun': {'hold': 'Whiterun Hold', 'kind': 'city'},
    'Sleeping Giant Inn': {'hold': 'Whiterun Hold', 'kind': 'inn', 'town': 'Riverwood'},
    'Embershard Mine': {'hold': 'Whiterun Hold', 'kind': 'mine'}}), encoding='utf-8')
PLAYER = 'Kai'
store = memory.MemoryStore(str(tmp / 'conv'), 'save1')

# test_cleared_rows
data = {'player': PLAYER, 'crimes': [], 'deaths': [], 'cleared': [
    {'id': 'cleared-1-100', 'day': 40.2, 'place': 'Embershard Mine', 'hold': 'Whiterun', 'named': 0, 'player': 'Kai'},
    {'id': 'cleared-2-200', 'day': 41.0, 'place': 'Bleak Falls Barrow', 'hold': 'Falkreath', 'named': 1, 'player': 'kai'},
    {'id': 'cleared-3-300', 'day': 41.0, 'place': 'Other Cave', 'hold': 'Rift', 'named': 1, 'player': 'Someone Else'},
    {'id': 'cleared-4-400', 'day': 41.0, 'place': '', 'named': 1, 'player': 'Kai'}]}
new = W.from_crimes(store, PLAYER, data, fights=[])
mine = W.find(store, 'cleared-1-100')
check('two cleared rows of this character logged', new == 2, new)
check('unknown there: the news does not name the player', mine and mine['public_text'] == 'Embershard Mine has been cleared out.'
      and mine['true_text'] == 'Kai cleared out Embershard Mine.', mine)
famous = W.find(store, 'cleared-2-200')
check('known there: the news names the player', famous and famous['public_text'] == 'Kai cleared out Bleak Falls Barrow.', famous)
check("another character's row is skipped", W.find(store, 'cleared-3-300') is None)
check('read once', W.from_crimes(store, PLAYER, data, fights=[]) == 0)
check('older crimes.json without the list is fine', W.from_crimes(store, PLAYER, {'crimes': [], 'deaths': []}, fights=[]) == 0)


# test_town_attack
def fighter(name, ref, role, side, **kw):
    f = {'name': name, 'ref_id': ref, 'base_id': ref[-6:], 'role': role, 'side': side, 'unique': 0, 'dragon': 0,
         'hostile': int(side == 1), 'lowest': 1.0, 'dead': 0, 'down': 0, 'killer': '', 'rescued_by': [], 'kills': [], 'dealt': 10}
    f.update(kw)
    return f


def fight(fid, place, end, enemies):
    return {'id': fid, 'active': 0, 'end': end, 'seconds': 60, 'place': place,
            'fighters': [fighter(PLAYER, '00000014', 'player', 0), fighter('Faendal', '0001A69E', 'ally', 0)] + enemies}


bandits = [fighter(f'Bandit {i}', f'FF00090{i}', 'enemy', 1) for i in range(3)]
first = fight('a1', 'Sleeping Giant Inn', 45.0, bandits)
attack = W.town_attack(store, first, first['fighters'])
check('three hostiles in a town: town news', attack and attack['public_text'] == 'Riverwood was attacked by 3 hostile fighters.'
      and attack['place']['town'] == 'Riverwood' and attack['size'] == 'big', attack)
dragon = W.town_attack(store, fight('a2', 'Riverwood', 46.5, [fighter('Dragon', 'FF000990', 'enemy', 1, dragon=1)]),
                       fight('a2', 'Riverwood', 46.5, [fighter('Dragon', 'FF000990', 'enemy', 1, dragon=1)])['fighters'])
check('a repeat within 3 days merges into the first', dragon and dragon['id'] == attack['id'], dragon)
two = [fighter('Wolf', 'FF000801', 'enemy', 1), fighter('Wolf', 'FF000802', 'enemy', 1)]
check('two wolves in town: no news', W.town_attack(store, fight('a3', 'Whiterun', 47.0, two), fight('a3', 'Whiterun', 47.0, two)['fighters']) is None)
check('outside a town: no news', W.town_attack(store, fight('a4', 'Embershard Mine', 47.0, bandits), fight('a4', 'Embershard Mine', 47.0, bandits)['fighters']) is None)
later = W.town_attack(store, fight('a5', 'Riverwood', 60.0, bandits), fight('a5', 'Riverwood', 60.0, bandits)['fighters'])
check('weeks later: a new attack', later and later['id'] != attack['id'], later)
logged = W.from_battle(store, fight('a6', 'Whiterun', 70.0, bandits), PLAYER)
check('from_battle logs it for a closed fight', any(e.get('town_attack') for e in logged), logged)
going = dict(fight('a7', 'Whiterun', 80.0, bandits), active=1)
check('a fight still going on: not yet', not any(e.get('town_attack') for e in W.from_battle(store, going, PLAYER)))

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
