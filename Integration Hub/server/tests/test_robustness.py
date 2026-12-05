"""Robustness tests for the Hub's server side: normal and broken model replies, files,
limits, threads, and a long playthrough of ordinary talks. Nothing is random.
Everything is written under one temp folder; a guard records any write that goes anywhere else.
Run with a Python 3.11: test_robustness.py <repo server dir>"""
import builtins, io, json, logging, os, shutil, sys, tempfile, threading, time
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
import living_world
from living_world import lw_state, memory, memory_ui, server_status, settings
living_world.embed.use(None)  # no memory search model here, and never a download from a test
memory.SUMMARY_RETRY_SECONDS = 0  # retried summary calls without the real wait

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)[:400]) if not cond else ''))
    if not cond:
        FAILS.append(name)

logging.getLogger('Mantella').addHandler(logging.NullHandler())  # the warnings are expected here; keep the output short

# --- every write must land in the temp folder ---
TOP = tempfile.mkdtemp(prefix='lw-robust-')
TOP_REAL = os.path.normcase(os.path.abspath(TOP))
OUTSIDE = []
def _guard(*paths):
    for path in paths:
        if isinstance(path, int):
            continue
        real = os.path.normcase(os.path.abspath(os.fspath(path)))
        if not (real == TOP_REAL or real.startswith(TOP_REAL + os.sep)):
            OUTSIDE.append(real)
_real = {'open': builtins.open, 'replace': os.replace, 'rename': os.rename, 'mkdir': os.mkdir, 'remove': os.remove}
def _open(file, mode='r', *a, **k):
    if any(c in mode for c in 'wax+'):
        _guard(file)
    return _real['open'](file, mode, *a, **k)
builtins.open = io.open = _open
os.replace = lambda src, dst, *a, **k: (_guard(src, dst), _real['replace'](src, dst, *a, **k))[1]
os.rename = lambda src, dst, *a, **k: (_guard(src, dst), _real['rename'](src, dst, *a, **k))[1]
os.mkdir = lambda path, *a, **k: (_guard(path), _real['mkdir'](path, *a, **k))[1]
os.remove = lambda path, *a, **k: (_guard(path), _real['remove'](path, *a, **k))[1]

def folder(name):
    path = os.path.join(TOP, name)
    os.makedirs(path, exist_ok=True)
    return path

lw_state.DATA_DIR = folder('channel')
REAL_OVERRIDES, REAL_SETTINGS = settings.load_profile_overrides, settings.load
OVERRIDES = {}  # the real files sit next to the extension: the hooks read these stand-ins instead
settings.load_profile_overrides = lambda path=None: OVERRIDES
settings.load = lambda path=os.path.join(TOP, 'settings.json'): REAL_SETTINGS(path)


# --- stand-ins for Mantella's classes (as in test_memory.py) ---
class Char:
    def __init__(self, name, ref_id, bio='A person.'):
        self.name, self.ref_id, self.bio = name, ref_id, bio

class Thread:
    def __init__(self, lines):
        self.lines = lines
    def get_talk_only(self, include_system_generated_messages=False):
        return list(self.lines)
    def transform_to_dict_representation(self, messages):
        return '\n'.join(str(m) for m in messages)
    def __len__(self):
        return len(self.lines)

class Params:
    def __init__(self, lines, chars):
        self.messages, self.characters = Thread(lines), chars

class People:
    def __init__(self, player='Player'):
        self.player = player
    def get_player_name(self):
        return self.player

class Game:
    def __init__(self, path):
        self.conversation_folder_path = path

class FakeSummaries:
    """Thread split, grouping and the summary call; reply() gives each call's answer and may raise."""
    def __init__(self, threads, reply, game=None):
        self.threads, self.reply, self.calls = threads, reply, 0
        self._Summaries__game, self._Summaries__language_name = game, 'English'
    def get_threads_for_summarization(self, messages, npcs):
        return self.threads
    def group_shared_threads(self, threads):
        groups = {}
        for name, p in threads.items():
            groups.setdefault(tuple(p.messages.lines), []).append(name)
        return list(groups.values())
    def summarize_conversation(self, text, prompt):
        self.calls += 1
        reply = self.reply() if callable(self.reply) else self.reply
        if isinstance(reply, Exception):
            raise reply
        return reply


def valid_memory(m):
    return (set(m) >= set(memory.empty()) and isinstance(m['recent'], list) and all(isinstance(e, dict) and isinstance(e.get('day'), int)
            and isinstance(e.get('hour'), int) and isinstance(e.get('text', ''), str) for e in m['recent'])
            and isinstance(m['long_term'], dict) and all(isinstance(v, str) for v in m['long_term'].values())
            and isinstance(m['feeling'], str) and isinstance(m['facts'], list) and isinstance(m['talks'], int) and m['talks'] >= 0
            and all(isinstance(f['text'], str) and f['text'].strip() and len(f['text']) <= memory.MAX_FACT_CHARS for f in m['facts'])
            and (m['profile'] == {} or memory.clean_profile(m['profile']) == m['profile']))

