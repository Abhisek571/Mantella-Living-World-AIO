"""Offline tests for place memories (archive.py place column and boost, memory.recall here, the talk's place on a new
memory): a memory made where the talk now is comes back a little more readily, marked "(happened here)".
Run with a Python 3.11: test_place_memories.py <repo server dir>"""
import sqlite3
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import archive, embed, memory
embed.use(None)  # shared-word search

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


# test_same_place
check('same place without case and spacing', archive.same_place('The  Sleeping Giant Inn', 'the sleeping giant inn'))
check('empty is never the same place', not archive.same_place('', '') and not archive.same_place(None, 'Riverwood'))
check('other place', not archive.same_place('Riverwood', 'Whiterun'))

# test_rank_boost: equal fit, the one made here first; place alone never brings an unrelated memory back
rows = [{'id': 'a', 'day': 10, 'text': 'We talked about the dragon attack and the ruined watchtower.', 'importance': 0.5, 'place': 'Whiterun'},
        {'id': 'b', 'day': 10, 'text': 'We talked about the dragon attack and the ruined watchtower.', 'importance': 0.5, 'place': 'Sleeping Giant Inn'},
        {'id': 'c', 'day': 10, 'text': 'She sold me a loaf of bread and some cheese.', 'importance': 0.5, 'place': 'Sleeping Giant Inn'}]
ranked = archive.rank('the dragon attack at the watchtower', rows, 12, here='Sleeping Giant Inn')
check('memory made here ranks first', [r['id'] for _, r in ranked][:1] == ['b'], [(round(s, 3), r['id']) for s, r in ranked])
check('it is marked here', ranked[0][1].get('here') is True and not any(r.get('here') for _, r in ranked[1:]))
check('unrelated memory made here not recalled', 'c' not in [r['id'] for _, r in ranked])
check('boost is small', ranked[0][0] <= ranked[1][0] * (1 + archive.PLACE_BOOST) + 1e-9)
plain = archive.rank('the dragon attack at the watchtower', rows, 12)
check('no place given: no boost, no mark', not any(r.get('here') for _, r in plain))
check('row passed in is not changed', 'here' not in rows[1])
hide = archive.rank('the dragon attack at the watchtower', rows, 12, hiding=True, here='Sleeping Giant Inn')
check('hiding ignores place', not any(r.get('here') for _, r in hide))

with tempfile.TemporaryDirectory() as folder:
    # test_archive_stores_place
    store = memory.MemoryStore(folder, 'world')
    store.archive_path('Hulda', '1A').parent.mkdir(parents=True, exist_ok=True)
    archive_db = store.archive_for('Hulda', '1A')
    archive_db.add([({'day': 3, 'hour': 20, 'text': 'Kai asked about the Gildergreen.', 'place': 'Bannered Mare'}, 'Kai asked about the Gildergreen.'),
                    ({'day': 4, 'hour': 20, 'text': 'Kai paid for a room.'}, 'Kai paid for a room.')])
    by_text = {r['text']: r for r in archive_db.rows()}
    check('place stored', by_text['Kai asked about the Gildergreen.'].get('place') == 'Bannered Mare', by_text)
    check('no place stays empty', not by_text['Kai paid for a room.'].get('place'))

    # test_recall_here_and_tag
    memo = memory.empty()
    picked = memory.recall(store, 'Hulda', '1A', memo, 'the Gildergreen tree', 10, here='bannered mare')
    check('recall marks a memory made here', picked and picked[0].get('here') is True, picked)
    text = memory.render(memo, 400, store, 10, picked)
    check('rendered with the here tag', memory.HERE_TAG.strip() in text, text)
    elsewhere = memory.recall(store, 'Hulda', '1A', memory.empty(), 'the Gildergreen tree', 10, here='Riverwood')
    check('elsewhere: recalled without the tag', elsewhere and not elsewhere[0].get('here'), elsewhere)


# test_old_archive_migrates: an archive made before the column gains it on first open, its rows kept
from contextlib import closing
with tempfile.TemporaryDirectory() as folder:
    old = str(Path(folder) / 'old.sqlite')
    with closing(sqlite3.connect(old)) as db:
        db.execute(archive.SCHEMA.replace(', place TEXT', ''))
        db.execute("INSERT INTO memories (id, day, text) VALUES ('x', 1, 'An old memory.')")
        db.commit()
        archive._migrate(db)
        columns = {r[1] for r in db.execute('PRAGMA table_info(memories)')}
        kept = db.execute("SELECT text, place FROM memories WHERE id = 'x'").fetchone()
    check('older archive gains place', 'place' in columns, columns)
    check('its rows kept, place empty', kept == ('An old memory.', None), kept)

# test_talk_place_saved: memory.summarize puts the talk's place on the new memory (a single NPC and a shared one)
class Line:
    def __init__(self, text):
        self.text, self.is_system_generated_message = text, False
    def get_formatted_content(self):
        return self.text

class Thread:
    def __init__(self, lines):
        self.lines = lines
    def get_talk_only(self, include_system_generated_messages=False):
        return list(self.lines)
    def __len__(self):
        return len(self.lines)
    @staticmethod
    def transform_to_dict_representation(messages):
        return ' | '.join(m.text for m in messages)

class Params:
    def __init__(self, messages, characters):
        self.messages, self.characters = messages, characters

class Char:
    def __init__(self, name, ref_id):
        self.name, self.ref_id, self.bio = name, ref_id, ''

class Characters:
    def get_player_name(self):
        return 'Kai'

class Summaries:
    def __init__(self, threads):
        self.threads = threads
    def get_threads_for_summarization(self, messages, npcs):
        return dict(self.threads)
    def group_shared_threads(self, npc_threads):
        return [list(npc_threads)]
    def summarize_conversation(self, text, prompt):
        return 'We talked about the Gildergreen.'

for people in ([Char('Hulda', '1A')], [Char('Hulda', '1A'), Char('Saadia', '2B')]):
    lines = [Line(f'Kai: line {i} about the Gildergreen tree') for i in range(memory.MIN_SUMMARY_MESSAGES + 2)]
    with tempfile.TemporaryDirectory() as folder:
        store = memory.MemoryStore(folder, 'world')
        memory.summarize({'summaries': Summaries({c.name: Params(Thread(lines), people) for c in people}), 'messages': None,
                          'npcs_in_conversation': Characters(), 'npcs_to_summarize': people, 'end_timestamp': None,
                          'place': ' Bannered  Mare '}, store)
        saved = [e for e in store.load('Hulda', '1A')['recent'] if e.get('text')]
        check(f'talk place saved ({len(people)} NPC)', saved and saved[-1].get('place') == 'Bannered Mare', saved)

check('archive column list has place', 'place' in archive.COLUMNS and ('place', 'TEXT') in archive.ADDED_COLUMNS)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
