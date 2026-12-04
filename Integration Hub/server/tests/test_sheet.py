"""Offline tests for the character sheet fields in the Characters store (server/living_world/characters.py): the sheet
slots, locks, the one kept earlier value, where each value came from, the age group, and the shipped defaults.
Run with a Python 3.11: test_sheet.py <repo server dir>"""
import json
import os
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import characters as C, worldlog

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


# --- clean() ------------------------------------------------------------------------------------------------------
check('empty text slots are left out', 'war_side' not in C.clean({}) and 'met' not in C.clean({}), C.clean({}))
check('unknown lock names dropped', C.clean({'locks': ['religion', 'bogus']})['locks'] == ['religion'])
check('locks sorted, no repeats', C.clean({'locks': ['wrong', 'met', 'wrong']})['locks'] == ['met', 'wrong'])
check('met clipped to 150', len(C.clean({'met': 'x' * 400})['met']) == 150)
check('family kept as lines, clipped to 1000',
      C.clean({'family': ' Ralof, brother \n\n Gerdur, sister '})['family'] == 'Ralof, brother\nGerdur, sister'
      and len(C.clean({'family': 'y' * 3000})['family']) == 1000)
check('talk keeps only partner and standing',
      C.clean({'talk': {'partner': 'seeing Ysolda', 'standing': 'owes you', 'other': 'x'}})['talk']
      == {'partner': 'seeing Ysolda', 'standing': 'owes you'})
check('source keeps only you and talk',
      C.clean({'source': {'religion': 'talk', 'met': 'you', 'wrong': 'bogus', 'bogus': 'you'}})['source']
      == {'religion': 'talk', 'met': 'you'})
check('was keeps known slots only', C.clean({'was': {'religion': 'Talos', 'bogus': 'x'}})['was'] == {'religion': 'Talos'})
check('age group kept when allowed', C.clean({'locked': {'age_group': 'old'}})['locked'] == {'age_group': 'old'})
check('age group dropped when not allowed', C.clean({'locked': {'age_group': 'ancient'}})['locked'] == {})
check('age is a locked fact', ('age_group', 'Age') in C.LOCKED and C.AGE_GROUPS == ('young', 'adult', 'old'))
check('is_empty counts a sheet slot', not C.is_empty({'met': 'Riverwood'}) and not C.is_empty({'talk': {'partner': 'x'}}))
check('is_empty counts locks', not C.is_empty({'locks': ['met']}))
check('is_empty on nothing', C.is_empty({}))

old = {'name': 'Lydia', 'race': 'Nord', 'locked': {'race': 'Nord', 'sex': 'female'}, 'pinned': {'home': 'Breezehome'},
       'stances': {'Thalmor': 'hates'}, 'custom': 'Favourite food: honey cake', 'flags': {}, 'values': 'loyal',
       'religion': 'follows Talos'}
check('old-format entry round-trips unchanged', C.clean(old) == old, C.clean(old))
check('old-format entry is stable through two cleans', C.clean(C.clean(old)) == C.clean(old))

# --- set_slot() ---------------------------------------------------------------------------------------------------
e = C.clean({})
check('set_slot from talk', C.set_slot(e, 'religion', 'rejects Molag Bal', 'talk') is True)
check('source recorded', e['source']['religion'] == 'talk', e)
check('no earlier value yet', 'religion' not in e.get('was', {}), e)
check('change keeps one earlier value', C.set_slot(e, 'religion', 'follows Mara', 'talk')
      and e['was']['religion'] == 'rejects Molag Bal' and e['religion'] == 'follows Mara', e)
check('same value again is no change', C.set_slot(e, 'religion', 'follows Mara', 'talk') is False)
e['locks'] = ['religion']
check('locked slot refused', C.set_slot(e, 'religion', 'other', 'talk') is False and e['religion'] == 'follows Mara')
check('met set once from talk', C.set_slot(e, 'met', 'Riverwood', 'talk') is True)
check('met not replaced from talk', C.set_slot(e, 'met', 'Whiterun', 'talk') is False and e['met'] == 'Riverwood')
check('met corrected by you', C.set_slot(e, 'met', 'Whiterun', 'you') is True and e['source']['met'] == 'you'
      and e['was']['met'] == 'Riverwood')
check('talk slot stored under talk', C.set_slot(e, 'partner_talk', 'seeing Ysolda', 'talk')
      and e['talk'] == {'partner': 'seeing Ysolda'}, e)
check('unknown slot refused', C.set_slot(e, 'bogus', 'x', 'talk') is False)
check('unknown source refused', C.set_slot(e, 'wrong', 'stole a horse', 'rumour') is False)
check('set_slot result survives clean', C.clean(e)['met'] == 'Whiterun' and C.clean(e)['source']['partner_talk'] == 'talk')

# --- shipped defaults ---------------------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    check('defaults path is the mod data folder',
          C.DEFAULTS_PATH == os.path.join('data', 'living_world', 'sheet_defaults.json'))
    check('missing defaults file gives {}', C.load_defaults(str(tmp / 'none.json')) == {})
    broken = tmp / 'broken.json'
    broken.write_text('{not json', encoding='utf-8')
    check('broken defaults file gives {}', C.load_defaults(str(broken)) == {})
    shaped_wrong = tmp / 'list.json'
    shaped_wrong.write_text('[1, 2]', encoding='utf-8')
    check('defaults file of the wrong shape gives {}', C.load_defaults(str(shaped_wrong)) == {})

    defaults = tmp / 'sheet_defaults.json'
    defaults.write_text(json.dumps({'version': 1, 'npcs': {
        'lydia|nord': {'religion': 'follows Talos', 'war_side': 'x' * 400, 'met': 'Dragonsreach', 'home': 'Breezehome',
                       'values': 5, 'partner_talk': 'nobody'}}}), encoding='utf-8')
    loaded = C.load_defaults(str(defaults))
    check('defaults read, unknown slots dropped', set(loaded.get('lydia|nord', {})) ==
          {'religion', 'war_side', 'met', 'values', 'partner_talk'}, loaded)
    check('default text clipped to 150', len(loaded['lydia|nord']['war_side']) == 150)

    C.DEFAULTS_PATH = str(defaults)
    C.PATH = str(tmp / 'living_world_characters.json')
    C.save_entry('Lydia', 'Nord', {'met': 'Whiterun', 'source': {'met': 'you'}, 'custom': 'Favourite food: honey cake'})
    got = C.entry_for('Lydia', 'Nord')
    check('default used when no user value', got['religion'] == 'follows Talos' and got['source']['religion'] == 'default', got)
    check('default talk slot filled', got['talk'] == {'partner': 'nobody'}, got)
    check('user value wins over default', got['met'] == 'Whiterun' and got['source']['met'] == 'you', got)
    saved = json.loads(Path(C.PATH).read_text(encoding='utf-8'))['npcs']['lydia|nord']
    check('saved file not changed by defaults', 'religion' not in saved and 'default' not in saved.get('source', {}).values(), saved)
    check('entry_for gives a copy: the cache keeps no default', 'religion' not in C.load()['npcs']['lydia|nord'])
    check('saving the filled copy back does not store defaults',
          not C.save_entry('Lydia', 'Nord', got) and 'religion' not in C.load()['npcs']['lydia|nord'])
    check('no user entry, no defaults: None', C.entry_for('Ulfric', 'Nord') is None)
    base = C.entry_for('Lydia', 'Nord', path=str(tmp / 'no_user_file.json'))
    check('no user entry + defaults: entry of the defaults',
          base is not None and base['religion'] == 'follows Talos' and base['met'] == 'Dragonsreach'
          and base['talk'] == {'partner': 'nobody'} and base['name'] == 'Lydia', base)
    check('...each slot marked default', base and set(base['source'].values()) == {'default'}
          and set(base['source']) == {'religion', 'war_side', 'met', 'values', 'partner_talk'}, base)
    check('...and it is not a user entry', not C.is_user_entry(base) and C.is_user_entry(got) and not C.is_user_entry(None))
    C.PATH = str(tmp / 'chars_base.json')
    lydia = {'name': 'Lydia', 'race': 'Nord', 'sex': 'female', 'factions': ['Imperial Legion']}
    base_block = C.prompt_text([lydia], 'Inga')
    check('defaults alone: the Facts block carries the defaults', base_block.startswith('Facts about Lydia')
          and '- Religion: follows Talos' in base_block and '- Met: Dragonsreach' in base_block, base_block)
    check('defaults alone: remember_locked makes no user entry',
          C.remember_locked([lydia]) == 0 and not os.path.exists(C.PATH))

# --- game facts: standing and alive -------------------------------------------------------------------------------
check('rank words', C.RANK_WORDS == {4: 'lover', 3: 'ally', 2: 'confidant', 1: 'friend', 0: '', -1: 'rival', -2: 'foe',
                                      -3: 'enemy', -4: 'archnemesis'})
check('standing from rank 2', C.live_standing({'rank': 2}) == 'confidant')
check('standing from rank -4', C.live_standing({'rank': -4}) == 'archnemesis')
check('no rank: no standing', C.live_standing({}) == '')
check('rank 0: no standing', C.live_standing({'rank': 0}) == '')
check('rank out of range: no standing', C.live_standing({'rank': 9}) == '' and C.live_standing({'rank': 'x'}) == '')
check('live values: dead', C.live_values({'dead': 1}, 'P')['alive'] == 'dead')
check('live values: alive is empty', C.live_values({'dead': 0}, 'P')['alive'] == '' and C.live_values({}, 'P')['alive'] == '')
check('live values: standing', C.live_values({'rank': 1}, 'P')['standing'] == 'friend')
check('game owns standing and alive', C.GAME_OWNED == ('partner', 'home', 'follower', 'member_of', 'standing', 'alive'))
check('every game-owned fact has a page label', all(k in dict(C.LIVE) for k in C.GAME_OWNED))
check('fact lines show the standing', '- Standing: friend' in C.fact_lines({'rank': 1}, {}, 'P'),
      C.fact_lines({'rank': 1}, {}, 'P'))

# --- facts history: a death ends the links --------------------------------------------------------------------------
from living_world import facts_history as F, lw_state, memory, sheet_talk


def write_npc(channel: Path, base: str, ints: dict, name: str) -> None:
    (channel / 'npc').mkdir(parents=True, exist_ok=True)
    (channel / 'npc' / f'{base}.json').write_text(json.dumps({'int': ints, 'string': {'name': name}}), encoding='utf-8')