def first_error(fn, *args):
    try:
        fn(*args)
        return None
    except Exception as e:
        return f'{type(e).__name__}: {e}'


# ======================= 1. model replies =======================
GOOD = {'memory': 'We walked to Riverwood.', 'feelings': {'Lydia': 'glad'}, 'kept': [],
        'promises': [{'text': 'Bring Lydia a steel sword', 'by': 'Player', 'due_in_days': 3}]}
WRITTEN = json.dumps(GOOD)
for label, reply in (('clean JSON', WRITTEN), ('JSON in a code block', '```json\n' + WRITTEN + '\n```'),
                     ('JSON with a lead-in', 'Here is the summary:\n' + WRITTEN)):
    mem = memory.empty()
    memory.add_promises(mem, reply, 10)
    check(f'a reply as {label}: memory, feeling and promise are read',
          memory.parse_summary(reply, ['Lydia']) == ('We walked to Riverwood.', {'Lydia': 'glad'})
          and [(f['text'], f['by'], f['due_day']) for f in mem['facts']] == [('Bring Lydia a steel sword', 'Player', 13)],
          (memory.parse_summary(reply, ['Lydia']), mem['facts']))
check('a reply as plain text: the text and the feeling are read',
      memory.parse_summary('We fished at the lake.\n\nFeelings: Lydia: glad', ['Lydia'])[0] == 'We fished at the lake.')
check('a reply with only a memory: no feeling, no promise', memory.parse_summary('{"memory": "We rested."}', ['Lydia']) == ('We rested.', {}))
for label, reply in (('empty', ''), ('missing', None), ('cut off', WRITTEN[:60])):
    mem = memory.empty()
    check(f'a reply that is {label}: no error, no promise made up',
          first_error(memory.parse_summary, reply, ['Lydia']) is None and first_error(memory.add_promises, mem, reply, 10) is None and mem['facts'] == [], mem['facts'])
check('regression: a due day of "²" is no number, not a crash', first_error(memory.add_promises, memory.empty(),
      json.dumps({'promises': [{'text': 'Bring a sword back', 'due_in_days': '²'}]}), 5) is None)
check('regression: a 30-digit rating is refused, not a crash', memory.clean_profile({c: 10 ** 30 for c in memory.CHANNELS}) == {})
check('regression: an essay-long feeling from the model is cut',
      len(memory.parse_summary(json.dumps({'memory': 'm', 'feelings': {'Ann': 'warm ' * 5000}}), ['Ann'])[1]['Ann']) <= memory.MAX_FEELING_CHARS
      and len(memory.parse_summary('m\nFeelings: ' + 'warm ' * 5000, ['Ann'])[1]['Ann']) <= memory.MAX_FEELING_CHARS)

# promises lapse exactly as designed
lap = memory.empty()
memory.add_promises(lap, json.dumps({'promises': [{'text': 'Fix the mill gate', 'due_in_days': 1}, {'text': 'Visit the shrine one day'}]}), 10)
memory.add_promises(lap, '{}', 71)
on71 = memory.open_promises(lap)
memory.add_promises(lap, '{}', 72)
on72 = memory.open_promises(lap)
memory.add_promises(lap, '{}', 130)
on130 = memory.open_promises(lap)
memory.add_promises(lap, '{}', 131)
check('promises lapse at 60 days late and 120 days undated, not a day sooner',
      len(on71) == 2 and on72 == ['Visit the shrine one day'] and on130 == on72 and memory.open_promises(lap) == [], (on71, on72, on130))
check('lapsed promises are kept as history', [f['status'] for f in lap['facts']] == ['lapsed', 'lapsed'], lap['facts'])
many = memory.empty()
for d in range(25):
    memory.add_promises(many, json.dumps({'promises': [{'text': f'Errand number {d} for the town', 'due_in_days': None}]}), d)
check('never more than 10 open promises, the newest stay', memory.open_promises(many) == [f'Errand number {d} for the town' for d in range(15, 25)], memory.open_promises(many))
check('stored facts capped', len(many['facts']) <= memory.MAX_FACTS)


# ======================= 2. hand-edited memory files =======================
store = memory.MemoryStore(folder('conv1'), 'Player1')
shared_dir = Path(store.root) / 'shared'
shared_dir.mkdir(parents=True, exist_ok=True)

