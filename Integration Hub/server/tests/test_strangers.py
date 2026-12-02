"""Offline tests for "strangers do not know your name" (npc_block.nameless, nameless_line; memory masking with
"the stranger"; the Hub's per-talk line). Errs toward knowing the name.
Run with a Python 3.11: test_strangers.py <repo server dir>"""
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import memory, npc_block, settings

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


WORLD = {'hold': 'Whiterun', 'fame': {'Whiterun': 1}, 'thane': []}
empty = memory.empty()

# test_nameless_cases
check('never met, not famous: nameless', npc_block.nameless(empty, WORLD, 'Kai', False))
check('knows personally (tie, rank, command): knows', not npc_block.nameless(empty, WORLD, 'Kai', True))
check('famous in this hold: knows', not npc_block.nameless(empty, dict(WORLD, fame={'whiterun': 3}), 'Kai', False))
check('Thane here: knows', not npc_block.nameless(empty, dict(WORLD, thane=['Whiterun']), 'Kai', False))
check('no world file (no World): knows', not npc_block.nameless(empty, None, 'Kai', False))
check('outside any hold: knows', not npc_block.nameless(empty, {'hold': ''}, 'Kai', False))
met = dict(empty, recent=[{'day': 3, 'text': 'Kai asked about the war.'}])
check('an earlier talk: knows', not npc_block.nameless(met, WORLD, 'Kai', False))
quiet = dict(empty, recent=[{'day': 3, 'text': 'The stranger asked about the war.', 'nameless': True},
                            {'day': 4, 'text': 'A hooded stranger bought bread.', 'unrecognised': True}])
check('only nameless or hooded talks: still nameless', npc_block.nameless(quiet, WORLD, 'Kai', False))
news = dict(empty, recent=[{'day': 3, 'text': 'Heard that Kai killed a dragon.', 'source': 'rumour'}])
check('news naming the player: knows', not npc_block.nameless(news, WORLD, 'Kai', False))
other_news = dict(empty, recent=[{'day': 3, 'text': 'Heard that a dragon was killed.', 'source': 'rumour'}])
check('news without the name: nameless', npc_block.nameless(other_news, WORLD, 'Kai', False))
check('folded older memories: knows', not npc_block.nameless(dict(empty, earlier='Long ago they met.'), WORLD, 'Kai', False))
check('name learned flag: knows', not npc_block.nameless(dict(empty, name_known=True), WORLD, 'Kai', False))
check('player name unknown: knows', not npc_block.nameless(empty, WORLD, 'the player', False))
check('hidden memories do not count', npc_block.nameless(dict(empty, recent=[dict(met['recent'][0], hidden={'day': 4})]), WORLD, 'Kai', False))
check('setting on by default', settings.DEFAULTS['stranger_names'] is True)

# test_line_never_names_the_player
line = npc_block.nameless_line(['Hulda'], 'Kai')
check('line for the stranger', line.startswith('(To Hulda, the player is a stranger') and 'Kai' not in line, line)

# test_mask_word
check('mask with the stranger', memory.mask_player('Kai asked Hulda for a room. Kai paid.', 'Kai', 'the stranger')
      == 'The stranger asked Hulda for a room. The stranger paid.', memory.mask_player('Kai asked Hulda for a room. Kai paid.', 'Kai', 'the stranger'))
check('the name with an article in front goes too',
      memory.mask_player('A hooded stranger, the Prisoner, came in. I told the Prisoner no.', 'Prisoner')
      == 'A hooded stranger came in. I told the hooded stranger no.', memory.mask_player('A hooded stranger, the Prisoner, came in.', 'Prisoner'))
check('hooded default unchanged', memory.mask_player("gave Kai's sword back", 'Kai') == "gave the hooded stranger's sword back")


# test_summary_for_a_stranger: masked memory, the stranger prompt, flagged nameless; told name keeps it
class Line:
    def __init__(self, text, user=False):
        self.text, self.user, self.is_system_generated_message = text, user, False
    def get_formatted_content(self):
        return self.text
class UserLine(Line):
    pass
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
        self.threads, self.prompts = threads, []
    def get_threads_for_summarization(self, messages, npcs):
        return dict(self.threads)
    def group_shared_threads(self, npc_threads):
        return [list(npc_threads)]
    def summarize_conversation(self, text, prompt):
        self.prompts.append(prompt)
        return 'Kai asked me about a room for the night.'


def save_talk(lines):
    hulda = Char('Hulda', '1A')
    with tempfile.TemporaryDirectory() as folder:
        store = memory.MemoryStore(folder, 'world')
        summaries = Summaries({'Hulda': Params(Thread(lines), [hulda])})
        memory.summarize({'summaries': summaries, 'messages': None, 'npcs_in_conversation': Characters(),
                          'npcs_to_summarize': [hulda], 'end_timestamp': None,
                          'nameless': lambda c: c.name == 'Hulda'}, store)
        return store.load('Hulda', '1A')['recent'], summaries.prompts


talk = [UserLine(f'Kai: line {i} about a room') if i % 2 == 0 else Line(f'Hulda: answer {i}') for i in range(memory.MIN_SUMMARY_MESSAGES + 2)]
recent, prompts = save_talk(talk)
saved = recent[-1] if recent else {}
check('memory has no name', 'Kai' not in saved.get('text', 'Kai') and 'stranger' in saved.get('text', '').lower(), saved)
check('flagged nameless', saved.get('nameless') is True, saved)
check('summary asked to say a stranger', prompts and 'met Kai as a stranger' in prompts[0])
told = [UserLine('Kai: My name is Kai, by the way.')] + talk
recent, _ = save_talk(told)
check('told name: memory keeps it', recent and 'Kai' in recent[-1].get('text', '') and not recent[-1].get('nameless'), recent)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