check('history labels standing and alive', F.LABELS.get('standing') == 'Standing' and F.LABELS.get('alive') == 'Alive')
check('history keeps standing and alive as game lines', 'standing' in F.GAME_FACTS and 'alive' in F.GAME_FACTS)
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    real_dir, real_memo = lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS
    lw_state.DATA_DIR = str(tmp / 'channel')
    lw_state.READ_MEMO_SECONDS = 0  # the npc file is rewritten at the same size within a second
    try:
        (tmp / 'channel').mkdir()
        store = memory.MemoryStore(str(tmp / 'conv'), 'World1')
        chars = str(tmp / 'chars.json')
        # Ysolda (0A2C94) is married to Mjoll (01A2B3) in ties.json; Mjoll's own file later says she died
        (tmp / 'channel' / 'ties.json').write_text(json.dumps({'npcs': {
            '0A2C94': {'name': 'Ysolda', 'ties': [{'kind': 'spouse', 'base': '01A2B3', 'name': 'Mjoll'}]}}}), encoding='utf-8')
        write_npc(tmp / 'channel', '01A2B3', {'dead': 0}, 'Mjoll')
        ysolda = {'name': 'Ysolda', 'ref_id': '0A2C95', 'base_id': '0A2C94', 'minor': 0}
        F.sync_talk(store, [ysolda], 'Inga', 10, commands=[], data_path=chars)
        spouse = [l for l in F.load(store)['links'] if l['kind'] == 'spouse']
        check('spouse link made from ties', len(spouse) == 1 and spouse[0]['status'] == 'current', spouse)
        write_npc(tmp / 'channel', '01A2B3', {'dead': 1}, 'Mjoll')
        F.sync_talk(store, [ysolda], 'Inga', 12, commands=[], data_path=chars)
        spouse = [l for l in F.load(store)['links'] if l['kind'] == 'spouse']
        check('partner died: link ended at the next talk', len(spouse) == 1 and spouse[0]['status'] == 'ended'
              and spouse[0]['why'] == 'died' and spouse[0]['ended'] == 12, spouse)

        # Alfhild's husband has no npc file of his own: the world log alone knows he was killed
        (tmp / 'channel' / 'ties.json').write_text(json.dumps({'npcs': {
            '013BB0': {'name': 'Alfhild', 'ties': [{'kind': 'spouse', 'base': '013BB2', 'name': 'Idolaf'}]}}}), encoding='utf-8')
        alfhild = {'name': 'Alfhild', 'ref_id': '01A68B', 'base_id': '013BB0', 'minor': 0}

        def husband(day):
            F.sync_talk(store, [alfhild], 'Inga', day, commands=[], data_path=chars)
            return [l for l in F.load(store)['links'] if l['kind'] == 'spouse' and l['b'].get('name') == 'Idolaf']

        link = husband(13)
        check('husband without a file: the link is made', len(link) == 1 and link[0]['status'] == 'current', link)
        killed = {'id': 'kill-1', 'kind': 'killing', 'day': 14.5, 'text': 'Inga killed Idolaf.', 'involved': [
            {'key': 'player', 'base': '', 'name': 'Inga'}, {'key': '013BB2', 'base': '013BB2', 'ref': '01A689', 'name': 'Idolaf'}]}
        worldlog.change_log(store, lambda log: log['events'].append(killed) or True)
        check('the world log names the dead, never the killer', worldlog.dead_bases(store, 14) == {worldlog.base_key('013BB2')},
              worldlog.dead_bases(store, 14))
        check('a death after the loaded day is not yet true', worldlog.dead_bases(store, 13) == set())
        link = husband(13)
        check('...and the link stays before that day', link[0]['status'] == 'current', link)
        link = husband(14)
        check('husband killed, known from the world log: link ended', len(link) == 1 and link[0]['status'] == 'ended'
              and link[0]['why'] == 'died', link)

        # Lydia married the player; then her own file says she died (synced from her Hub page)
        lydia = {'name': 'Lydia', 'ref_id': 'A2C9F', 'base_id': '0A2C8E', 'minor': 0, 'spouse': 1, 'rank': 4}
        F.sync_talk(store, [lydia], 'Inga', 20, commands=[], data_path=chars)
        married = [l for l in F.load(store)['links'] if l['kind'] == 'married']
        check('married link made', len(married) == 1 and married[0]['status'] == 'current', married)
        changed = F.sync_talk(store, [dict(lydia, dead=1)], 'Inga', 25, commands=[], data_path=chars)
        married = [l for l in F.load(store)['links'] if l['kind'] == 'married']
        check('NPC died: married link ended with why died', len(married) == 1 and married[0]['status'] == 'ended'
              and married[0]['why'] == 'died' and married[0]['ended'] == 25, married)
        key = F.npc_key('Lydia', 'A2C9F')
        check('...the change is reported', any(c['fact'] == 'partner' and c['new'] == '' for c in changed.get(key, [])), changed)
        F.sync_talk(store, [dict(lydia, dead=1)], 'Inga', 26, commands=[], data_path=chars)
        married = [l for l in F.load(store)['links'] if l['kind'] == 'married']
        check('...and not made again while she is dead', len(married) == 1 and married[0]['status'] == 'ended', married)
        alive = [l for l in F.load(store)['npcs'][key]['lines'] if l['fact'] == 'alive' and l['status'] == 'current']
        check('...the alive line says dead', len(alive) == 1 and alive[0]['value'] == 'dead', alive)
    finally:
        lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS = real_dir, real_memo

# --- ties to the player (sheet.player_lines) -------------------------------------------------------------------------
from living_world import sheet as S


def mem_entry(text, day, flags=(), **extra):
    return dict({'day': day, 'hour': 10, 'text': text, 'witnesses': [], 'type': 'relationship', 'flags': list(flags)}, **extra)


def debt(text, by, status='open', day=5):
    return {'kind': 'promise', 'text': text, 'by': by, 'day': day, 'due_day': -1, 'status': status, 'source': 'ai'}


lydia_npc = {'name': 'Lydia', 'spouse': 1, 'rank': 4}
check('no flags and empty entry: no lines', S.player_lines(memory.empty(), {'name': 'Lydia'}, {}, 'Inga') == [],
      S.player_lines(memory.empty(), {'name': 'Lydia'}, {}, 'Inga'))
check('no memory, no npc, no entry: no lines', S.player_lines(None, None, None, 'Inga') == [])
got = S.player_lines(memory.empty(), lydia_npc, {'talk': {'partner': 'seeing Ysolda', 'standing': 'wary'}}, 'Inga')
check('game partner wins over talk partner', got[:2] == ['- Partner: married to Inga', '- Standing: lover'], got)
got = S.player_lines(memory.empty(), {'name': 'Lydia'}, {'talk': {'partner': 'seeing Ysolda', 'standing': 'owes you'}}, 'Inga')
check('talk partner and standing when the game has none', got == ['- Partner: seeing Ysolda', '- Standing: owes you'], got)

mem = memory.empty()
mem['recent'] = [mem_entry('Spent the night with Inga.', d, ['intimacy']) for d in (3, 7, 9)]
got = S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga')
check('3 intimacy memories: (3 times)', got == ['- Intimacy: intimate with Inga (3 times)'], got)
mem['recent'][0]['hidden'] = {'day': 10, 'by': 'you', 'note': ''}
check('a hidden memory is not counted', S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga')
      == ['- Intimacy: intimate with Inga (2 times)'])
merged = memory.empty()
merged['recent'] = [mem_entry('Spent the night with Inga. (and 3 earlier times: day 1, day 2, day 4)', 6, ['intimacy'],
                              merged_days=[1, 2, 4, 6]), mem_entry('Again with Inga.', 8, ['intimacy'])]
check('merged memories counted by their days', S.player_lines(merged, {'name': 'Lydia'}, {}, 'Inga')
      == ['- Intimacy: intimate with Inga (5 times)'], S.player_lines(merged, {'name': 'Lydia'}, {}, 'Inga'))
thinned = memory.empty()
thinned['recent'] = [mem_entry('With Inga. (and 2 earlier times)', 6, ['intimacy'], intimacy_merged=2)]
check('thinned memories counted', S.player_lines(thinned, {'name': 'Lydia'}, {}, 'Inga')
      == ['- Intimacy: intimate with Inga (3 times)'])
one = memory.empty()
one['recent'] = [mem_entry('Night with Inga.', 1, ['intimacy'])]
check('one intimacy memory: (1 time)', S.player_lines(one, {'name': 'Lydia'}, {}, 'Inga')
      == ['- Intimacy: intimate with Inga (1 time)'])

mem = memory.empty()
mem['facts'] = [debt('Inga owes Lydia 100 gold for the sword', 'Inga', status='kept', day=1),
                debt('Inga owes Lydia 20 gold for mead', 'Inga', day=2),
                debt('Lydia owes Inga 50 gold for the room', 'Lydia', day=3),
                debt('Lydia will guard the door', 'Lydia', day=4),
                debt('Inga owes Belethor 10 gold for a ring', 'Inga', day=5),
                debt('Inga owes Lydia 5 gold for bread', 'Inga', day=6)]
got = S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga')
check('debts: newest 2 open ones naming both, settled and others left out',
      got == ['- Debt: Lydia owes Inga 50 gold for the room', '- Debt: Inga owes Lydia 5 gold for bread'], got)