p = store._path('Keep', '1')
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps({'recent': [{'day': 1, 'hour': 2, 'text': 'Keep this memory.'}],
                         'profile': {'talk': '²', 'deeds': 1, 'care': 1, 'gifts': 1, 'physical': 1}}), encoding='utf-8')
check('regression: an odd rating does not make a good file "unreadable" (starting empty)',
      store.load('Keep', '1')['recent'][0]['text'] == 'Keep this memory.' and not list(p.parent.glob('Keep - 1.json.unreadable*')))
p.write_text('{"recent": [{"day": Infinity, "hour": 1, "text": "Inf day."}], "talks": 1e999}', encoding='utf-8')
check('regression: Infinity in a hand-edited file is read as no date', first_error(store.load, 'Keep', '1') is None
      and store.load('Keep', '1')['recent'][0]['day'] == -1)
(shared_dir / 'fedcba9876543210.json').write_text('[1, 2]', encoding='utf-8')
p.write_text(json.dumps({'recent': [{'day': 1, 'hour': 2, 'shared': 'fedcba9876543210'}]}), encoding='utf-8')
check('regression: a shared file that is not a dict does not break the load', first_error(store.load, 'Keep', '1') is None
      and store.load('Keep', '1')['recent'][0]['text'] == '')
p.write_text('[' * 100000, encoding='utf-8')
check('regression: a deeply nested file is set aside, not a crash', first_error(store.load, 'Keep', '1') is None)
m = dict(memory.empty(), feeling='a\ud83db', recent=[{'day': 1, 'hour': 1, 'text': 'x\udc00y'}])
check('regression: a lone surrogate from a model reply still saves', first_error(store.save, 'Sur', '1', m) is None
      and store.load('Sur', '1')['feeling'] == 'a?b' and not list(Path(store.root).glob('*.tmp')))

# save and load round-trip
data = dict(memory.empty(), feeling='fond', talks=3, long_term={'earlier': 'We met in Whiterun.'},
            recent=[{'day': 4, 'hour': 9, 'text': 'We cleared Bleak Falls Barrow.'}, {'day': 5, 'hour': 20, 'text': 'We drank at the Bannered Mare.'}])
memory.add_promises(data, WRITTEN, 5)
store.save('Round', '1', data)
loaded = store.load('Round', '1')
check('save then load gives back the same memory', all(loaded[k] == data[k] for k in data), (loaded, data))


# ======================= 3. game facts, npc files, channel files =======================
rows = lw_state.game_facts({'fact_a': '3|-1|1|You like stew', 'fact_b': '5|-1|3|You healed me', 'fact_c': '1|4|3|Long over',
                            'fact_d': '2|9|2|The gate is broken', 'fact_e': '1|2', 'fact_f': '', 'note_g': '1|-1|3|Not a fact'}, 6)
check('game facts: valid ones kept, expired and unfinished ones left out, most important first',
      [r['text'] for r in rows] == ['You healed me', 'The gate is broken', 'You like stew'], rows)
check('a fact expires the day after its expiry day', [r['text'] for r in lw_state.game_facts({'fact_a': '1|10|1|seen'}, 10)] == ['seen']
      and lw_state.game_facts({'fact_a': '1|10|1|seen'}, 11) == [] and lw_state.game_facts({'fact_a': '1|10|1|seen'}, None) != [])

npc_dir = Path(lw_state.DATA_DIR) / 'npc'
npc_dir.mkdir(parents=True, exist_ok=True)
NPC_FILES = [b'', b'{', b'null', b'[]', b'"x"', b'{"int": [1, 2]}', b'{"string": "x"}', b'{"int": {"close": "yes"}, "string": {"name": 5}}',
             b'[' * 100000, b'{"string": {"name": "S\xf3ra"}}', bytes(range(256)), b'{"int": null, "float": {"a": 1e999}}']
errors = []
for i, raw in enumerate(NPC_FILES):
    (npc_dir / f'00000{i:03X}.json').write_bytes(raw)
    (Path(lw_state.DATA_DIR) / 'conversation.json').write_bytes(raw)
    try:
        npc = lw_state.load_npc(f'00000{i:03X}')
        assert isinstance(npc, dict)
        lw_state.game_facts(npc, 5)
        assert lw_state.load_today() is None or isinstance(lw_state.load_today(), int)
        assert isinstance(lw_state.load_conversation(), list) and isinstance(lw_state.load_player_name(), str)
        assert isinstance(lw_state.load_world(), dict) and isinstance(lw_state.load_banter(), dict)
        lw_state.jobs_text(lw_state.load_conversation())
    except Exception as e:
        errors.append(f'{i}: {type(e).__name__}: {e}')
check('npc and channel files with wrong types or broken bytes read as empty, never raise', not errors, errors[:3])
conv = {'int': {'day': True}, 'stringList': {'speakers': ['0001A67B', 5, None, '../world', 'ABC\n', 'fffffffff', '00000000']}}
(Path(lw_state.DATA_DIR) / 'conversation.json').write_text(json.dumps(conv), encoding='utf-8')
ids = [s['base_id'] for s in lw_state.load_conversation()]
check('speaker list: only real base ids, no path tricks or line breaks', ids == ['0001A67B', '5', '00000000'], ids)
check('today: true is not a day', lw_state.load_today() is None)
for value, want in ((-1, None), (0, 0), (10 ** 30, 10 ** 30), (1.5, None), ('3', None)):
    (Path(lw_state.DATA_DIR) / 'conversation.json').write_text(json.dumps({'int': {'day': value}}), encoding='utf-8')
    check(f'today from {value!r}', lw_state.load_today() == want, lw_state.load_today())
check('regression: a base id with a line break is refused', not lw_state.BASE_ID.match('0001A67B\n'))

overrides_path = os.path.join(TOP, 'overrides.json')
errors = []
for raw in (b'', b'[]', b'null', b'{"Lydia": 5}', b'{"memory_budget": true}', b'{"a":' * 50000, '﻿{"Lydia": {}}'.encode('utf-8'), bytes(range(256))):
    Path(overrides_path).write_bytes(raw)
    try:
        assert isinstance(REAL_OVERRIDES(overrides_path), dict)
        assert set(REAL_SETTINGS(overrides_path)) == set(settings.DEFAULTS)
    except Exception as e:
        errors.append(f'{raw[:20]!r}: {type(e).__name__}: {e}')
check('regression: settings and profile overrides that are broken or deeply nested fall back, never raise', not errors, errors[:3])


# ======================= 4. limits and token budgets =======================
HEAD = memory.tokens('Below is a summary of past events:\n')
def marker(name):
    return memory.tokens(f"[This is the beginning of {name}'s memory. Only {name} knows what is in this block; the others here learn it "
                         f"only if {name} says it aloud.]\n\n[This is the end of {name}'s memory]") + 1