mem['facts'][-1]['hidden_with'] = 'm1'
check('a debt hidden with its memory is left out', '- Debt: Inga owes Lydia 5 gold for bread' not in
      S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga'))

from living_world import battle


def fight_memory(low_ref, rescuer, how, day, player_name='Inga'):
    """A fight memory of Lydia's as battle.py writes it (same text and flags), where low_ref nearly died and rescuer
    saved them."""
    people = [{'ref_id': 'P', 'name': player_name, 'role': 'player', 'side': 0, 'lowest': 0.9},
              {'ref_id': 'L', 'name': 'Lydia', 'role': 'party', 'side': 0, 'lowest': 0.9},
              {'ref_id': 'B', 'name': 'Bandit', 'role': 'enemy', 'side': 1, 'dead': 1}]
    for f in people:
        if f['ref_id'] == low_ref:
            f.update(lowest=0.05, danger_by='B', rescued_by=[{'ref': rescuer, 'how': how}])
    fight = {'id': day, 'place': 'Bleak Falls', 'seconds': 40, 'fighters': people}
    me = people[1]
    return {'day': day, 'hour': 10, 'text': battle.memory_line(fight, me), 'witnesses': ['Lydia'], 'battle': str(day),
            'type': 'experience', 'flags': battle.fight_flags(fight, me)}


saved_by_player = fight_memory('L', 'P', 'kill', 2)
saved_player = fight_memory('P', 'L', 'heal', 4)
check('fake fight memories carry the rescue flag', saved_by_player['flags'] == ['rescue'] and saved_player['flags'] == ['rescue'],
      (saved_by_player, saved_player))
mem = memory.empty()
mem['recent'] = [saved_by_player]
check('life debt: the player saved them (from the memory text)', S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga')
      == ['- Life debt: Inga saved their life'], S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga'))
mem['recent'].append(saved_player)
check('life debt: newest one, they saved the player', S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga')
      == ["- Life debt: saved Inga's life"], S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga'))
mem['recent'].append(mem_entry('Ralof told you: your brother Hrod was killed at Helgen.', 6, ['death_close']))
check('a death in the family is no life debt', S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga')
      == ["- Life debt: saved Inga's life"], S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga'))
only_death = memory.empty()
only_death['recent'] = [mem_entry('Your brother Hrod was killed at Helgen.', 6, ['death_close'])]
check('death_close alone gives no life debt line', S.player_lines(only_death, {'name': 'Lydia'}, {}, 'Inga') == [])
hooded = memory.empty()
hooded['recent'] = [fight_memory('L', 'P', 'kill', 2, player_name=battle.HOODED_NAME)]
check('hooded player who saved them still counts', S.player_lines(hooded, {'name': 'Lydia'}, {}, 'Inga')
      == ['- Life debt: Inga saved their life'], S.player_lines(hooded, {'name': 'Lydia'}, {}, 'Inga'))
unclear = memory.empty()
unclear['recent'] = [mem_entry('Fight at Riverwood: you and Inga against a bear. Nobody died.', 3, ['rescue'])]
check('rescue memory without who saved whom: generic rescue words', S.player_lines(unclear, {'name': 'Lydia'}, {}, 'Inga')
      == ["- Life debt: one of them saved the other's life in a fight"])
check('empty player name is safe', S.player_lines(mem, {'name': 'Lydia'}, {}, '')
      == ["- Life debt: one of them saved the other's life in a fight"], S.player_lines(mem, {'name': 'Lydia'}, {}, ''))

long_text = 'Inga owes Lydia 40 gold for ' + 'the long list of goods she bought on credit, ' * 4
clipped = memory.empty()
clipped['facts'] = [debt(long_text[:200], 'Inga')]
long_entry = {'talk': {'partner': 'p' * 10 + ' seeing Ysolda ' * 20, 'standing': 'wary ' * 60},
              'met': 'met at the gate ' * 20, 'wrong': 'stole from her ' * 20}
got = S.player_lines(clipped, {'name': 'Lydia'}, long_entry, 'Inga')
check('every value cut to 150', len(got) == 5 and all(len(line.split(': ', 1)[1]) <= 150 for line in got), got)

mem = memory.empty()
mem['recent'] = [mem_entry('Met Inga at the Sleeping Giant. ' + 'She asked about the dragon. ' * 10, 1, ['first_meeting']),
                 mem_entry('Inga cut me in a duel.', 3, ['harmed']), mem_entry('Inga burned my house.', 5, ['harmed'])]
got = S.player_lines(mem, {'name': 'Lydia'}, {}, 'Inga')
check('met from the first meeting memory, cut to 150', len(got) == 2 and got[0].startswith('- Met: Met Inga at the Sleeping Giant.')
      and len(got[0]) <= len('- Met: ') + 150, got)
check('wrong from the newest harmed memory', got[1] == '- Wrong: Inga burned my house.', got)
got = S.player_lines(mem, {'name': 'Lydia'}, {'met': 'woken from a tomb', 'wrong': 'left her in a cave'}, 'Inga')
check('met and wrong from the entry beat the memory',
      got == ['- Met: woken from a tomb', '- Wrong: left her in a cave'], got)

full = memory.empty()
full['recent'] = [mem_entry('Night with Inga.', 1, ['intimacy']), fight_memory('L', 'P', 'kill', 2),
                  mem_entry('Inga hit me.', 3, ['harmed'])]
full['facts'] = [debt('Inga owes Lydia 5 gold for bread', 'Inga'), debt('Lydia owes Inga 9 gold for ale', 'Lydia')]
got = S.player_lines(full, lydia_npc, {'met': 'Dragonsreach'}, 'Inga')
check('full sheet: all 8 lines in slot order, met never cut', got == ['- Partner: married to Inga', '- Standing: lover',
                                                 '- Intimacy: intimate with Inga (1 time)',
                                                 '- Debt: Inga owes Lydia 5 gold for bread',
                                                 '- Debt: Lydia owes Inga 9 gold for ale',
                                                 '- Life debt: Inga saved their life',
                                                 '- Met: Dragonsreach', '- Wrong: Inga hit me.'], got)
check('cap is 8 lines', S.MAX_LINES == 8)

# --- the summary's lasting changes (memory.parse_lasting, characters.apply_lasting) ---------------------------------
check('lasting slots', memory.LASTING_SLOTS == ('religion', 'war_side', 'values', 'supports', 'standing', 'partner', 'wrong', 'met',
                                               'likes', 'dislikes'))
got = memory.parse_lasting({'lasting': {'Serana': {'values': 'v', 'bogus': 'x'}, 'Lydia': {'values': 'y'}}}, ['Serana'])
check('parse_lasting keeps named NPCs and known slots', got == {'Serana': {'values': 'v'}}, got)
got = memory.parse_lasting({'lasting': {'Serana': {'values': 'z' * 2000}}}, ['Serana'])
check('parse_lasting cuts a value to 150', len(got['Serana']['values']) == 150, got)
got = memory.parse_lasting({'lasting': {'serana': {'supports': {'Dawnguard': 'Likes', 'Volkihar vampires': 'adores', '': 'hates'},
                                                   'wrong': '', 'met': 5}}}, ['Serana'])
check('parse_lasting: supports keeps known stances, name in any case, empty and non-text dropped',
      got == {'Serana': {'supports': {'Dawnguard': 'likes'}}}, got)
check('parse_lasting: an old reply without lasting', memory.parse_lasting({'memory': 'm', 'kept': []}, ['Serana']) == {})
check('parse_lasting: lasting of the wrong shape', memory.parse_lasting({'lasting': ['x']}, ['Serana']) == {}
      and memory.parse_lasting({'lasting': {'Serana': 'x'}}, ['Serana']) == {} and memory.parse_lasting('x', ['Serana']) == {})
check('parse_lasting: nothing changed gives nothing', memory.parse_lasting({'lasting': {'Serana': {}}}, ['Serana']) == {})

check('summary prompt asks for lasting', 'also when they only say it for the first time and nothing changed' in memory.SUMMARY_PROMPT
      and memory.LASTING_ASK in memory.SUMMARY_PROMPT)
formatted = memory.SUMMARY_PROMPT.format(names='Serana', game='Skyrim', player='Inga', language='English', promises='[]', bios='')
check('summary prompt formats with lasting', '"standing" (how they stand with Inga)' in formatted
      and '"kept": [], "lasting": {}' in formatted, formatted[-900:])
check('summary prompt names the supports shape', '{"<group>": "loves|likes|neutral|dislikes|hates"}' in formatted, formatted[-900:])
check('summary prompt puts each NPC name around their lasting keys', '{"<their name>": {...}}' in formatted, formatted[-1200:])
check('a new like joins the known ones, newest first, each once',
      C.joined_list('mead, a good fight', 'A good fight; quiet meals') == 'mead, a good fight, quiet meals')
check('likes: no known ones, and a list too long keeps whole entries',
      C.joined_list('mead', '') == 'mead' and C.joined_list('x' * 100, 'y' * 80 + ', ale') == 'x' * 100 + ', ale')
check('one taste longer than the limit is still kept', C.joined_list('z' * 200, '') == 'z' * 200)
check('summary prompt names every lasting key', all(f'"{slot}"' in memory.LASTING_ASK for slot in memory.LASTING_SLOTS))
check('lasting ask comes before the JSON answer', formatted.index('then "lasting" is {}') < formatted.index('Answer only with JSON'))

T1, T2, T3 = '2026-12-01T10:00:00+00:00', '2026-12-01T11:00:00+00:00', '2026-12-01T12:00:00+00:00'

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    real_dir, real_path, real_defaults = lw_state.DATA_DIR, C.PATH, C.DEFAULTS_PATH
    lw_state.DATA_DIR = str(tmp / 'channel')
    os.makedirs(lw_state.DATA_DIR)
    try:
        C.PATH = str(tmp / 'chars.json')
        C.DEFAULTS_PATH = str(tmp / 'no_defaults.json')
        save_a, save_b = memory.MemoryStore(str(tmp), 'A'), memory.MemoryStore(str(tmp), 'B')  # two saves
        rows_a = lambda: sheet_talk.load(save_a)['npcs']

        def lasting(name, race, updates, live, store=save_a, now=T2):
            return C.apply_lasting(name, race, updates, live, store, now=now)
        check('partner from a talk refused while the game has one',
              lasting('Lydia', 'Nord', {'partner': 'seeing Ysolda'}, {'partner': 'married to P'}) == []
              and not os.path.exists(sheet_talk.path(save_a)) and not os.path.exists(C.PATH))
        changed = lasting('Lydia', 'Nord', {'standing': 'owes Inga her life'}, {'standing': ''})
        row = rows_a().get('lydia|nord', {})
        check('standing from a talk when the game has none: kept in the save, not the shared sheet', changed == ['standing']
              and row.get('slots') == {'standing_talk': 'owes Inga her life'} and row.get('at') == {'standing_talk': T2}
              and not os.path.exists(C.PATH), row)
        check('...and the save sees it', C.entry_for_save('Lydia', 'Nord', save_a).get('talk') == {'standing': 'owes Inga her life'}
              and C.entry_for_save('Lydia', 'Nord', save_a)['source'] == {'standing_talk': 'talk'})
        check('...and another save does not', C.entry_for_save('Lydia', 'Nord', save_b) is None
              and C.entry_for('Lydia', 'Nord') is None)
        check('standing refused while the game has one',
              lasting('Lydia', 'Nord', {'standing': 'hates Inga'}, {'standing': 'friend'}) == [])
        C.save_entry('Lydia', 'Nord', {'values': 'loyal to her thane', 'locks': ['values']})
        check('a locked slot stays', lasting('Lydia', 'Nord', {'values': 'free of every oath'}, {}) == []
              and 'values' not in rows_a()['lydia|nord']['slots'])
        check('a talk never blanks a slot', lasting('Lydia', 'Nord', {'standing': '', 'wrong': '  '}, {}) == []
              and rows_a()['lydia|nord']['slots'] == {'standing_talk': 'owes Inga her life'})
        check('no store: nothing kept, nothing written',
              C.apply_lasting('Lydia', 'Nord', {'wrong': 'x'}, {}) == [] and C.apply_lasting('Lydia', 'Nord', {'wrong': 'x'}, {}, None) == []
              and 'wrong' not in rows_a()['lydia|nord']['slots'] and 'wrong' not in C.load()['npcs']['lydia|nord'])

        # a talk in save A changes religion; save B and the shared sheet keep the typed one
        C.save_entry('Serana', 'Nord Vampire', {'religion': 'raised to Molag Bal', 'source': {'religion': 'you'}})
        changed = lasting('Serana', 'Nord Vampire', {'religion': 'rejects Molag Bal, has accepted what she is'}, {})
        row = rows_a()['serana|nord vampire']
        seen_a = C.entry_for_save('Serana', 'Nord Vampire', save_a)
        check('Serana: religion from the talk kept in save A, the typed one as was', changed == ['religion']
              and row['slots'] == {'religion': 'rejects Molag Bal, has accepted what she is'}
              and row['was'] == {'religion': 'raised to Molag Bal'}, row)
        check('Serana: save A shows it (typed value without a time is older)',
              seen_a['religion'] == 'rejects Molag Bal, has accepted what she is' and seen_a['source']['religion'] == 'talk'
              and seen_a['was']['religion'] == 'raised to Molag Bal' and seen_a['save_talk'] == ['religion'], seen_a)
        check('Serana: save B and the shared sheet keep the typed religion',
              C.entry_for_save('Serana', 'Nord Vampire', save_b)['religion'] == 'raised to Molag Bal'
              and C.load()['npcs']['serana|nord vampire']['religion'] == 'raised to Molag Bal')
        check('Serana: save A in the prompt', '- Religion: rejects Molag Bal' in
              C.prompt_text([{'name': 'Serana', 'race': 'Nord Vampire'}], 'Inga', store=save_a))
        check('Serana: save B in the prompt', '- Religion: raised to Molag Bal' in
              C.prompt_text([{'name': 'Serana', 'race': 'Nord Vampire'}], 'Inga', store=save_b))
        # typed later than the talk row: the typed value wins; typed earlier: the talk row wins
        typed = C.clean(C.load()['npcs']['serana|nord vampire'])
        C.set_slot(typed, 'religion', 'follows Mara', 'you', at=T3)
        C.save_entry('Serana', 'Nord Vampire', typed)
        check('a typed value keeps when it was typed', C.load()['npcs']['serana|nord vampire'].get('at') == {'religion': T3})
        check('a typed value newer than the talk row wins',
              C.entry_for_save('Serana', 'Nord Vampire', save_a)['religion'] == 'follows Mara')
        typed['at'] = {'religion': T1}
        C.save_entry('Serana', 'Nord Vampire', typed)
        check('a typed value older than the talk row loses',
              C.entry_for_save('Serana', 'Nord Vampire', save_a)['religion'] == 'rejects Molag Bal, has accepted what she is')
        from living_world import npc_block as NB
        serana_speaker = {'name': 'Serana', 'race': 'Nord Vampire', 'ref_id': '02B74F'}
        check("the talk's Background (npc_block) reads this save's rows",
              '- Religion: rejects Molag Bal' in NB.npc_text(save_a, serana_speaker, [], 'Inga', bio_changes=False)
              and '- Religion: follows Mara' in NB.npc_text(save_b, serana_speaker, [], 'Inga', bio_changes=False))
        C.save_entry('Serana', 'Nord Vampire', dict(typed, locks=['religion']))
        check('a locked slot shows the shared value over a newer talk row',
              C.entry_for_save('Serana', 'Nord Vampire', save_a)['religion'] == 'follows Mara'
              and 'religion' not in C.entry_for_save('Serana', 'Nord Vampire', save_a)['save_talk'])
        rows = C.sheet_rows(C.entry_for_save('Serana', 'Nord Vampire', save_a), {'name': 'Serana'}, 'Inga', None)
        religion = next(r for r in rows if r['slot'] == 'religion')
        check('the locked row is the shared one', religion['value'] == 'follows Mara' and not religion['this_save']
              and religion['locked'], religion)
        C.save_entry('Serana', 'Nord Vampire', typed)
        rows = C.sheet_rows(C.entry_for_save('Serana', 'Nord Vampire', save_a), {'name': 'Serana'}, 'Inga', None)
        religion = next(r for r in rows if r['slot'] == 'religion')
        check("a talk row is marked as this save's", religion['this_save'] and religion['source'] == 'talk'
              and religion['was'] == 'raised to Molag Bal', religion)

        check('religion refused for a temple member',
              lasting('Serana', 'Nord Vampire', {'religion': 'follows Boethiah'}, {'member_of': 'Temple of Mara'}) == [])
        check('war side refused for a Stormcloak',
              lasting('Serana', 'Nord Vampire', {'war_side': 'Imperial'}, {'member_of': 'Stormcloaks, Companions'}) == [])
        check('war side kept for anyone else',
              lasting('Serana', 'Nord Vampire', {'war_side': 'sides with the Empire'}, {'member_of': 'Companions'})
              == ['war_side'])

        C.save_entry('Serana', 'Nord Vampire', dict(C.load()['npcs']['serana|nord vampire'], stances={'Dawnguard': 'hates'}))
        changed = lasting('Serana', 'Nord Vampire', {'supports': {'Dawnguard': 'likes', 'Volkihar vampires': 'hates',
                                                                  'Thalmor': 'adores'}}, {})
        seen_a = C.entry_for_save('Serana', 'Nord Vampire', save_a)
        check('supports: a pinned faction stays, a new one is merged into the save', changed == ['supports']
              and seen_a['stances'] == {'Dawnguard': 'hates', 'Volkihar vampires': 'hates'}
              and rows_a()['serana|nord vampire']['stances'] == {'Volkihar vampires': 'hates'}
              and C.load()['npcs']['serana|nord vampire']['stances'] == {'Dawnguard': 'hates'}, seen_a)
        check('supports: save B has only the pinned one',
              C.entry_for_save('Serana', 'Nord Vampire', save_b)['stances'] == {'Dawnguard': 'hates'})
        check('supports: the talk one can change at the next talk',
              lasting('Serana', 'Nord Vampire', {'supports': {'Volkihar vampires': 'dislikes'}}, {}) == ['supports']
              and C.entry_for_save('Serana', 'Nord Vampire', save_a)['stances']['Volkihar vampires'] == 'dislikes')
        check('supports: same stance again is no change',
              lasting('Serana', 'Nord Vampire', {'supports': {'Volkihar vampires': 'dislikes'}}, {}) == [])

        defaults = tmp / 'sheet_defaults.json'
        defaults.write_text(json.dumps({'version': 1, 'npcs': {'ulfric|nord': {'religion': 'follows Talos',
                                                                                 'met': 'Helgen'}}}), encoding='utf-8')
        C.DEFAULTS_PATH = str(defaults)
        changed = lasting('Ulfric', 'Nord', {'religion': 'doubts Talos'}, {})
        ulfric = rows_a().get('ulfric|nord', {})
        check('a shipped default is replaced by a talk; was holds no default', changed == ['religion']
              and ulfric.get('slots') == {'religion': 'doubts Talos'} and not ulfric.get('was'), ulfric)
        seen_a = C.entry_for_save('Ulfric', 'Nord', save_a)
        check('...and the other defaults still fill the save view', seen_a['religion'] == 'doubts Talos'
              and seen_a['met'] == 'Helgen' and seen_a['source']['met'] == 'default', seen_a)
        check('unknown slots only: no row made',
              lasting('Balgruuf', 'Nord', {'bogus': 'x'}, {}) == [] and 'balgruuf|nord' not in rows_a())

        # an unreadable sheet_talk.json: not written over, and the sheet falls back to the shared values
        import builtins
        real_open = builtins.open
        locked_file = os.path.normcase(os.path.abspath(sheet_talk.path(save_a)))

        def locked_open(file, *args, **kwargs):
            if isinstance(file, (str, Path)) and os.path.normcase(os.path.abspath(str(file))) == locked_file:
                raise PermissionError(13, 'locked by another process')
            return real_open(file, *args, **kwargs)
        before = Path(sheet_talk.path(save_a)).read_bytes()
        builtins.open = locked_open
        try:
            got = lasting('Serana', 'Nord Vampire', {'likes': 'old books'}, {})
            fallback = C.entry_for_save('Serana', 'Nord Vampire', save_a)
        finally:
            builtins.open = real_open
        sheet_talk.load(save_a)  # a read that works again clears the failed mark
        check('unreadable sheet_talk.json: nothing kept, the file not written over',
              got == [] and Path(sheet_talk.path(save_a)).read_bytes() == before, got)
        check('unreadable sheet_talk.json: the sheet shows the shared values',
              fallback['religion'] == typed['religion'] and not fallback.get('save_talk'), fallback)

        # memory.save_lasting: the call from _save_talk, with the NPC's game state from ctx and the talk's store
        class Npc:
            name, ref_id, race = 'Lydia', 'A2C9F', 'Nord'
        reply = json.dumps({'memory': 'm', 'lasting': {'Lydia': {'wrong': 'Inga left her behind in Bleak Falls'}}})
        got = memory.save_lasting('Lydia', Npc(), reply, {'player': 'Inga', 'npc_for': lambda npc: {'rank': 0}}, save_a)
        check('save_lasting writes the talk change into the save', got == ['wrong']
              and rows_a()['lydia|nord']['slots']['wrong'] == 'Inga left her behind in Bleak Falls'
              and 'wrong' not in C.load()['npcs']['lydia|nord'], got)
        check('save_lasting without a store does nothing',
              memory.save_lasting('Lydia', Npc(), reply.replace('Bleak Falls', 'Riften'), {'player': 'Inga'}) == [])
        reply = json.dumps({'memory': 'm', 'lasting': {'Lydia': {'standing': 'trusts Inga'}}})
        check('save_lasting reads the game standing from the npc state',
              memory.save_lasting('Lydia', Npc(), reply, {'player': 'Inga', 'npc_for': lambda npc: {'rank': 3}}, save_a) == [])
        check('save_lasting with an old reply does nothing',
              memory.save_lasting('Lydia', Npc(), json.dumps({'memory': 'm', 'kept': []}), {'player': 'Inga'}, save_a) == [])
        check('save_lasting skips a talk among NPCs',
              memory.save_lasting('Lydia', Npc(), json.dumps({'lasting': {'Lydia': {'met': 'x'}}}), {'is_radiant': True}, save_a) == [])
        check('save_lasting with no reply does nothing', memory.save_lasting('Lydia', Npc(), '', {}, save_a) == [])
        check('save_lasting skips a mid-talk reload summary',
              memory.save_lasting('Lydia', Npc(), json.dumps({'lasting': {'Lydia': {'likes': 'x'}}}), {'is_reload': True}, save_a) == [])
        reply = json.dumps({'lasting': {'Lydia': {'likes': 'honey cake ' * 30, 'dislikes': 'mead'}}})
        got = memory.save_lasting('Lydia', Npc(), reply, {'player': 'Inga'}, save_a)
        lydia = C.entry_for_save('Lydia', 'Nord', save_a)
        check('likes and dislikes stored as talk slots, cut to 150', sorted(got) == ['dislikes', 'likes']
              and len(lydia['likes']) == 150 and lydia['dislikes'] == 'mead' and lydia['source']['likes'] == 'talk', lydia)
        reply = json.dumps({'lasting': {'Lydia': {'met': 'Inga came to Breezehome'}}})
        memory.save_lasting('Lydia', Npc(), reply, {'player': 'Inga', 'mask_word': 'the hooded stranger'}, save_a)
        met = C.entry_for_save('Lydia', 'Nord', save_a).get('met', '')
        check('save_lasting keeps the name out when they never knew it', 'Inga' not in met and 'hooded stranger' in met, met)
        # set-once met: the save's own value holds; another save may still set its own
        check('met is set once per save', C.apply_lasting('Lydia', 'Nord', {'met': 'Inga came to Whiterun'}, {}, save_a) == []
              and C.entry_for_save('Lydia', 'Nord', save_a)['met'] == met)
        check('...another save sets its own met', C.apply_lasting('Lydia', 'Nord', {'met': 'Inga came to Whiterun'}, {}, save_b)
              == ['met'] and C.entry_for_save('Lydia', 'Nord', save_b)['met'] == 'Inga came to Whiterun')
        # hooded masking holds on the sheet lines built from the save view
        lines = C.fact_lines({'name': 'Lydia', 'race': 'Nord'}, C.entry_for_save('Lydia', 'Nord', save_b), 'Inga',
                             known_as='the hooded stranger')
        check('hooded: the save view sheet lines never name the player', not any('Inga' in l for l in lines)
              and any(l.startswith('- Met: ') and 'hooded stranger' in l for l in lines), lines)
    finally:
        lw_state.DATA_DIR, C.PATH, C.DEFAULTS_PATH = real_dir, real_path, real_defaults

# --- changes from talks follow the loaded save (sheet_talk.seen_by) ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    real_dir, real_memo, real_path, real_defaults = lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS, C.PATH, C.DEFAULTS_PATH
    lw_state.DATA_DIR = str(tmp / 'channel')
    lw_state.READ_MEMO_SECONDS = 0
    C.PATH, C.DEFAULTS_PATH = str(tmp / 'chars.json'), str(tmp / 'no_defaults.json')
    try:
        (tmp / 'channel').mkdir()
        save = memory.MemoryStore(str(tmp / 'conv'), 'Inga1')

        def loaded(seq, talk_id, parent, is_open=1, player='Inga'):
            """The game writes the talk counter of the save now loaded."""
            (tmp / 'channel' / 'conversation.json').write_text(json.dumps(
                {'string': {'player': player, 'talk_id': talk_id, 'talk_parent': parent},
                 'int': {'talk_seq': seq, 'talk_open': is_open, 'day': seq}}), encoding='utf-8')

        def settles(updates, hour, name='Lydia'):
            return C.apply_lasting(name, 'Nord', updates, {}, save, now=f'2026-12-01T{hour:02}:00:00+00:00')
        seen = lambda: C.entry_for_save('Lydia', 'Nord', save) or {}
        religion_prompt = lambda: [l for l in C.prompt_text([{'name': 'Lydia', 'race': 'Nord'}], 'Inga', store=save).splitlines()
                                   if l.startswith('- Religion')]

        settles({'religion': 'follows Kynareth'}, 1)  # no talk counter yet: an old row, kept without a talk
        old_rows = json.loads(Path(sheet_talk.path(save)).read_text(encoding='utf-8'))['npcs']['lydia|nord']
        check('line: without the talk counter nothing is stamped', not old_rows.get('slot_talks'), old_rows)
        loaded(1, 'a', '')
        settles({'religion': 'follows Talos', 'likes': 'mead', 'supports': {'Thalmor': 'dislikes'}}, 2)
        loaded(2, 'b', 'a')
        settles({'religion': 'follows Mara', 'standing': 'loves Inga', 'supports': {'Thalmor': 'hates'}}, 3)
        loaded(3, '', 'b', 0)  # between talks: the summary of the talk that just ended
        settles({'religion': 'follows Azura', 'likes': 'boots', 'partner': 'seeing Inga', 'met': 'Dragonsreach'}, 4)
        latest = seen()
        check('line: the newest save sees every change', (latest['religion'], latest['likes'], latest['met'], latest['stances'])
              == ('follows Azura', 'boots, mead', 'Dragonsreach', {'Thalmor': 'hates'}) and latest['was']['religion'] == 'follows Mara'
              and latest['talk'] == {'standing': 'loves Inga', 'partner': 'seeing Inga'}, latest)

        loaded(2, 'b2', 'a')  # the save after talk a, loaded again
        back = seen()
        check('line: an older save shows what it had', (back.get('religion'), back.get('likes'), back.get('stances'))
              == ('follows Talos', 'mead', {'Thalmor': 'dislikes'}) and back['was']['religion'] == 'follows Kynareth'
              and back['at']['religion'].startswith('2026-12-01T02'), back)
        check('line: ...and nothing that came only later', not back.get('met') and not back.get('talk')
              and back.get('save_talk') == ['likes', 'religion'], back)
        check('line: the prompt says the same', religion_prompt() == ['- Religion: follows Talos'], religion_prompt())
        rows = {r['slot']: r for r in C.sheet_rows(back, {'name': 'Lydia'}, 'Inga', None)}
        check('line: the page says the same', rows['religion']['value'] == 'follows Talos' and not rows['partner_talk']['value'])
        check('line: a set-once slot of a later save can be set here', settles({'met': 'Riverwood', 'religion': 'follows Arkay'}, 5)
              == ['met', 'religion'] and seen()['met'] == 'Riverwood' and seen()['was']['religion'] == 'follows Talos', seen())
        loaded(1, 'a2', '')
        check('line: before any of these talks only the old row is left', seen().get('religion') == 'follows Kynareth'
              and not seen().get('likes') and not seen().get('stances'), seen())
        loaded(4, 'c', 'b')
        again = seen()
        check('line: the newer save has its own back', (again['religion'], again['met'], again['likes'], again['stances'])
              == ('follows Azura', 'Dragonsreach', 'boots, mead', {'Thalmor': 'hates'}), again)

        # what the player typed carries no talk: it counts in every save, and a later talk's change goes over it only there
        typed = C.clean({'name': 'Lydia', 'race': 'Nord'})
        C.set_slot(typed, 'values', 'her oath', 'you', at='2026-12-01T06:00:00+00:00')
        C.save_entry('Lydia', 'Nord', typed)
        settles({'values': 'her freedom'}, 7)
        check('line: a talk after the typed value wins in its save', seen()['values'] == 'her freedom')
        loaded(2, 'b3', 'a')
        check('line: the typed value shows in the save before that talk', seen()['values'] == 'her oath'
              and seen()['source']['values'] == 'you', seen())

        # an NPC whose only changes are set aside has no sheet of their own
        loaded(5, 'd', 'c')
        settles({'likes': 'gems'}, 8, 'Ysolda')
        loaded(2, 'b4', 'a')
        check('line: only set-aside changes: no entry', C.entry_for_save('Ysolda', 'Nord', save) is None)
        check('line: a slot blanked on the page is gone in every save', C.clear_talk_slots('Lydia', 'Nord', save, ['religion'])
              and not seen().get('religion') and seen().get('likes') == 'mead', seen())
        loaded(6, 'e', 'd')
        check('line: ...the newer save too', not seen().get('religion') and seen().get('likes') == 'boots, mead', seen())

        loaded(1, 'x', '', player='Vega')  # another character is loaded while the page shows Inga's save
        check("line: another character's talk counter sets nothing aside", seen().get('likes') == 'boots, mead', seen())

        loaded(7, 'f', 'e')
        for n in range(2 * sheet_talk.MAX_OLDER):
            loaded(8 + n, f'g{n}', f'g{n - 1}' if n else 'f')
            settles({'wrong': f'lie {n}'}, 9)
        kept = sheet_talk.load(save)['npcs']['lydia|nord']['older_slots']['wrong']
        check('line: the older changes kept are limited', len(kept) == sheet_talk.MAX_OLDER
              and kept[-1]['value'] == f'lie {2 * sheet_talk.MAX_OLDER - 2}', len(kept))
        broken = {'slots': {'likes': 'x'}, 'slot_talks': {'likes': 'no'}, 'stance_talks': 4,
                  'older_slots': {'likes': ['no', {'value': 5}, {'value': 'y', 'talk': 'a'}], 'met': 'no'}}
        check('line: hand-broken parts are left out', sheet_talk.clean_record(broken)['older_slots'] == {'likes': [{'value': 'y'}]}
              and sheet_talk.clean_record(broken)['slot_talks'] == {}, sheet_talk.clean_record(broken))
    finally:
        lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS, C.PATH, C.DEFAULTS_PATH = real_dir, real_memo, real_path, real_defaults

# --- the sheet in the prompt (fact_lines) ---------------------------------------------------------------------------


def labels(lines):
    return [line[2:].split(':', 1)[0] for line in lines]


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    real_dir, real_memo, real_path, real_defaults = lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS, C.PATH, C.DEFAULTS_PATH
    lw_state.DATA_DIR = str(tmp / 'channel')
    lw_state.READ_MEMO_SECONDS = 0
    C.PATH = str(tmp / 'chars.json')
    C.DEFAULTS_PATH = str(tmp / 'no_defaults.json')
    try:
        write_npc(tmp / 'channel', '0A1B2C', {'dead': 1}, 'Harkon')
        write_npc(tmp / 'channel', '0A1B2D', {'dead': 0}, 'Valerica')
        serana_npc = {'name': 'Serana', 'race': 'Nord Vampire', 'sex': 'female', 'rank': 3, 'follower': 1,
                      'factions': ['Volkihar vampires'], 'minor': 0}
        serana_entry = C.clean({
            'locked': {'race': 'Nord vampire, pure-blood', 'sex': 'female', 'age_group': 'adult'},
            'religion': 'rejects Molag Bal', 'war_side': 'none', 'values': 'will not give up her powers',
            'stances': {'Dawnguard': 'likes'}, 'likes': 'old books, the night sky', 'dislikes': "her father's court",
            'met': 'Inga woke her in Dimhollow Crypt', 'family': 'Harkon, father\nValerica, mother\nnobody (dead)',
            'pinned': {'role': 'travelling companion'}, 'custom': 'Carries an Elder Scroll'})
        mem = memory.empty()
        mem['recent'] = [mem_entry('Spent the night with Inga.', 3, ['intimacy'])]
        full = C.fact_lines(serana_npc, serana_entry, 'Inga', memory=mem)
        check('full sheet: groups in order', labels(full) == [
            'Race', 'Sex', 'Age', 'Religion', 'Side in the war', 'Feelings toward groups', 'Cares about and will not do', 'Likes', 'Dislikes',
            'Standing', 'Intimacy', 'Met', 'Family', 'Role', 'Follower', 'Member of', 'Carries an Elder Scroll'], full)
        family = next((l for l in full if l.startswith('- Family:')), '')
        check('family: a dead relative found by name is marked, a living one is not',
              family == '- Family: Harkon, father (dead); Valerica, mother; nobody (dead)', family)
        check('typed race wins over the game race', '- Race: Nord vampire, pure-blood' in full, full)
        check('partner and standing once each', sum(l.startswith('- Standing:') for l in full) == 1
              and sum(l.startswith('- Partner:') for l in full) == 0, full)
        words = sum(len(l.split()) for l in full)
        check('a full sheet stays under 220 tokens', words * 1.3 < 220, words * 1.3)

        check('empty entry, rank 1: Standing friend only', C.fact_lines({'rank': 1}, {}, 'P') == ['- Standing: friend'],
              C.fact_lines({'rank': 1}, {}, 'P'))
        check('no memory: no memory lines', not any(l.startswith('- Intimacy:')
                                                    for l in C.fact_lines(serana_npc, serana_entry, 'Inga')))
        married = {'name': 'Lydia', 'spouse': 1, 'rank': 4}
        got = C.fact_lines(married, {'pinned': {'partner': 'married to Bob', 'standing': 'wary'}}, 'Inga')
        check('a pinned partner and standing give way to the game', '- Partner: married to Inga' in got
              and '- Standing: lover' in got and 'Bob' not in ' '.join(got) and 'wary' not in ' '.join(got), got)
        check('...and printed once', sum(l.startswith('- Partner:') for l in got) == 1
              and sum(l.startswith('- Standing:') for l in got) == 1, got)
        got = C.fact_lines({'name': 'Lydia'}, {'pinned': {'partner': 'married to Bob', 'standing': 'wary'}}, 'Inga')
        check('a pinned partner and standing show when the game has none',
              got == ['- Partner: married to Bob', '- Standing: wary'], got)
        got = C.fact_lines({'name': 'Lydia'}, {'pinned': {'partner': 'married to Bob'}, 'talk': {'partner': 'seeing Ysolda'}}, 'Inga')
        check('a pinned partner wins over a talk one', got == ['- Partner: married to Bob'], got)
        got = C.fact_lines(dict(serana_npc, dead=1), serana_entry, 'Inga')
        check('a dead NPC: Alive: dead in Identity', labels(got)[3:5] == ['Alive', 'Religion'] and '- Alive: dead' in got, got)
        check('alive: no Alive line', not any(l.startswith('- Alive:') for l in full))
        got = C.fact_lines({'name': 'Dorthe', 'minor': 1}, {'locked': {'age_group': 'young'}}, 'Inga')
        check('a child: Age child, whatever was typed', got == ['- Age: child'], got)
        got = C.fact_lines({'name': 'Ralof', 'factions': ['Stormcloaks']}, {'war_side': 'none'}, 'Inga')
        check('war side: a Stormcloak membership wins over typed', '- Side in the war: Stormcloaks' in got, got)
        got = C.fact_lines({'name': 'Guard', 'guard': 1, 'hold': 'Eastmarch'}, {'war_side': 'none'}, 'Inga')
        check('war side: a guard sides with their hold', '- Side in the war: Stormcloaks' in got, got)
        got = C.fact_lines({'name': 'Lydia', 'home': 'Breezehome', 'hold': 'Whiterun'}, {'pinned': {'home': 'Lakeview Manor'}}, 'Inga')
        check('life: a pinned home still wins', '- Home: Lakeview Manor' in got and 'Breezehome' not in ' '.join(got), got)
        got = C.fact_lines({'name': 'Lydia'}, {'likes': 'honey cake'}, 'Inga')
        check('preferences: likes alone', got == ['- Likes: honey cake'], got)

        class Store:
            def load(self, name, ref_id):
                return mem if name == 'Serana' else memory.empty()
        C.save_entry('Serana', 'Nord Vampire', serana_entry)
        text = C.prompt_text([serana_npc], 'Inga', store=Store())
        check('prompt_text passes the NPC memory', '- Intimacy: intimate with Inga (1 time)' in text, text)
        check('prompt_text without a store: no memory lines', '- Intimacy:' not in C.prompt_text([serana_npc], 'Inga'))
        check('no entry: still only a known partner', C.prompt_text([{'name': 'Ysolda', 'maras': 3, 'rank': 2}], 'Inga')
              .endswith(':\n- Partner: married to Inga'))
    finally:
        lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS, C.PATH, C.DEFAULTS_PATH = real_dir, real_memo, real_path, real_defaults

# --- the sheet reaches the model: the Background block (facts_history.background_lines through npc_block) -------------
from living_world import embed, npc_block

embed.use(None)
# the block facts_history.background_lines gave for this NPC before the sheet was wired in (no entry, no defaults)
OLD_MJOLL = ['- Race: Nord', '- Sex: female', '- Spouse: Aerin, whom Mjoll left to marry Inga', '- Partner: married to Inga',
             '- Home: Riften', '- Follower: yes, travels with Inga', '- Member of: Companions', '- Standing: ally',
             '- Family: Brynja (sibling)', '- Cares about and will not do: keeps her word',
             '- Feelings toward groups: likes Companions; dislikes Thalmor; hates Silver Hand', '- is under a calm spell']


def block_lines(text, name):
    head = f'Background facts about {name}:\n'
    return text.split(head, 1)[1].split('\n') if head in text else []


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    real_dir, real_memo, real_path, real_defaults = lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS, C.PATH, C.DEFAULTS_PATH
    lw_state.DATA_DIR = str(tmp / 'channel')
    lw_state.READ_MEMO_SECONDS = 0
    C.PATH = str(tmp / 'chars.json')
    C.DEFAULTS_PATH = str(tmp / 'no_defaults.json')
    try:
        (tmp / 'channel').mkdir()
        (tmp / 'channel' / 'conversation.json').write_text(json.dumps({'string': {'player': 'Inga'}, 'int': {'day': 40}}),
                                                         encoding='utf-8')
        (tmp / 'channel' / 'ties.json').write_text(json.dumps({'013BAC': {'name': 'Mjoll', 'ties': [
            {'kind': 'spouse', 'base': '013BAD', 'name': 'Aerin'}, {'kind': 'sibling', 'base': '013BAE', 'name': 'Brynja'}]}}),
            encoding='utf-8')
        write_npc(tmp / 'channel', '0A1B2C', {'dead': 1}, 'Harkon')
        store = memory.MemoryStore(str(tmp / 'conv'), 'P1')

        # an NPC with no entry and no defaults: the same lines as before, now in group order
        mjoll = {'name': 'Mjoll', 'ref_id': '0001A6A0', 'base_id': '013BAC', 'race': 'NORD', 'sex': 'female', 'minor': 0,
                 'home': 'Riften', 'hold': 'Rift', 'follower': 1, 'maras_on': 1, 'maras_status': '', 'rank': 3,
                 'factions': ['Companions'], 'dead': 0}
        F.sync_talk(store, [mjoll], 'Inga', 40)
        mjoll = dict(mjoll, maras_status='married')
        F.sync_talk(store, [mjoll], 'Inga', 41)
        F.add_line(store, 'Mjoll', '0001A6A0', 'enchanted', 'is under a calm spell', 'event:1', 41)
        new = F.background_lines(store, mjoll, 'Inga', C.entry_for('Mjoll', 'Nord'), values='keeps her word')
        check('no entry, no defaults: the same lines as before', sorted(new) == sorted(OLD_MJOLL), new)
        check('...in group order', labels(new) == ['Race', 'Sex', 'Feelings toward groups', 'Cares about and will not do',
                                                    'Partner', 'Standing', 'Family', 'Spouse', 'Home', 'Follower',
                                                    'Member of', 'is under a calm spell'], new)
        one_memory = memory.empty()
        one_memory['recent'] = [mem_entry('Spent the night with Inga.', 39, ['intimacy'])]
        new = F.background_lines(store, mjoll, 'Inga', C.entry_for('Mjoll', 'Nord'), values='keeps her word',
                                 memory_dict=one_memory)
        check('no entry: the old lines plus the flagged memory line',
              sorted(new) == sorted(OLD_MJOLL + ['- Intimacy: intimate with Inga (1 time)']), new)

        # a Serana-like NPC with an entry, a belief over the game home, a pinned partner the game overrules, a memory
        serana = {'name': 'Serana', 'ref_id': '0002B6A0', 'base_id': '02B6A0', 'race': 'Nord Vampire', 'sex': 'female',
                  'minor': 0, 'home': 'Castle Volkihar', 'follower': 1, 'maras_on': 1, 'maras_status': 'married', 'rank': 3,
                  'factions': ['Volkihar vampires']}
        C.save_entry('Serana', 'Nord Vampire', {
            'locked': {'race': 'Nord vampire, pure-blood', 'age_group': 'adult'}, 'religion': 'rejects Molag Bal',
            'values': 'will not give up her powers', 'likes': 'old books', 'dislikes': "her father's court",
            'met': 'Inga woke her in Dimhollow Crypt', 'family': 'Harkon, father\nValerica, mother',
            'pinned': {'home': 'Fort Dawnguard', 'partner': 'dating Bob'}, 'custom': 'Carries an Elder Scroll'})
        mname, mref = npc_block._people_ref(serana, None)
        mem = memory.empty()
        mem['recent'] = [mem_entry('Spent the night with Inga.', 3, ['intimacy'])]
        store.save(mname, mref, mem)
        F.sync_talk(store, [serana], 'Inga', 40)
        F.sync_talk(store, [serana], 'Inga', 41)
        block = npc_block.npc_text(store, serana, None, 'Inga', bio_changes=False)
        got = block_lines(block, 'Serana')
        check('Serana block: each group once, in order', labels(got) == [
            'Race', 'Sex', 'Age', 'Religion', 'Feelings toward groups', 'Cares about and will not do', 'Likes', 'Dislikes', 'Partner', 'Standing',
            'Intimacy', 'Met', 'Family', 'Home (as Serana sees it)', 'Follower', 'Member of', 'Carries an Elder Scroll'],
            block)
        check('...one Partner (the game wins over the pinned one) and one Home',
              sum(l.startswith('- Partner') for l in got) == 1 and '- Partner: married to Inga' in got and 'Bob' not in block
              and sum(l.startswith('- Home') for l in got) == 1 and 'Castle Volkihar' not in block, got)
        check('...the memory reached it, and a dead relative is marked', '- Intimacy: intimate with Inga (1 time)' in got
              and '- Family: Harkon, father (dead); Valerica, mother' in got, got)
        words = sum(len(l.split()) for l in got)
        check('...under 220 tokens', words * 1.3 < 220, words * 1.3)
        print('Serana block as sent:\n' + block + f'\n(words {words}, words*1.3 {words * 1.3:.0f}, chars/4 {(len(block) + 3) // 4})')

        # the hooded player: the remembered ties never give the real name
        lydia = {'name': 'Lydia', 'ref_id': '000A2C9F', 'base_id': '0A2C8E', 'race': 'Nord', 'sex': 'female', 'minor': 0}
        lname, lref = npc_block._people_ref(lydia, None)
        hooded_mem = memory.empty()
        hooded_mem['recent'] = [fight_memory('L', 'P', 'kill', 2, player_name=battle.HOODED_NAME),
                                mem_entry(f'Spent the night with {battle.HOODED_NAME}.', 3, ['intimacy'], unrecognised=True)]
        store.save(lname, lref, hooded_mem)
        F.sync_talk(store, [lydia], 'Inga', 41)
        block = npc_block.npc_text(store, lydia, None, 'Inga', bio_changes=False, knows=lambda s: False)
        check('hooded: life debt and intimacy say the hooded stranger, never the name', 'Inga' not in block
              and '- Life debt: the hooded stranger saved their life' in block
              and '- Intimacy: intimate with the hooded stranger (1 time)' in block, block)
        known = npc_block.npc_text(store, lydia, None, 'Inga', bio_changes=False, knows=lambda s: True)
        check('...and the name once they recognise the player', '- Intimacy: intimate with Inga (1 time)' in known, known)

        # never learned the name (nameless): a masked rescue and a debt say the stranger
        nameless_mem = memory.empty()
        rescue = fight_memory('L', 'P', 'kill', 2)
        nameless_mem['recent'] = [dict(rescue, text=memory.mask_player(rescue['text'], 'Inga', 'the stranger'), nameless=True)]
        nameless_mem['facts'] = [debt('Inga owes Lydia 20 gold for mead', 'Inga', day=2)]
        store.save(lname, lref, nameless_mem)
        block = npc_block.npc_text(store, lydia, None, 'Inga', world={'hold': 'Whiterun'}, bio_changes=False)
        check('nameless: no real name in the remembered ties', 'Inga' not in block
              and '- Debt: the stranger owes Lydia 20 gold for mead' in block and '- Life debt:' in block, block)
        block = npc_block.npc_text(store, lydia, None, 'Inga', bio_changes=False)
        check('...no world facts: errs toward knowing the name', '- Debt: Inga owes Lydia 20 gold for mead' in block, block)

        # worst case: Met, Wrong and two debts all from memory, at their caps, on a full sheet
        sentence = 'Inga came through the snow at dusk and asked about the old crypt beyond the river and the ruined watchtower, '
        worst_mem = memory.empty()
        worst_mem['recent'] = [mem_entry(sentence * 3, 1, ['first_meeting']), mem_entry(sentence * 3, 5, ['harmed'])]
        worst_mem['facts'] = [debt('Inga owes Serana ' + sentence * 3, 'Inga', day=6),
                              debt('Serana owes Inga ' + sentence * 3, 'Serana', day=7)]
        worst_entry = C.clean({'locked': {'race': 'Nord vampire, pure-blood', 'sex': 'female', 'age_group': 'adult'},
                               'religion': 'rejects Molag Bal', 'war_side': 'none',
                               'values': 'has accepted her vampirism and will not give up her powers',
                               'stances': {'Dawnguard': 'likes'}, 'likes': 'old books, the night sky',
                               'dislikes': "her father's court", 'family': 'Harkon, father\nValerica, mother',
                               'pinned': {'role': 'travelling companion'}, 'custom': 'Carries an Elder Scroll'})
        worst = C.fact_lines(dict(serana, maras_status=''), worst_entry, 'Inga', memory=worst_mem)
        value_of = {line[2:].split(':', 1)[0]: line.split(': ', 1)[1] for line in worst if ': ' in line}
        check('memory Met, Wrong and debts cut to 100', len(value_of.get('Met', '')) <= 100
              and len(value_of.get('Wrong', '')) <= 100 and sum(l.startswith('- Debt:') for l in worst) == 2
              and all(len(l.split(': ', 1)[1]) <= 100 for l in worst if l.startswith('- Debt:')), worst)
        check('typed Met keeps 150', len(C.fact_lines({}, {'met': 'x' * 400}, 'Inga')[0].split(': ', 1)[1]) == 150)
        words = sum(len(l.split()) for l in worst)
        check('worst case stays under 260 tokens', words * 1.3 < 260, words * 1.3)
        print('Worst-case sheet:\n' + '\n'.join(worst) + f'\n(words {words}, words*1.3 {words * 1.3:.0f})')
        worst_mem['recent'] += [mem_entry('Spent the night with Inga.', 8, ['intimacy']), fight_memory('L', 'P', 'kill', 9)]
        every = C.fact_lines(dict(serana, maras_status=''), worst_entry, 'Inga', memory=worst_mem)
        words = sum(len(l.split()) for l in every)
        print(f'Worst case with intimacy and life debt too: {len(every)} lines, words {words}, words*1.3 {words * 1.3:.0f}')
    finally:
        lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS, C.PATH, C.DEFAULTS_PATH = real_dir, real_memo, real_path, real_defaults

# --- a long player name is masked before a remembered line is cut ------------------------------------------------------
long_name = 'Inga Stormblade'
cut_mem = memory.empty()
cut_mem['recent'] = [mem_entry('word ' * 18 + f'{long_name} came by the camp at dusk.', 1, ['first_meeting'])]
check('setup: the cut falls inside the long name', memory.clip(cut_mem['recent'][0]['text'], 100).endswith('Inga...'),
      memory.clip(cut_mem['recent'][0]['text'], 100))
got = S.player_lines(cut_mem, {'name': 'Lydia'}, {}, long_name, known_as='the stranger')
check('a name cut at the boundary never escapes the mask', got and 'Inga' not in ' '.join(got)
      and got[0].startswith('- Met: '), got)
check('...and the line still fits its cap', got and len(got[0].split(': ', 1)[1]) <= S.MEMORY_CHARS, got)
got = S.player_lines(cut_mem, {'name': 'Lydia'}, {}, long_name)
check('...without a mask the name is kept as before', got and got[0].startswith('- Met: word') and 'Inga' in got[0], got)

# --- the sheet as page rows (characters.sheet_rows) -------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    real_dir, real_memo, real_path, real_defaults = lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS, C.PATH, C.DEFAULTS_PATH
    lw_state.DATA_DIR = str(tmp / 'channel')
    lw_state.READ_MEMO_SECONDS = 0
    C.PATH = str(tmp / 'chars.json')
    C.DEFAULTS_PATH = str(tmp / 'defaults.json')
    try:
        def row_of(rows, slot):
            return next((r for r in rows if r['slot'] == slot), None)

        lydia_game = {'name': 'Lydia', 'race': 'Nord', 'sex': 'female', 'spouse': 1, 'rank': 4, 'minor': 0}
        rows = C.sheet_rows({}, lydia_game, 'Inga', None)
        check('rows: every row has the agreed keys', rows and all(set(r) >= {'group', 'slot', 'label', 'value', 'source',
                                                                            'locked', 'editable', 'was'} for r in rows), rows)
        partner = row_of(rows, 'partner_talk')
        check('rows: the game partner is a game row, not editable', partner and partner['source'] == 'game'
              and partner['editable'] is False and partner['value'] == 'married to Inga', partner)
        talk_entry = C.clean({})
        C.set_slot(talk_entry, 'religion', 'rejects Molag Bal', 'talk')
        C.set_slot(talk_entry, 'religion', 'follows Mara', 'talk')
        religion = row_of(C.sheet_rows(talk_entry, {'name': 'Lydia'}, 'Inga', None), 'religion')
        check('rows: a talk-set religion says talk and what it was', religion and religion['source'] == 'talk'
              and religion['value'] == 'follows Mara' and religion['was'] == 'rejects Molag Bal'
              and religion['editable'] is True, religion)
        locked_rows = C.sheet_rows(C.clean({'met': 'Riverwood', 'locks': ['met']}), {'name': 'Lydia'}, 'Inga', None)
        check('rows: a locked row says locked', row_of(locked_rows, 'met')['locked'] is True
              and row_of(locked_rows, 'wrong')['locked'] is False, locked_rows)
        check('rows: a typed met is yours and editable', row_of(locked_rows, 'met')['source'] == 'you'
              and row_of(locked_rows, 'met')['editable'] is True, row_of(locked_rows, 'met'))

        temple = row_of(C.sheet_rows({'religion': 'Talos'}, {'name': 'Erandur', 'factions': ['Priests of Arkay']}, 'Inga',
                                     None), 'religion')
        check('rows: a temple faction makes religion a game row', temple['source'] == 'game' and temple['editable'] is False
              and temple['value'] == 'follows Arkay', temple)

        mem = memory.empty()
        mem['recent'] = [mem_entry('Spent the night with Inga.', 3, ['intimacy']), fight_memory('L', 'P', 'kill', 4),
                         mem_entry('Inga met Lydia at the gate.', 1, ['first_meeting'])]
        mem['facts'] = [debt('Inga owes Lydia 20 gold for mead', 'Inga', day=2)]
        full_entry = C.clean({'locked': {'race': 'Nord', 'sex': 'female', 'age_group': 'adult'}, 'values': 'loyal',
                              'likes': 'honey cake', 'dislikes': 'Thalmor', 'family': 'Ralof, brother',
                              'pinned': {'role': 'housecarl'}, 'custom': 'Carries a shield', 'war_side': 'none'})
        full_npc = {'name': 'Lydia', 'race': 'Nord', 'sex': 'female', 'rank': 1, 'minor': 0, 'follower': 1,
                    'home': 'Breezehome', 'hold': 'Whiterun'}
        rows = C.sheet_rows(full_entry, full_npc, 'Inga', mem)
        order = list(dict.fromkeys(r['group'] for r in rows))
        check('rows: groups in the fact_lines order', order == [g for g in C.SHEET_GROUP_NAMES if g in order]
              and order[:4] == ['identity', 'beliefs', 'preferences', 'player ties'], order)
        check('rows: group names follow SHEET_GROUPS', len(C.SHEET_GROUP_NAMES) == len(C.SHEET_GROUPS))
        check('rows: likes and dislikes in preferences', row_of(rows, 'likes')['group'] == 'preferences'
              and row_of(rows, 'dislikes')['value'] == 'Thalmor' and row_of(rows, 'likes')['editable'] is True)
        for slot in ('intimate', 'debt', 'life_debt'):
            r = row_of(rows, slot)
            check(f'rows: {slot} is a read-only memory row', r is not None and r['source'] == 'memory'
                  and r['editable'] is False and r['group'] == 'player ties', r)
        met = row_of(rows, 'met')
        check('rows: met from memory says memory and stays editable', met['source'] == 'memory' and met['editable'] is True
              and 'gate' in met['value'], met)
        check('rows: standing from the game is a game row', row_of(rows, 'standing_talk')['source'] == 'game'
              and row_of(rows, 'standing_talk')['value'] == 'friend' and row_of(rows, 'standing_talk')['editable'] is False)
        check('rows: race kept by you, age a choice', row_of(rows, 'race')['value'] == 'Nord'
              and row_of(rows, 'age_group')['value'] == 'adult' and row_of(rows, 'age_group')['editable'] is True)
        check('rows: an empty wrong row is still offered to edit', row_of(rows, 'wrong') is not None
              and row_of(rows, 'wrong')['value'] == '' and row_of(rows, 'wrong')['editable'] is True)
        check('rows: life from the game, read-only', row_of(rows, 'follower')['source'] == 'game'
              and row_of(rows, 'follower')['editable'] is False and row_of(rows, 'role')['source'] == 'you')
        check('rows: family and custom', row_of(rows, 'family')['value'] == 'Ralof, brother'
              and row_of(rows, 'custom')['value'] == 'Carries a shield')
        child = C.sheet_rows({'locked': {'age_group': 'young'}}, {'name': 'Dorthe', 'minor': 1}, 'Inga', None)
        check('rows: a child is a game age, not editable', row_of(child, 'age_group')['value'] == 'child'
              and row_of(child, 'age_group')['source'] == 'game' and row_of(child, 'age_group')['editable'] is False)
        dead = C.sheet_rows({}, {'name': 'Harkon', 'dead': 1}, 'Inga', None)
        check('rows: dead shows as a game row', row_of(dead, 'alive')['value'] == 'dead'
              and row_of(dead, 'alive')['source'] == 'game')
        (tmp / 'defaults.json').write_text(json.dumps({'version': 1, 'npcs': {'lydia|nord': {'religion': 'follows Kynareth'}}}),
                                           encoding='utf-8')
        shipped = row_of(C.sheet_rows(C.entry_for('Lydia', 'Nord'), {'name': 'Lydia'}, 'Inga', None), 'religion')
        check("rows: a shipped default has no owner ('')", shipped['value'] == 'follows Kynareth'
              and shipped['source'] == '', shipped)
        check('rows: no npc, no entry: still rows, never raises', isinstance(C.sheet_rows(None, None, 'Inga', None), list))

        # --- preferences the modules learned (Touch: fact_mlwt_, OStim Expansion: fact_mae_) ----------------------------
        touch_line = 'Likes head pats and nose boops; dislikes cheek pinches.'
        mae_line = 'Favourite positions with Inga: missionary, cowgirl.'
        prefs_npc = {'name': 'Lydia', 'fact_mae_favourites': f'41|-1|2|{mae_line}', 'fact_mlwt_prefs': f'40|-1|2|{touch_line}'}
        both = {'Touch', 'OStim Expansion'}
        got = C.fact_lines(prefs_npc, {'likes': 'honey cake', 'values': 'loyal'}, 'Inga', installed=both)
        check('preferences: typed like, then Touch, then OStim Expansion, after beliefs',
              got == ['- Cares about and will not do: loyal', '- Likes: honey cake', f'- {touch_line}', f'- {mae_line}'], got)
        got = C.fact_lines(prefs_npc, {'likes': 'honey cake'}, 'Inga', installed={'OStim Expansion'})
        check('preferences: Touch not installed drops its line', got == ['- Likes: honey cake', f'- {mae_line}'], got)
        got = C.fact_lines(prefs_npc, None, 'Inga', installed=set())
        check('preferences: neither module installed, no module lines', got == [], got)
        got = C.fact_lines(prefs_npc, None, 'Inga')
        check('preferences: no installed list outside the game keeps both', got == [f'- {touch_line}', f'- {mae_line}'], got)
        got = C.fact_lines(dict(prefs_npc, fact_mlwt_prefs='40|-1|2|  '), None, 'Inga', installed=both)
        check('preferences: an empty module fact is left out', got == [f'- {mae_line}'], got)
        rows = C.sheet_rows({'likes': 'honey cake'}, prefs_npc, 'Inga', None, installed=both)
        touch_row = row_of(rows, 'fact_mlwt_prefs')
        check('rows: the Touch line is a read-only game row in preferences', touch_row is not None
              and touch_row['group'] == 'preferences' and touch_row['source'] == 'game' and touch_row['editable'] is False
              and touch_row['label'] == 'Touch' and touch_row['value'] == touch_line, touch_row)
        mae_row = row_of(rows, 'fact_mae_favourites')
        check('rows: the OStim Expansion line follows it', mae_row is not None and mae_row['label'] == 'OStim Expansion'
              and [r['slot'] for r in rows if r['group'] == 'preferences']
              == ['likes', 'dislikes', 'fact_mlwt_prefs', 'fact_mae_favourites'], rows)
        check('rows: Touch not installed, no Touch row',
              row_of(C.sheet_rows({}, prefs_npc, 'Inga', None, installed={'OStim Expansion'}), 'fact_mlwt_prefs') is None)
        check('preference fact prefixes: Touch and OStim Expansion', C.PREFERENCE_FACTS == ('fact_mlwt_', 'fact_mae_'))

        # --- places seen first hand (the NPC file's visited list, newest last) ----------------------------------------
        check('knowledge group after life, before custom', C.SHEET_GROUP_NAMES[-3:] == ('life', 'knowledge', 'custom')
              and len(C.SHEET_GROUP_NAMES) == len(C.SHEET_GROUPS) == len(C.SHEET_ROWS), C.SHEET_GROUP_NAMES)
        places = [f'Place {n}' for n in range(1, 11)]
        travelled = {'name': 'Lydia', 'follower': 1, 'home': 'Breezehome', 'visited': places}
        lines = C.fact_lines(travelled, C.clean({'custom': 'Carries a shield'}), 'Inga')
        check('fact_lines: places been to stay out of the prompt (Knowledge already sends them)',
              not any('Has been to' in line or 'Place 10' in line for line in lines)
              and '- Home: Breezehome' in lines and '- Carries a shield' in lines, lines)
        check('places_visited: newest 8, newest first', C.places_visited(travelled) == ', '.join(reversed(places[-8:])),
              C.places_visited(travelled))
        odd = C.places_visited({'visited': ['Riverwood', ' ', 'Whiterun', 'Riverwood', 7]})
        check('places_visited: blanks and repeats in the list are skipped', odd == 'Riverwood, Whiterun', odd)
        check('places_visited: a visited string is not a list, no npc is nothing',
              C.places_visited({'visited': 'Riverwood'}) == '' and C.places_visited(None) == '')
        visited_row = row_of(C.sheet_rows({}, travelled, 'Inga', None), 'visited')
        check('rows: has been to is a read-only game row in knowledge, newest 8', visited_row is not None
              and visited_row['group'] == 'knowledge' and visited_row['source'] == 'game'
              and visited_row['editable'] is False and visited_row['value'] == ', '.join(reversed(places[-8:])),
              visited_row)
        check('rows: no visits, no knowledge row', row_of(C.sheet_rows({}, {'name': 'Lydia'}, 'Inga', None), 'visited') is None)
    finally:
        lw_state.DATA_DIR, lw_state.READ_MEMO_SECONDS, C.PATH, C.DEFAULTS_PATH = real_dir, real_memo, real_path, real_defaults

# --- final review fixes: new game facts, the proof line size, no player name -----------------------------------------
from living_world import facts_history as FH, sheet as S
old_data = FH.empty()
lydia_now = {'name': 'Lydia', 'ref_id': '0A2C94', 'base_id': '0A2C94', 'rank': 3, 'minor': 0, 'home': 'Breezehome'}
FH.sync_one(old_data, lydia_now, 'Inga', {}, 5)
old_record = next(iter(old_data['npcs'].values()))
old_record['lines'] = [l for l in old_record['lines'] if l['fact'] not in ('standing', 'alive')]  # written before them
old_record.pop('game_facts')
changes = FH.sync_one(old_data, lydia_now, 'Inga', {}, 6)
check('facts history: standing and alive new to a migrated record are written down, no change reported',
      changes == [] and any(l['fact'] == 'standing' and l['value'] == 'ally' for l in old_record['lines'])
      and 'standing' in old_record['game_facts'], (changes, old_record))
changes = FH.sync_one(old_data, dict(lydia_now, rank=4), 'Inga', {}, 7)
check('...a later real change of standing is still reported', any(c['fact'] == 'standing' for c in changes), changes)
follower_data = FH.empty()
FH.sync_one(follower_data, lydia_now, 'Inga', {}, 5)  # no follower line yet (the game value was empty)
changes = FH.sync_one(follower_data, dict(lydia_now, follower=1), 'Inga', {}, 6)
check('...an older fact with no line yet still reports its first value', any(c['fact'] == 'follower' for c in changes), changes)

proofs = {'recent': [{'text': f'Inga showed you clear proof, so you know it is true: proof {i}', 'tags': ['proof']}
                     for i in range(3)]}
knows = S.knows_lines(proofs)
check('Knows: only the newest proof (a heavy sheet stays near 260 tokens)', knows == ['- Knows: proof 2'], knows)
nameless = S.player_lines({'recent': [{'text': 'night together', 'flags': ['intimacy']}]}, {'name': 'Lydia'}, {}, '')
check('no player name: "intimate with the player", never a blank', nameless == ['- Intimacy: intimate with the player (1 time)'],
      nameless)

# --- one fact place: the modules' fact_* lines sit on the sheet (characters.module_facts) -------------------------------
ALL_MODULES = {'World', 'Survival', 'Followers', 'Relationships', 'OStim Expansion'}


def sheet_of(npc_facts, memory_dict=None, **kw):
    """fact_lines of Lydia with these npc file facts, every module installed, the talk on day 40."""
    kw = dict({'installed': ALL_MODULES, 'today': 40}, **kw)
    return C.fact_lines(dict({'name': 'Lydia'}, **npc_facts), {}, 'Inga', None, memory_dict, **kw)


# World's own wording (MLWW_Facts.Care / Together / Customer, MLWW_Loans.Text)
WORLD_SAVED = '38|-1|3|With Inga: they saved you twice, you saved them once; heals 4 to you'
WORLD_CARE = '38|-1|3|With Inga: heals 1 to you; hits 2 to you'
WORLD_FOUGHT = '39|-1|2|With Inga: 14 fights, defended them in 3; cleared 3 dungeons'
routes = [
    ('fact_saved', WORLD_SAVED, '- Life debt: With Inga: they saved you twice, you saved them once; heals 4 to you (2 days ago)'),
    ('fact_saved', WORLD_CARE, '- In fights: With Inga: heals 1 to you; hits 2 to you (2 days ago)'),
    ('fact_fought', WORLD_FOUGHT, '- Together: With Inga: 14 fights, defended them in 3; cleared 3 dungeons (yesterday)'),
    ('fact_customer', '-1|-1|1|Inga spent ~300 gold, 3 visits', '- Standing: Inga spent ~300 gold, 3 visits'),
    ('fact_loan', '37|-1|2|Inga borrowed gold from them, 50 gold unpaid', '- Debt: Inga borrowed gold from them, 50 gold unpaid (3 days ago)'),
    ('fact_affection_together', '36|-1|2|Intimate with the player 6 times in all, the last time',
     '- Intimacy: Intimate with the player 6 times in all, the last time (4 days ago)'),
    ('fact_maras_standing', '-1|-1|1|You are engaged to Inga.', '- Partner: You are engaged to Inga.'),
    ('fact_maras_kin_013bab', '38|-1|2|Ysolda, their daughter, married Inga', '- Ysolda, their daughter, married Inga (2 days ago)'),
    ('fact_mlwf_together', "-1|-1|2|You have traveled in Inga's party for 12 days.",
     "- Together: You have traveled in Inga's party for 12 days."),
    ('fact_mlwf_orders', '-1|-1|1|Standing orders from Inga: stay out of fights.', '- Standing orders from Inga: stay out of fights.'),
    ('fact_mlwf_party', "-1|-1|1|Others in Inga's party: Faendal.", "- Others in Inga's party: Faendal."),
    ('fact_surv_best_bed', '-1|-1|1|The best bed you have had with Inga: a double bed.',
     '- Habits: The best bed you have had with Inga: a double bed.'),
    ('fact_newmod_note', '-1|-1|1|Inga taught you to fish.', '- Inga taught you to fish.'),
]
for key, value, line in routes:
    got = sheet_of({key: value})
    check(f'module facts: {key} lands once in its place: {line[:28]}', got.count(line) == 1, got)
check('module facts: retired World keys are skipped (merged into fact_saved and fact_fought)',
      sheet_of({k: '30|-1|1|old count' for k in C.RETIRED_FACTS}) == [])
custom_last = sheet_of({'fact_newmod_note': '-1|-1|1|Inga taught you to fish.', 'home': 'Breezehome'})
check('module facts: an unknown fact_ prefix goes to the custom group, after life', custom_last
      == ['- Home: Breezehome', '- Inga taught you to fish.'], custom_last)
for key, value in (('fact_surv_cold', '-1|40|3|Inga is freezing.'), ('fact_surv_road', '-1|40|2|Inga has gone 3 days without a real bed.'),
                   ('fact_surv_supplies', '-1|40|2|Inga is carrying no food.'),
                   ('fact_surv_warming', '-1|40|2|Inga has warmed up since the cold got to them.')):
    check(f'module facts: Survival right-now {key} stays off the sheet', sheet_of({key: value}) == [], sheet_of({key: value}))
check('module facts: a lasting undated Survival fact is not right now',
      not C.right_now_fact({'key': 'fact_surv_v_self', 'day': -1, 'expires': -1, 'priority': 2}))
rescued = dict(memory.empty(), recent=[mem_entry('Inga saved you from a bandit chief', 38, ['rescue']),
                                       mem_entry('night together', 36, ['intimacy'])])
with_save = sheet_of({'fact_saved': WORLD_SAVED, 'fact_affection_together': routes[5][1]}, rescued)
check('module facts: a World line that counts a rescue replaces the memory life debt',
      [l for l in with_save if l.startswith('- Life debt')] == [routes[0][2]], with_save)
check('module facts: the times-together count replaces the memory count',
      [l for l in with_save if l.startswith('- Intimacy')] == [routes[5][2]], with_save)
care_only = sheet_of({'fact_saved': WORLD_CARE}, rescued)
check('module facts: heals and friendly hits alone are no life debt; the remembered rescue stays',
      '- Life debt: Inga saved their life' in care_only and routes[1][2] in care_only
      and not any(l.startswith('- Life debt: With') for l in care_only), care_only)
right_now_affection = sheet_of({'fact_affection': '40|40|1|Affection you and the player could share right now: hugs.'}, rescued)
check("module facts: OStim Expansion's right-now affection does not replace the remembered count",
      '- Intimacy: intimate with Inga (1 time)' in right_now_affection, right_now_affection)
no_world = sheet_of({'fact_saved': WORLD_SAVED, 'fact_fought': WORLD_FOUGHT}, rescued, installed=ALL_MODULES - {'World'})
check('module facts: World not installed drops its lines, the memory life debt comes back',
      not any('With Inga' in l for l in no_world) and '- Life debt: Inga saved their life' in no_world, no_world)
check('module facts: one dated by a later save is not told, a preference neither', sheet_of(
    {'fact_fought': '52|-1|2|With Inga: 20 fights', 'fact_mlwt_prefs': '52|-1|2|Likes hugs.'}, installed=ALL_MODULES | {'Touch'}) == [])
check('module facts: an expired fact is gone', sheet_of({'fact_surv_meal': '35|38|2|You and Inga shared a meal'}) == [])
stale = sheet_of({'fact_surv_meal': '37|41|2|You and Inga shared a meal'})
check("module facts: dated by the talk's day, not a stale day file", stale == ['- Habits: You and Inga shared a meal (3 days ago)'],
      stale)
from living_world import facts_history as FH12
background = FH12.background_lines(None, {'name': 'Lydia', 'fact_surv_meal': '37|41|2|You and Inga shared a meal'}, 'Inga',
                                   data=FH12.empty(), today=40)
check("background: the talk's day reaches the sheet", '- Habits: You and Inga shared a meal (3 days ago)' in background, background)
hooded = sheet_of({'fact_fought': WORLD_FOUGHT, 'fact_newmod_note': '-1|-1|1|Inga taught you to fish.', 'follower': 1},
                  memory.empty(), known_as='the hooded stranger')
check('module facts: masked for an NPC who never learned the name (the live Follower line too)',
      not any('Inga' in l for l in hooded)
      and '- Together: With the hooded stranger: 14 fights, defended them in 3; cleared 3 dungeons (yesterday)' in hooded
      and '- The hooded stranger taught you to fish.' in hooded
      and '- Follower: yes, travels with the hooded stranger' in hooded, hooded)
check('Follower line keeps the name for an NPC who knows it',
      '- Follower: yes, travels with Inga' in C.fact_lines({'name': 'Lydia', 'follower': 1}, {}, 'Inga'))
capped = sheet_of({'fact_fought': '39|-1|2|fought beside Inga', 'fact_mlwf_together': "-1|-1|2|You traveled 12 days.",
                   'fact_mlwf_grown': '36|-1|3|You have grown: block.', 'fact_mlwf_back': '30|-1|2|You are back.',
                   'fact_surv_v_self': '-1|-1|2|You are a vampire.', 'fact_surv_best_bed': '-1|-1|1|Best bed: a double bed.',
                   'fact_surv_bed': '39|41|2|Inga slept by the road.', 'fact_surv_drank': '38|41|2|You drank mead.',
                   'fact_surv_meal': '37|41|2|You shared a meal.'})
together = [l for l in capped if l.startswith('- Together')]
habits = [l for l in capped if l.startswith('- Habits')]
check('module facts: Together at most 2, priority first, dated before undated',
      together == ['- Together: You have grown: block. (4 days ago)', '- Together: fought beside Inga (yesterday)'], together)
check('module facts: Habits at most 3, an identity fact first, then dated habits before undated ones',
      habits == ['- Habits: You are a vampire.', '- Habits: Inga slept by the road. (yesterday)',
                 '- Habits: You drank mead. (2 days ago)'], habits)
check('module facts: preferences stay in their own group, never twice',
      C.fact_lines({'name': 'Lydia', 'fact_mlwt_prefs': '4|-1|2|Likes hugs.'}, {}, 'Inga', installed={'Touch'}, today=40)
      == ['- Likes hugs.'])
given_and_note = S.player_lines(memory.empty(), {'name': 'Lydia'}, {}, 'Inga', given={'partner': ['- Partner: Ysolda (spouse)']},
                                module={'partner': [('- Partner: You are engaged to Inga.', False)]})
check('player_lines: the facts-history partner, then the module note', given_and_note
      == ['- Partner: Ysolda (spouse)', '- Partner: You are engaged to Inga.'], given_and_note)
check('masked_value is shared (public)', S.masked_value('Life debt', 'Inga saved them', lambda t: t.replace('Inga', 'the stranger'))
      == 'the stranger saved them')
check('debug: the module lines one sheet sends', C.module_fact_lines({'name': 'Lydia', 'fact_fought': WORLD_FOUGHT}, 'Inga', 40, None)
      == [routes[2][2]])

# the module lines' budget: shared by the speakers like the memory block's facts budget, counted on the line as sent
many = {'fact_saved': WORLD_SAVED, 'fact_fought': WORLD_FOUGHT, 'fact_customer': '-1|-1|1|Inga spent ~300 gold, 3 visits',
        'fact_mlwf_together': "-1|-1|2|You have traveled in Inga's party for 12 days in all, since first joining 20 days ago.",
        'fact_mlwf_orders': "-1|-1|1|Standing orders from Inga: stay out of fights, be the party's healer.",
        'fact_mlwf_party': "-1|-1|1|Others in Inga's party: Faendal, Meeko.",
        'fact_surv_best_bed': '-1|-1|1|The best bed you have had with Inga: a double bed at the Bannered Mare.',
        'fact_surv_bed': '39|40|2|Inga slept in a bedroll by the road; you slept beside them.',
        'fact_surv_drank': '39|40|2|You drank too much mead with Inga last night.'}
for speakers, budget in ((1, 150), (3, 60), (10, 60)):
    facts = C.module_facts({'npc': dict({'name': 'Lydia'}, **many), 'player': 'Inga', 'installed': None, 'today': 40,
                            'speakers': speakers})
    check(f'budget: {speakers} speaker(s), module lines within {budget} tokens',
          facts and sum(memory.tokens(f['line']) + 1 for f in facts) <= budget, facts)
long_line = C.module_facts({'npc': {'name': 'Lydia', 'fact_newmod_x': '-1|-1|1|' + 'word ' * 200}, 'player': 'Inga', 'today': 40})
check('budget: a cut line is charged at its cut length', long_line and len(long_line[0]['line']) <= C.MODULE_CHARS, long_line)
mod_npc = dict({'name': 'Lydia', 'spouse': 1, 'rank': 3, 'home': 'Breezehome'},
               fact_saved=WORLD_SAVED, fact_maras_standing='-1|-1|1|You are engaged to Inga.',
               fact_affection_together=routes[5][1], fact_surv_best_bed='-1|-1|1|Best bed: a double bed.',
               fact_newmod_note='-1|-1|1|Inga taught you to fish.', fact_surv_cold='-1|40|3|Inga is freezing.')
mod_rows = C.sheet_rows({}, mod_npc, 'Inga', rescued, installed=ALL_MODULES, today=40)
saved_row = next((r for r in mod_rows if r['slot'] == 'fact_saved'), None)
check('rows: a module line is a read-only row, its source the module', saved_row is not None
      and saved_row['group'] == 'player ties' and saved_row['label'] == 'Life debt' and saved_row['source'] == 'World'
      and saved_row['editable'] is False and saved_row['value'].startswith('With Inga: they saved you'), saved_row)
check('rows: the replaced memory life debt and intimacy rows are gone',
      not any(r['slot'] in ('life_debt', 'intimate') for r in mod_rows), mod_rows)
tie_slots = [r['slot'] for r in mod_rows if r['group'] == 'player ties' and r['value']]
check('rows: each module row right after its slot, as the prompt sends them',
      tie_slots[:4] == ['partner_talk', 'fact_maras_standing', 'standing_talk', 'fact_affection_together'], tie_slots)
habit_row = next((r for r in mod_rows if r['slot'] == 'fact_surv_best_bed'), None)
check('rows: Survival habit in life', habit_row is not None and habit_row['group'] == 'life'
      and habit_row['source'] == 'Survival' and habit_row['label'] == 'Habits', habit_row)
custom_row = next((r for r in mod_rows if r['slot'] == 'fact_newmod_note'), None)
check('rows: an unknown fact in custom, read-only', custom_row is not None and custom_row['group'] == 'custom'
      and custom_row['editable'] is False, custom_row)
check('rows: no right-now Survival row', not any(r['slot'] == 'fact_surv_cold' for r in mod_rows))

# size: sheet + memory block of a Lydia-like follower with World, Survival and Followers facts, against the same NPC as
# it was sent before the move (the module facts in the memory block, inside its shared facts budget)
big = 'Inga Stormblade'
lydia_full = {'name': 'Lydia', 'race': 'Nord', 'sex': 'female', 'rank': 3, 'follower': 1, 'home': 'Breezehome',
              'fact_saved': f'38|-1|3|With {big}: they saved you twice, you saved them once; heals 4 to you, 2 to them',
              'fact_fought': f'39|-1|2|With {big}: 14 fights, defended them in 3; cleared 3 dungeons',
              'fact_customer': f'-1|-1|1|{big} spent ~300 gold, 3 visits',
              'fact_mlwf_together': f"-1|-1|2|You have traveled in {big}'s party for 12 days in all, since first joining 20 days ago.",
              'fact_mlwf_orders': f"-1|-1|1|Standing orders from {big}: stay out of fights, be the party's healer.",
              'fact_mlwf_party': f"-1|-1|1|Others in {big}'s party: Faendal, Meeko.",
              'fact_mlwf_waited': f'35|37|2|You waited at Breezehome for 2 days until {big} came back for you.',
              'fact_mlwf_grown': f"36|-1|3|Since you first joined {big}'s party (20 days ago) you have grown: one-handed, block.",
              'fact_mlwf_habits': f'-1|-1|1|While traveling together you have seen {big} pick every lock and read every book.',
              'fact_surv_best_bed': f'-1|-1|1|The best bed you have had with {big}: a double bed at the Bannered Mare.',
              'fact_surv_bed': f'39|40|2|{big} slept in a bedroll by the road; you slept beside them.',
              'fact_surv_drank': f'39|40|2|You drank too much mead with {big} last night.',
              'fact_surv_fav_player': f'-1|-1|1|{big} eats sweetrolls most often.',
              'fact_surv_meal': f'39|41|2|You and {big} shared a meal of venison stew',
              'fact_surv_road': f'-1|40|2|{big} has gone 3 days without a real bed.',
              'fact_surv_cold': f'-1|40|3|{big} is freezing.'}
lydia_mem = dict(memory.empty(), recent=[
    {'day': 30 + memory.MANTELLA_DAY, 'text': f'{big} met Lydia in Dragonsreach.', 'flags': ['first_meeting']},
    {'day': 38 + memory.MANTELLA_DAY, 'text': f'{big} saved you from a bandit chief', 'flags': ['rescue']}],
    facts=[{'status': 'open', 'text': f'Lydia owes {big} 50 gold for the shield', 'day': 37 + memory.MANTELLA_DAY}])
lydia_entry = {'likes': 'mead, sweetrolls', 'values': 'duty to her Thane'}
lydia_modules = {'World', 'Survival', 'Followers'}


def old_rows(npc, today, installed):
    """The rows the memory block was given before the move (the old lasting_facts: no right-now, no preferences)."""
    return [r for r in lw_state.game_facts(npc, today, installed)
            if not (r['key'].startswith('fact_surv_') and r['priority'] >= 3 and r['day'] < 0)
            and not r['key'].startswith(C.PREFERENCE_FACTS)]


def per_npc_tokens(speakers, moved):
    budget = max(memory.FACT_TOKENS // speakers, memory.MIN_GROUP_FACT_TOKENS)  # as memory.memory_text shares it
    installed = lydia_modules if moved else set()  # before: no module line on the sheet
    sheet = '\n'.join(C.fact_lines(lydia_full, lydia_entry, big, None, lydia_mem, installed=installed, today=40,
                                   speakers=speakers))
    rows = [] if moved else old_rows(lydia_full, 40, lydia_modules)
    block = memory.facts_text(lydia_mem, rows, 40 + memory.MANTELLA_DAY, big, 'Lydia', budget, companion=True)
    return memory.tokens(sheet) + memory.tokens(block), sheet, block


for speakers in (1, 3):
    before, _, _ = per_npc_tokens(speakers, False)
    after, sheet_text, block_text = per_npc_tokens(speakers, True)
    check(f'size: {speakers} speaker(s), sheet + memory block per NPC not above before the move ({after} <= {before})',
          after <= before, (after, before, sheet_text, block_text))

print('RESULT: ' +('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