def memory_bound(chars, store, budget, budget_for=None):
    """The most memory_text may give: per NPC their facts share and memory share, plus the fixed wrapper text."""
    n = max(1, len(chars))
    total = HEAD
    for c in chars:
        mem = store.load(c.name, c.ref_id)
        b = min(budget_for(c) if budget_for else budget, budget)
        if b >= budget:
            b += memory.long_known_bonus(mem, budget)
        total += max(memory.FACT_TOKENS // n, memory.MIN_GROUP_FACT_TOKENS) + 1 + max(b // n, 0) + 2 + (marker(c.name) if n > 1 else 0)
    return total

store = memory.MemoryStore(folder('conv2'), 'Player1')
pool = [Char(f'Person {i}', f'{i:06X}') for i in range(3)]
for c in pool:
    mem = dict(memory.empty(), feeling='warm', talks=20,
               recent=[{'day': d, 'hour': 9, 'text': f'Day {d}: ' + 'a long talk about everything ' * 5} for d in range(30)])
    memory.add_promises(mem, json.dumps({'promises': [{'text': f'Errand {k} for the jarl of the hold', 'due_in_days': k} for k in range(8)]}), 3)
    store.save(c.name, c.ref_id, mem)
facts = lambda c: [{'day': 1, 'priority': 1 + k % 3, 'text': f'You healed me {k} times on the road to Riften'} for k in range(8)]
for count in (1, 2, 3):
    for budget in (90, 400, 1500):
        ctx = {'characters': pool[:count], 'world_id': 'Player1', 'today': 31, 'player': 'Player', 'facts_for': facts,
               'profile_overrides': {}, 'profile_seen': lambda c, p: None}
        out = memory.memory_text('stock', ctx, store, budget, None)
        check(f'memory text of {count} NPCs stays inside a budget of {budget}',
              out != 'stock' and memory.tokens(out) <= memory_bound(pool[:count], store, budget), (memory.tokens(out), memory_bound(pool[:count], store, budget)))
for budget in (0, 1, 2, 3, 50):
    out = memory.facts_text(store.load('Person 1', '000001'), facts(None), 5, 'Player', 'Person 1', budget)
    check(f'facts within a budget of {budget}', memory.tokens(out) <= budget + 1, (memory.tokens(out), out[:100]))
check('regression: a hand-edited essay of a feeling stays inside the budget',
      memory.tokens(memory.render(dict(memory.empty(), feeling='warm ' * 5000), 100)) <= 100)
check('empty memory, no facts: Mantella text kept', memory.memory_text('stock', {'characters': [Char('Nobody', '0000AA')], 'world_id': 'Player1'}, store) == 'stock')
huge = dict(memory.empty(), recent=[{'day': d, 'hour': 9, 'text': 'x' * 1200} for d in range(5000)], long_term={'earlier': 'y' * 100000})
t0 = time.perf_counter()
out = memory.render(huge, 1500)
check('a huge memory renders inside the budget, quickly', memory.tokens(out) <= 1500 and time.perf_counter() - t0 < 1, (memory.tokens(out), time.perf_counter() - t0))


# ======================= 5. the hooks, as Mantella calls them =======================
conv_dir = folder('conv3')
GAME = Game(conv_dir)
def write_npc(base_id, name, ref_id, **values):
    ints = {'minor': 0, **{k: v for k, v in values.items() if isinstance(v, int)}}  # the game confirms an adult
    strings = {'name': name, 'ref_id': ref_id, **{k: v for k, v in values.items() if isinstance(v, str)}}
    (Path(lw_state.DATA_DIR) / 'npc').mkdir(parents=True, exist_ok=True)
    (Path(lw_state.DATA_DIR) / 'npc' / f'{base_id}.json').write_text(json.dumps({'int': ints, 'string': strings}), encoding='utf-8')
def write_conversation(base_ids, day=5, player='Player'):
    (Path(lw_state.DATA_DIR) / 'conversation.json').write_text(json.dumps(
        {'int': {'day': day}, 'string': {'player': player}, 'stringList': {'speakers': base_ids}}), encoding='utf-8')
def blocks(text):
    """{name: that NPC's block} from a group memory text."""
    out = {}
    for part in text.split("[This is the beginning of ")[1:]:
        out[part.split("'s memory.")[0]] = part
    return out

# the game writes all 8 hex digits of a reference; Mantella keeps the last 6 (a light plugin's FE id its last 3)
check('ref ids compared the way Mantella keeps them', living_world._ref('FE1DD821') == living_world._ref('000821')
      and living_world._ref('0A01A2B3') == living_world._ref('01A2B3') and living_world._ref('0xfe1dd821') == living_world._ref('000821')
      and living_world._ref(0xFE1DD821 - (1 << 32)) == living_world._ref('FE1DD821') and living_world._ref('00013482') == living_world._ref('013482'))
check('odd ref ids are no ref', [living_world._ref(v) for v in (None, '', 'zz', True, 1.5, [])] == [None] * 6)
write_npc('000AAAA1', 'Bandit', '0A012345', fact_a='-1|-1|3|First bandit fact')
write_npc('000AAAA2', 'Bandit', 'FE000999', fact_a='-1|-1|3|Second bandit fact')
write_conversation(['000AAAA1', '000AAAA2'])
OVERRIDES.clear()
OVERRIDES['Bandit 2'] = {'talk': 1, 'deeds': 1, 'care': 1, 'gifts': 1, 'physical': 3}
summ = FakeSummaries({}, '', GAME)
out = living_world._memory_text('stock', {'characters': [Char('Bandit', '012345'), Char('Bandit 2', '000999')], 'world_id': 'P1', 'summaries': summ})
got = blocks(out)
# the modules' facts are on each NPC's character sheet now (characters.module_facts), never in the memory block
check('same-named NPCs: no module fact in either memory block (they are on the sheet)',
      'bandit fact' not in out, out[:600])
check('same-named NPCs: each sheet carries its own module fact', [
    [l for l in living_world.characters.fact_lines(s, {}, 'Player', installed=None, today=5) if 'bandit fact' in l]
    for s in lw_state.load_conversation()] == [['- First bandit fact'], ['- Second bandit fact']], lw_state.load_conversation())
profiles = json.loads((Path(lw_state.DATA_DIR) / lw_state.PROFILES).read_text(encoding='utf-8'))['int']
check('regression: a profile goes to that NPC, not to one with the same name', profiles.get('000aaaa2_physical') == 3
      and not any(k.startswith('000aaaa1') for k in profiles), profiles)
OVERRIDES.clear()

# a stranger Mantella calls by a follower's name gets a stranger's budget, the follower (numbered) a close one's
write_npc('000BBBB1', 'Lydia', '000A2C94', close=1, follower=1)
write_npc('000BBBB2', 'Lydia', '0A022222', close=0)
write_conversation(['000BBBB1', '000BBBB2'])
lstore = memory.MemoryStore(conv_dir, 'P1')
for c in (Char('Lydia', '022222'), Char('Lydia 2', '0A2C94')):
    lstore.save(c.name, c.ref_id, dict(memory.empty(), recent=[{'day': d, 'hour': 9, 'text': f'{c.name} day {d} ' + 'z' * 200} for d in range(60)]))
out = living_world._memory_text('stock', {'characters': [Char('Lydia', '022222'), Char('Lydia 2', '0A2C94')], 'world_id': 'P1', 'summaries': summ})
got = blocks(out)
stranger_cap = settings.DEFAULTS['memory_budget_stranger'] // 2 + memory.MIN_GROUP_FACT_TOKENS + marker('Lydia') + 5
check('regression: closeness follows the same speaker as the facts, not the name',
      memory.tokens(got.get('Lydia', '')) <= stranger_cap < memory.tokens(got.get('Lydia 2', '')), (memory.tokens(got.get('Lydia', '')), memory.tokens(got.get('Lydia 2', ''))))

# one close NPC known for a long time: never past the hard cap, facts and a long feeling included
write_npc('000CCCC1', 'Serana', '0200A2C9', close=1, follower=1, **{f'fact_{k}': f'3|-1|{1 + k % 3}|Fact {k} ' + 'q' * 120 for k in range(30)})
write_conversation(['000CCCC1'], day=40)
sstore = memory.MemoryStore(conv_dir, 'P1')
big = dict(memory.empty(), talks=500, feeling='devoted ' * 3000, long_term={'earlier': 'e' * 9000},
           recent=[{'day': d, 'hour': 9, 'text': f'Day {d} ' + 'w' * 900} for d in range(30)])
memory.add_promises(big, json.dumps({'promises': [{'text': f'Promise number {k} to Serana', 'due_in_days': k} for k in range(10)]}), 30)
sstore.save('Serana', '00A2C9', big)
out = living_world._memory_text('stock', {'characters': [Char('Serana', '00A2C9')], 'world_id': 'P1', 'summaries': summ})
check('one close NPC stays under the hard cap of 2000 tokens', memory.HARD_CAP_TOKENS - 300 < memory.tokens(out) <= memory.HARD_CAP_TOKENS + HEAD + 2, memory.tokens(out))
# a follower gets no "last talked" line: the promises are the facts that come first here
check('and the facts come first, the memories still fit beside a long feeling', out.index('Promises as you remember them') < out.index('Day ') and out.count('[Day ') >= 5, out[:300])

def hook_ctx(chars, reply, timestamp, radiant=False, lines=None):
    lines = lines if lines is not None else [f'line {k}' for k in range(8)]
    threads = {c.name: Params(lines, chars) for c in chars}
    return {'messages': None, 'npcs_to_summarize': chars, 'npcs_in_conversation': People(),
            'world_id': 'P1', 'is_reload': False, 'pending_shares': None, 'end_timestamp': timestamp, 'is_radiant': radiant,
            'summaries': FakeSummaries(threads, reply, GAME)}

# regression: a failing summary call for one group must not cost the others their memories
a, b = Char('Ann', '0000A1'), Char('Cid', '0000C1')
replies = iter([RuntimeError('model down')] * memory.SUMMARY_TRIES + [json.dumps({'memory': 'Cid and the player fished.'})])
ctx = hook_ctx([a, b], lambda: next(replies), 3.5)
ctx['summaries'].threads = {'Ann': Params([f'a{k}' for k in range(8)], [a]), 'Cid': Params([f'c{k}' for k in range(8)], [b])}
check('regression: one failed summary call does not stop the other groups', first_error(living_world._summarize, ctx) is None
      and [e['text'] for e in lstore.load('Cid', '0000C1')['recent']] == ['Cid and the player fished.'], lstore.load('Cid', '0000C1'))


# ======================= 6. the Memory tab =======================
ui_root = folder('ui')
ustore = memory.MemoryStore(os.path.join(ui_root, 'conversations'), 'Save1')
current = dict(memory.empty(), feeling='wary', talks=4, recent=[{'day': 3, 'hour': 9, 'text': 'Met at the inn.'}])
memory.add_promises(current, WRITTEN, 3)
f, r, l = memory_ui.to_tables(current)
new = memory_ui.from_tables(current, 'warm', r + [['5', '20', 'Shared a meal.'], ['', '', 'No day typed.'], ['', '', '']], l)
check('memory tab: typed rows become memories, an empty row does not',
      {e['text']: e['day'] for e in new['recent']} == {'Met at the inn.': 3, 'Shared a meal.': 5, 'No day typed.': -1} and new['feeling'] == 'warm', new)
check('memory tab: promises, talks and ratings are kept', all(new[k] == current[k] for k in ('facts', 'talks', 'profile', 'asked')), new)
check('regression: "inf" typed into a number cell is no date', memory_ui._num('inf') == -1 and memory_ui._num('1e999') == -1)
mem = dict(memory.empty(), feeling='warm', long_term={'earlier': 'Old.', 'Helgen': 'Fled.'},
           recent=[{'day': d, 'hour': 9, 'text': f'Memory {d}'} for d in range(5)], facts=[{'text': 'Promise', 'status': 'open', 'day': 1, 'due_day': -1, 'by': ''}])
ustore.save('Ann', '0000A1', mem)
loaded = ustore.load('Ann', '0000A1')
f, r, l = memory_ui.to_tables(loaded)
check('tables round-trip without changing the memory', memory_ui.from_tables(loaded, f, r, l) == loaded)
backups = os.path.join(ui_root, 'removed')
for _ in range(5):
    memory_ui.delete_one(ustore, 'Ann', '0000A1', memory_ui.memory_choices(ustore.load('Ann', '0000A1'))[0], backups)
kept = set()
for root, _, files in os.walk(backups):
    for name in [f for f in files if f.endswith('.json')]:  # the archive copy sits beside it
        kept |= {e['text'] for e in json.loads(Path(root, name).read_text(encoding='utf-8'))['recent']}
check('regression: deletes in the same second each keep their own backup', kept == {f'Memory {d}' for d in range(5)}, (kept, os.listdir(backups)))
for odd in ('', '..', '.', 'a/b', 'C:x', '../Save1', None):
    check(f'purging an odd save name moves nothing: {odd!r}', memory_ui.purge_save(os.path.join(ui_root, 'conversations'), odd, backups) == 0)


# ======================= 7. the bug report =======================
versions = Path(folder('versions'))
(versions / 'a.json').write_text(json.dumps({'module': 'Hub', 'version': '1.0', 'nexus_id': 1}), encoding='utf-8')
(versions / 'b.json').write_text(json.dumps({'module': {'odd': 1}, 'version': '1.0', 'nexus_id': 2}), encoding='utf-8')
(versions / 'c.json').write_text('[' * 50000, encoding='utf-8')
report = Path(lw_state.DATA_DIR) / server_status.FILE
if report.exists():
    report.unlink()
check('regression: an odd version file does not stop the report', first_error(server_status.write, [], str(versions)) is None and report.exists())
handler = server_status.RecentWarnings(str(versions))
log = logging.getLogger('robust-status')
log.propagate = False
log.addHandler(handler)
errors = []
def warn_many(k):
    for j in range(40):
        try:
            log.warning(f'Living World: warning {k}-{j} ' + 'x' * (j % 2 * 5000))
            log.warning('Living World %s %s', 'one arg only')  # noqa: PLE1206 a broken record: the handler must not care
        except Exception as e:
            errors.append(e)
logging.raiseExceptions, raise_before = False, logging.raiseExceptions  # the broken record is the handler's to swallow
threads = [threading.Thread(target=warn_many, args=(k,)) for k in range(2)]
[t.start() for t in threads]
[t.join() for t in threads]
logging.raiseExceptions = raise_before
lines = json.loads(report.read_text(encoding='utf-8'))['stringList']['errors']
check('bug report: warnings from two threads never raise; last 10 kept, each short', not errors and len(lines) == server_status.MAX_LINES
      and all(len(x) <= server_status.MAX_CHARS for x in lines), (errors[:2], len(lines)))
log.removeHandler(handler)


# ======================= 8. threads and files replaced while read =======================
def run_threads(*targets):
    threads = [threading.Thread(target=t) for t in targets]
    [t.start() for t in threads]
    [t.join() for t in threads]

errors, empty_reads = [], []
lw_state.write_json('race.json', {'n': -1})
def writer(k):
    def run():
        for j in range(120):
            try:
                lw_state.write_json('race.json', {'n': j, 'by': k, 'pad': 'p' * 3000})
            except Exception as e:
                errors.append(f'{type(e).__name__}: {e}')
    return run
def reader():
    for j in range(240):
        if lw_state._read('race.json') == {}:
            empty_reads.append(j)
run_threads(writer(1), writer(2), reader)
check('regression: two threads writing one channel file never fail', not errors, errors[:3])
check('regression: a reader never sees a missing or half-written channel file', not empty_reads, len(empty_reads))
check('no temp files left in the channel folder', not list(Path(lw_state.DATA_DIR).glob('*.tmp')), list(Path(lw_state.DATA_DIR).glob('*.tmp')))

errors = []
def profiles_from(k):
    def run():
        for j in range(80):
            try:
                lw_state.write_profile(f'00{k:02X}{j:04X}', {'talk': 2, 'physical': 3})
            except Exception as e:
                errors.append(f'{type(e).__name__}: {e}')
    return run
run_threads(profiles_from(1), profiles_from(2), reader)
values = lw_state._read(lw_state.PROFILES).get('int', {})
check('regression: two threads writing profiles lose no NPC', not errors and all(f'00{k:02x}{j:04x}_talk' in values for k in (1, 2) for j in range(80)),
      (errors[:2], len(values)))

rstore = memory.MemoryStore(folder('conv4'), 'P1')
rstore.save('Race', '1', dict(memory.empty(), feeling='start'))
errors, odd_loads = [], []
def saver(k):
    def run():
        for j in range(80):
            try:
                rstore.save('Race', '1', dict(memory.empty(), feeling=f'{k}-{j}', recent=[{'day': 1, 'hour': 1, 'text': 'p' * 2000}]))
            except Exception as e:
                errors.append(f'{type(e).__name__}: {e}')
    return run
def loader():
    for j in range(160):
        try:
            if not rstore.load('Race', '1')['feeling']:
                odd_loads.append(j)
        except Exception as e:
            errors.append(f'{type(e).__name__}: {e}')
run_threads(saver(1), saver(2), loader)
check('regression: two threads saving one memory and a reader never fail', not errors, errors[:3])
check('regression: a memory being saved is never read as empty (or set aside as unreadable)',
      not odd_loads and not list(Path(rstore.root).glob('*.unreadable*')), (len(odd_loads), [p.name for p in Path(rstore.root).glob('*')][:5]))
check('no temp files left in the memory folder', not list(Path(rstore.root).glob('*.tmp')))

# the game (or the Memory tab) holding a file open while it is replaced
for label, path, write in (('channel file', Path(lw_state.DATA_DIR) / 'held.json', lambda: lw_state.write_json('held.json', {'new': 1})),
                           ('memory file', rstore._path('Held', '1'), lambda: rstore.save('Held', '1', dict(memory.empty(), feeling='new')))):
    if label == 'channel file':
        lw_state.write_json('held.json', {'old': 1})
    else:
        rstore.save('Held', '1', dict(memory.empty(), feeling='old'))
    result = []
    with open(path, 'rb'):
        t = threading.Thread(target=lambda: result.append(first_error(write)))
        t.start()
        time.sleep(0.2)
    t.join()
    check(f'regression: a {label} held open by a reader is replaced once it is closed', result == [None] and b'new' in path.read_bytes(), result)


# ======================= 9. a long playthrough =======================
cstore = memory.MemoryStore(conv_dir, 'P1')
cast = [Char(name, f'{0x100 + i:06X}') for i, name in enumerate(('Lydia', 'Mjoll', 'Ysolda', 'Belethor'))]
for i, c in enumerate(cast):
    write_npc(f'0010{i:04X}', c.name, f'FF{0x100 + i:06X}', close=i % 2, fact_x=f'{i}|-1|{1 + i % 3}|{c.name} likes honey')
errors, over = [], []
for i in range(200):  # 200 talks over 100 days, sometimes with two NPCs
    chars = [cast[i % 4], cast[(i + 1) % 4]] if i % 5 == 0 else [cast[i % 4]]
    day = 1 + i // 2
    write_conversation([f'0010{cast.index(c):04X}' for c in chars], day=day)
    reply = json.dumps({'memory': f'Talk {i}: the player told us about the road to Riften and a dragon over the pass.', 'kept': [],
                        'feelings': {c.name: 'trusting' for c in chars},
                        'promises': [{'text': f'Errand number {i} for the town', 'by': 'Player', 'due_in_days': 5}] if i % 3 == 0 else []})
    try:
        out = living_world._memory_text('stock', {'characters': chars, 'world_id': 'P1', 'summaries': summ})
        if len(chars) == 1 and memory.tokens(out) > memory.HARD_CAP_TOKENS + HEAD + 2:
            over.append((i, memory.tokens(out)))
        living_world._summarize(hook_ctx(chars, reply, day + 0.5))
    except Exception as e:
        errors.append(f'{i}: {type(e).__name__}: {e}')
check('200 talks: no error', not errors, errors[:3])
check('200 talks: the prompt never outgrows its limit', not over, over[:3])
for k, c in enumerate(cast):
    m = cstore.load(c.name, c.ref_id)
    check(f'200 talks: {c.name} remembers the last one, and the file keeps its limits',
          valid_memory(m) and any(f'Talk {196 + k}:' in e.get('text', '') for e in m['recent']) and m['feeling'] == 'trusting'
          and len(m['recent']) <= memory.MAX_RECENT and len(m['facts']) <= memory.MAX_FACTS and len(memory.open_promises(m)) <= memory.MAX_OPEN
          and len(m['long_term'].get('earlier', '')) <= memory.EARLIER_CHARS,
          (len(m['recent']), len(m['facts']), m['feeling'], [e.get('text', '')[:12] for e in m['recent'][-3:]]))


# ======================= the end =======================
builtins.open = io.open = _real['open']
os.replace, os.rename, os.mkdir, os.remove = _real['replace'], _real['rename'], _real['mkdir'], _real['remove']
check('nothing was written outside the temp folder', not OUTSIDE, sorted(set(OUTSIDE))[:5])
shutil.rmtree(TOP, ignore_errors=True)
print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
